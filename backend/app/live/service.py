"""Runs the live feed in the background while the API is running."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import Any

from app.brokers.base import BrokerError
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.book import BookFocus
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
        self.status = "stopped"
        self.error: str | None = None
        self.symbols: list[str] = []
        self._broker_factory = broker_factory
        self._task: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self, symbols: Sequence[str]) -> None:
        """Start streaming in the background. Does nothing if already running."""
        if self.running:
            return
        self.symbols = [s.strip().upper() for s in symbols]
        self.error = None
        self._task = asyncio.create_task(self._run())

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
                await prepare_metrics(broker, engine, self.symbols)
                self.status = "streaming"
                await run_feed(broker, engine, self.state, self.symbols, self.books, self.tape)
            self.status = "stopped"
        except (SchwabAuthError, BrokerError) as exc:
            self.status = "error"
            self.error = str(exc)
            logger.warning("Live feed stopped: %s", exc)
        except Exception as exc:
            self.status = "error"
            self.error = f"unexpected error: {exc!r}"
            logger.exception("Live feed crashed")
