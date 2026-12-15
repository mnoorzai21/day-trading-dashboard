"""Runs the scanner in the background: quote every ticker in batches and keep the matches."""

import asyncio
import logging
from collections import deque
from collections.abc import Callable, Sequence
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal, Protocol

from app.brokers.base import BrokerAdapter
from app.brokers.models import Quote
from app.scanner.engine import ScanRow, scan
from app.scanner.presets import PRESETS, Preset
from app.storage.floats import FloatStore
from app.storage.tickers import TickerStore

logger = logging.getLogger(__name__)

ScannerStatus = Literal["idle", "running", "error"]

MOMENTUM_WINDOW = timedelta(minutes=5)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class QuoteSource(Protocol):
    """Anything that can return quotes. The real broker, or a fake one in tests."""

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]: ...


class ScannerService:
    """Sweeps the ticker universe every `interval` seconds and keeps each preset's matches."""

    def __init__(
        self,
        broker_factory: Callable[[], BrokerAdapter],
        store: TickerStore | None = None,
        float_store: FloatStore | None = None,
        presets: Sequence[Preset] = PRESETS,
        interval: float = 30.0,
        batch_size: int = 500,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._broker_factory = broker_factory
        self._store = store or TickerStore()
        self._floats = float_store or FloatStore()
        self._interval = interval
        self._batch_size = batch_size
        self._clock = clock
        self._task: asyncio.Task[None] | None = None
        # Recent sweeps' last prices, oldest first: about 20 minutes at one sweep per 30 s
        self._history: deque[tuple[datetime,
                                   dict[str, Decimal]]] = deque(maxlen=40)

        self.presets = tuple(presets)
        self.status: ScannerStatus = "idle"
        self.results: dict[str, list[ScanRow]] = {}
        self.scanned = 0
        self.updated_at: datetime | None = None

    def has_preset(self, preset_id: str) -> bool:
        return any(preset.id == preset_id for preset in self.presets)

    def _prices_at(self, moment: datetime) -> dict[str, Decimal]:
        """The newest sweep's prices from at or before `moment`; empty until that much history."""
        for when, prices in reversed(self._history):
            if when <= moment:
                return prices
        return {}

    async def sweep(self, source: QuoteSource) -> dict[str, list[ScanRow]]:
        """Quote every stored ticker once, then filter the quotes with each preset."""
        symbols = self._store.symbols()
        quotes: list[Quote] = []
        for start in range(0, len(symbols), self._batch_size):
            batch = await source.get_quotes(symbols[start: start + self._batch_size])
            quotes.extend(batch.values())

        now = self._clock()
        past = self._prices_at(now - MOMENTUM_WINDOW)
        floats = self._floats.shares()
        self.results = {
            preset.id: scan(quotes, preset.criteria, past, floats) for preset in self.presets
        }
        self._history.append(
            (now, {q.symbol: q.last for q in quotes if q.last is not None}))
        self.scanned = len(quotes)
        self.updated_at = now
        return self.results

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
