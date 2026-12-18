"""Runs the live feed in the background while the API is running."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import Any

from app.brokers.base import BrokerError
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.book import BookFocus
from app.brokers.symbols import StreamSymbols
from app.live.books import BookHub
from app.live.feed import prepare_metrics, run_feed
from app.live.state import LiveState
from app.live.tape import TapeHub
from app.market.metrics import MetricsEngine

logger = logging.getLogger(__name__)


class LiveService:
    """Owns the live state, the book hub, and the background task that keeps them updated."""

    def __init__(self, broker_factory: Callable[[], Any]) -> None:
        self.state = LiveState()
        self.books = BookHub(BookFocus())
        self.tape = TapeHub()
        self.stream_symbols = StreamSymbols()  # the stream follows changes to this
        self.status = "stopped"
        self.error: str | None = None
        self._broker_factory = broker_factory
        self._task: asyncio.Task[None] | None = None
        self._broker: Any = None  # set while the feed runs
        self._engine: MetricsEngine | None = None

    @property
    def symbols(self) -> list[str]:
        """Everything the live feed streams: the watchlist plus the market context."""
        return list(self.stream_symbols)

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self, symbols: Sequence[str]) -> None:
        """Start streaming in the background. Does nothing if already running."""
        if self.running:
            return
        self.stream_symbols.set(symbols)
        self.error = None
        self._task = asyncio.create_task(self._run())

    async def set_symbols(self, symbols: Sequence[str]) -> None:
        """Change what the feed streams without restarting it.

        New symbols get their history first, so RVol and VWAP are right from the first quote.
        Removed symbols leave the live state, so the next snapshot no longer shows them.
        """
        wanted = StreamSymbols(symbols)
        current = set(self.stream_symbols)
        added = [symbol for symbol in wanted if symbol not in current]
        if added and self._broker is not None and self._engine is not None:
            await prepare_metrics(self._broker, self._engine, added)
        for symbol in current - set(wanted):
            self.state.remove(symbol)
        self.stream_symbols.set(wanted)

    async def quote_exists(self, symbol: str) -> bool | None:
        """Whether the broker has a quote for this symbol; None if the feed isn't running to ask."""
        if self._broker is None:
            return None
        try:
            quotes = await self._broker.get_quotes([symbol])
        except BrokerError:
            return None
        return symbol in quotes

    async def stop(self) -> None:
        """Cancel the background feed and wait for it to finish cleaning up."""
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self.status = "stopped"

    async def join(self) -> None:
        """Wait until the background feed ends on its own (used in tests)."""
        if self._task is not None:
            with suppress(asyncio.CancelledError):
                await self._task

    async def _run(self) -> None:
        self.status = "starting"
        engine = MetricsEngine()
        try:
            async with self._broker_factory() as broker:
                self._broker, self._engine = broker, engine
                await prepare_metrics(broker, engine, self.symbols)
                self.status = "streaming"
                await run_feed(
                    broker, engine, self.state, self.stream_symbols, self.books, self.tape
                )
            self.status = "stopped"
        except (SchwabAuthError, BrokerError) as exc:
            self.status = "error"
            self.error = str(exc)
            logger.warning("Live feed stopped: %s", exc)
        except Exception as exc:
            self.status = "error"
            self.error = f"unexpected error: {exc!r}"
            logger.exception("Live feed crashed")
        finally:
            self._broker, self._engine = None, None
