"""Latest metrics per symbol, and live updates for anyone listening (in-memory pub/sub)."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Generic, Self, TypeVar

from app.market.metrics import SymbolMetrics

DEFAULT_QUEUE_SIZE = 1000

T = TypeVar("T")


class Subscription(Generic[T]):
    """One listener's queue of updates. Read them with `async for update in subscription`."""

    def __init__(self, maxsize: int) -> None:
        self._queue: asyncio.Queue[T] = asyncio.Queue(maxsize=maxsize)
        self.dropped = 0

    def push(self, item: T) -> None:
        """Add an update. If this listener falls behind and its queue is full, drop the oldest."""
        if self._queue.full():
            self._queue.get_nowait()
            self.dropped += 1
        self._queue.put_nowait(item)

    async def get(self) -> T:
        return await self._queue.get()

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> T:
        return await self.get()


class LiveState:
    """Keeps the latest metrics for each symbol and publishes every update to subscribers."""

    def __init__(self, queue_size: int = DEFAULT_QUEUE_SIZE) -> None:
        self._latest: dict[str, SymbolMetrics] = {}
        self._subscribers: set[Subscription[SymbolMetrics]] = set()
        self._queue_size = queue_size

    def publish(self, metrics: SymbolMetrics) -> None:
        """Store the newest metrics for a symbol and send them to every subscriber."""
        self._latest[metrics.symbol] = metrics
        for subscription in self._subscribers:
            subscription.push(metrics)

    def latest(self, symbol: str) -> SymbolMetrics | None:
        return self._latest.get(symbol.strip().upper())

    def snapshot(self) -> list[SymbolMetrics]:
        """The latest metrics for every symbol, sorted by symbol."""
        return [self._latest[symbol] for symbol in sorted(self._latest)]

    def remove(self, symbol: str) -> None:
        """Forget a symbol, e.g. when it leaves the watchlist."""
        self._latest.pop(symbol.strip().upper(), None)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[Subscription[SymbolMetrics]]:
        """Listen for updates inside an `async with` block; stops listening when the block ends."""
        subscription = Subscription[SymbolMetrics](self._queue_size)
        self._subscribers.add(subscription)
        try:
            yield subscription
        finally:
            self._subscribers.discard(subscription)
