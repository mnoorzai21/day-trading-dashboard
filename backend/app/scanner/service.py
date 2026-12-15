"""Runs the scanner in the background: quote every ticker in batches and keep the matches."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from contextlib import suppress
from datetime import UTC, datetime
from typing import Literal, Protocol

from app.brokers.base import BrokerAdapter
from app.brokers.models import Quote
from app.scanner.engine import DEFAULT_CRITERIA, Criteria, ScanRow, scan
from app.storage.tickers import TickerStore

logger = logging.getLogger(__name__)

ScannerStatus = Literal["idle", "running", "error"]


class QuoteSource(Protocol):
    """Anything that can return quotes. The real broker, or a fake one in tests."""

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]: ...


class ScannerService:
    """Sweeps the whole ticker universe every `interval` seconds and keeps the latest matches."""

    def __init__(
        self,
        broker_factory: Callable[[], BrokerAdapter],
        store: TickerStore | None = None,
        criteria: Criteria = DEFAULT_CRITERIA,
        interval: float = 30.0,
        batch_size: int = 500,
    ) -> None:
        self._broker_factory = broker_factory
        self._store = store or TickerStore()
        self._criteria = criteria
        self._interval = interval
        self._batch_size = batch_size
        self._task: asyncio.Task[None] | None = None

        self.status: ScannerStatus = "idle"
        self.rows: list[ScanRow] = []
        self.scanned = 0
        self.updated_at: datetime | None = None

    async def sweep(self, source: QuoteSource) -> list[ScanRow]:
        """Quote every stored ticker in batches, then keep the ones that match."""
        symbols = self._store.symbols()
        quotes: list[Quote] = []
        for start in range(0, len(symbols), self._batch_size):
            batch = await source.get_quotes(symbols[start: start + self._batch_size])
            quotes.extend(batch.values())
        self.rows = scan(quotes, self._criteria)
        self.scanned = len(quotes)
        self.updated_at = datetime.now(UTC)
        return self.rows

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
