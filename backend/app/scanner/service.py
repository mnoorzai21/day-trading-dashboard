"""Runs the scanner in the background: quote every ticker in batches and keep the matches."""

import asyncio
import logging
from collections import deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal, Protocol

from app.alerts.center import AlertCenter
from app.brokers.base import BrokerAdapter
from app.brokers.models import Quote
from app.news.freshness import news_day_start
from app.news.models import NewsItem
from app.scanner.engine import ScanRow, build_rows, by_gain, matches
from app.scanner.near_miss import Miss, near_miss
from app.scanner.presets import EARLY_MOVERS, FIVE_PILLARS, MOMENTUM_SPIKES, PRESETS, Preset
from app.storage.companies import Company, CompanyStore
from app.storage.filings import DilutionFiling
from app.storage.floats import FloatStore
from app.storage.news import NewsStore
from app.storage.tickers import TickerStore

logger = logging.getLogger(__name__)

ScannerStatus = Literal["idle", "running", "error"]

MOMENTUM_WINDOW = timedelta(minutes=5)
NEWS_WINDOW = timedelta(days=3)  # the oldest news any preset accepts


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class _Sweep:
    """What one sweep saw, kept to measure the last 5 minutes' move and volume."""

    at: datetime
    prices: dict[str, Decimal]
    volumes: dict[str, int]  # each symbol's daily volume so far


class QuoteSource(Protocol):
    """Anything that can return quotes. The real broker, or a fake one in tests."""

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]: ...


class CountryLookup(Protocol):
    """Looks up and saves the country of new symbols (blocking). CountryResolver, or a fake."""

    def resolve(self, symbols: Iterable[str], limit: int = 10) -> int: ...


class FilingsLookup(Protocol):
    """Checks symbols' dilution filings (blocking). FilingsWatcher, or a fake."""

    def refresh(self, ciks: Mapping[str, str], limit: int = 10) -> int: ...

    def recent(self) -> dict[str, DilutionFiling]: ...


