"""Level 2 books for whoever is watching, and which symbol the stream should carry."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.brokers.models import OrderBook
from app.brokers.schwab.book import BookFocus
from app.live.state import Subscription

# Each book is a whole snapshot, so a watcher only ever needs the newest few.
BOOK_QUEUE_SIZE = 5


class BookHub:
    """Publishes books to the watchers of their symbol, and keeps the stream's focus on the
    symbol of the newest watcher (the chart the user is looking at)."""

    def __init__(self, focus: BookFocus, queue_size: int = BOOK_QUEUE_SIZE) -> None:
        self.focus = focus
        self._queue_size = queue_size
        # oldest first
        self._watchers: list[tuple[str, Subscription[OrderBook]]] = []

    @property
    def watcher_count(self) -> int:
        return len(self._watchers)

    def publish(self, book: OrderBook) -> None:
        for symbol, subscription in self._watchers:
            if symbol == book.symbol:
                subscription.push(book)

    @asynccontextmanager
    async def watch(self, symbol: str) -> AsyncIterator[Subscription[OrderBook]]:
        """Receive books for `symbol` inside an `async with` block."""
        entry = (symbol.strip().upper(),
                 Subscription[OrderBook](self._queue_size))
        self._watchers.append(entry)
        # the newest watcher decides what the stream carries
        self.focus.set(entry[0])
        try:
            yield entry[1]
        finally:
            self._watchers.remove(entry)
            # Hand the focus back to whoever is still watching, or stop books entirely.
            self.focus.set(self._watchers[-1][0] if self._watchers else None)
