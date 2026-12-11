"""Recent trades per symbol, and live trades for whoever watches a symbol."""

from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.live.state import Subscription
from app.market.tape import Trade

HISTORY_SIZE = 200  # recent prints kept per symbol, sent to a new watcher first
TAPE_QUEUE_SIZE = 500  # a busy symbol can print many times per second


class TapeHub:
    """Keeps each symbol's recent trades and sends new ones to that symbol's watchers."""

    def __init__(self, history_size: int = HISTORY_SIZE, queue_size: int = TAPE_QUEUE_SIZE) -> None:
        self._history_size = history_size
        self._queue_size = queue_size
        self._recent: dict[str, deque[Trade]] = {}
        self._watchers: list[tuple[str, Subscription[Trade]]] = []

    @property
    def watcher_count(self) -> int:
        return len(self._watchers)

    def publish(self, trade: Trade) -> None:
        history = self._recent.setdefault(
            trade.symbol, deque(maxlen=self._history_size))
        history.append(trade)
        for symbol, subscription in self._watchers:
            if symbol == trade.symbol:
                subscription.push(trade)

    def recent(self, symbol: str) -> list[Trade]:
        """The symbol's latest trades, oldest first."""
        return list(self._recent.get(symbol.strip().upper(), ()))

    @asynccontextmanager
    async def watch(self, symbol: str) -> AsyncIterator[Subscription[Trade]]:
        """Receive new trades for `symbol` inside an `async with` block."""
        entry = (symbol.strip().upper(), Subscription[Trade](self._queue_size))
        self._watchers.append(entry)
        try:
            yield entry[1]
        finally:
            self._watchers.remove(entry)