class ScannerService:
    """Sweeps the ticker universe every `interval` seconds and keeps each preset's matches."""

    def __init__(
        self,
        broker_factory: Callable[[], BrokerAdapter],
        store: TickerStore | None = None,
        float_store: FloatStore | None = None,
        company_store: CompanyStore | None = None,
        news_store: NewsStore | None = None,
        country_lookup: CountryLookup | None = None,
        presets: Sequence[Preset] = PRESETS,
        interval: float = 30.0,
        batch_size: int = 500,
        clock: Callable[[], datetime] = _utc_now,
        alerts: AlertCenter | None = None,
        filings: FilingsLookup | None = None,
    ) -> None:
        self._broker_factory = broker_factory
        self._store = store or TickerStore()
        self._floats = float_store or FloatStore()
        self._companies = company_store or CompanyStore()
        self._news = news_store or NewsStore()
        # None: show stored countries, look up nothing
        self._country_lookup = country_lookup
        # None: no dilution warnings
        self._filings = filings
        self._interval = interval
        self._batch_size = batch_size
        self._clock = clock
        self._task: asyncio.Task[None] | None = None
        # Recent sweeps, oldest first: about 20 minutes at one sweep per 30 s
        self._history: deque[_Sweep] = deque(maxlen=40)
        self.alerts = alerts or AlertCenter()

        self.presets = tuple(presets)
        self.status: ScannerStatus = "idle"
        self.results: dict[str, list[ScanRow]] = {}
        self.near_misses: dict[str,
                               list[tuple[ScanRow, Miss]]] = {}  # by preset id
        self.companies: dict[str, Company] = {}
        # newest article per matched symbol
        self.headlines: dict[str, NewsItem] = {}
        # newest dilution filing (last 90 days) per checked symbol
        self.dilution: dict[str, DilutionFiling] = {}
        self.scanned = 0
        self.updated_at: datetime | None = None

    def has_preset(self, preset_id: str) -> bool:
        return any(preset.id == preset_id for preset in self.presets)

    def _sweep_at(self, moment: datetime) -> _Sweep | None:
        """The newest sweep from at or before `moment`; None until that much history."""
        for sweep in reversed(self._history):
            if sweep.at <= moment:
                return sweep
        return None

    def _prices_at(self, moment: datetime) -> dict[str, Decimal]:
        """The newest sweep's prices from at or before `moment`; empty until that much history."""
        sweep = self._sweep_at(moment)
        return sweep.prices if sweep is not None else {}

    def _matched_symbols(self) -> list[str]:
        """Every symbol in any preset's matches or near misses, once, 5 Pillars first."""
        symbols = [row.symbol for rows in self.results.values()
                   for row in rows]
        symbols += [row.symbol for misses in self.near_misses.values()
                    for row, _ in misses]
        return list(dict.fromkeys(symbols))

    async def sweep(self, source: QuoteSource) -> dict[str, list[ScanRow]]:
        """Quote every stored ticker once, filter with each preset, add countries, filings and
        headlines, then check for alerts."""
        symbols = self._store.symbols()
        quotes: list[Quote] = []
        for start in range(0, len(symbols), self._batch_size):
            batch = await source.get_quotes(symbols[start: start + self._batch_size])
            quotes.extend(batch.values())

        now = self._clock()
        earlier = self._sweep_at(now - MOMENTUM_WINDOW)
        floats = self._floats.shares()
        news_times = self._news.latest_times(now - NEWS_WINDOW)
        today_start = news_day_start(now)
        rows = build_rows(  # built once
            quotes,
            earlier.prices if earlier else {},
            floats,
            news_times,
            today_start,
            earlier.volumes if earlier else {},
        )
        self.results = {
            preset.id: by_gain(
                row for row in rows if matches(row, preset.criteria))
            for preset in self.presets
        }
        self.near_misses = {
            preset.id: self._near_misses(rows, preset) for preset in self.presets
        }
        self._history.append(
            _Sweep(
                at=now,
                prices={q.symbol: q.last for q in quotes if q.last is not None},
                volumes={q.symbol: q.volume for q in quotes},
            )
        )
        self.scanned = len(quotes)
        self.updated_at = now
        await self._update_countries()
        await self._update_filings()
        self._update_headlines(now)
        self.alerts.update(
            now,
            early_movers=self.results.get(EARLY_MOVERS.id, []),
            five_pillars=self.results.get(FIVE_PILLARS.id, []),
            headlines=self.headlines,
            momentum=self.results.get(MOMENTUM_SPIKES.id, []),
            dilution=self.dilution,
        )
        return self.results

    @staticmethod
    def _near_misses(rows: list[ScanRow], preset: Preset) -> list[tuple[ScanRow, Miss]]:
        """A preset's near misses, biggest gainers first (only presets that ask for them)."""
        if not preset.near_misses:
            return []
        found = [(row, miss)
                 for row in rows if (miss := near_miss(row, preset.criteria))]
        return sorted(found, key=lambda pair: pair[0].change_pct, reverse=True)

    async def _update_countries(self) -> None:
        """Look up new matches' countries in a thread (it waits on the SEC), then reload them.

        A failed lookup never stops the scan; those symbols are tried again on the next sweep.
        """
        if self._country_lookup is not None:
            try:
                await asyncio.to_thread(self._country_lookup.resolve, self._matched_symbols())
            except Exception:
                logger.warning(
                    "Country lookup failed; retrying next sweep", exc_info=True)
        self.companies = self._companies.all()

    async def _update_filings(self) -> None:
        """Check matched stocks' dilution filings in a thread (it waits on the SEC).

        Uses the CIKs the country lookup saved. A failed check never stops the scan.
        """
        if self._filings is None:
            return
        ciks = {
            symbol: company.cik
            for symbol in self._matched_symbols()
            if (company := self.companies.get(symbol)) is not None and company.cik
        }
        try:
            await asyncio.to_thread(self._filings.refresh, ciks)
        except Exception:
            logger.warning(
                "Filings check failed; retrying next sweep", exc_info=True)
        self.dilution = self._filings.recent()

    def _update_headlines(self, now: datetime) -> None:
        """The newest headline (last 3 days) for each matched symbol: a few small queries."""
        since = now - NEWS_WINDOW
        headlines: dict[str, NewsItem] = {}
        for symbol in self._matched_symbols():
            items = self._news.for_symbol(symbol, since, limit=1)
            if items:
                headlines[symbol] = items[0]
        self.headlines = headlines

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="scanner")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self.status = "idle"

    async def _run(self) -> None:
        while True:
            try:
                async with self._broker_factory() as broker:
                    self.status = "running"
                    while True:
                        await self.sweep(broker)
                        await asyncio.sleep(self._interval)
            except Exception:
                self.status = "error"
                logger.exception(
                    "Scanner failed; retrying in %.0f seconds", self._interval)
                await asyncio.sleep(self._interval)
