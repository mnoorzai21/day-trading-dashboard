"""Parse Schwab's Level 2 book messages (NASDAQ_BOOK / NYSE_BOOK) into OrderBook.

Each message is a whole snapshot, so there is no local book to patch. Shape (per symbol):
    key, BOOK_TIME (ms),
    BIDS: [{BID_PRICE, TOTAL_VOLUME, NUM_BIDS, BIDS: [{EXCHANGE, BID_VOLUME, SEQUENCE}]}]
    ASKS: [{ASK_PRICE, TOTAL_VOLUME, NUM_ASKS, ASKS: [{EXCHANGE, ASK_VOLUME, SEQUENCE}]}]
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.brokers.models import BookLevel, OrderBook


def _levels(raw: Sequence[Mapping[str, Any]], price_key: str, parts_key: str) -> list[BookLevel]:
    return [
        BookLevel(
            # Prices arrive as JSON floats; str() keeps the digits Schwab sent (705.4, not 705.39999…).
            price=Decimal(str(level[price_key])),
            size=int(level["TOTAL_VOLUME"]),
            # The Nasdaq book shows other exchanges in lowercase ("arcx"); normalize them.
            venues=tuple(part["EXCHANGE"].upper()
                         for part in level.get(parts_key, [])),
        )
        for level in raw
    ]


def parse_book(service: str, content: Mapping[str, Any]) -> OrderBook:
    """One symbol's entry from a book message's `content` list → OrderBook."""
    bids = _levels(content.get("BIDS", []), "BID_PRICE", "BIDS")
    asks = _levels(content.get("ASKS", []), "ASK_PRICE", "ASKS")
    return OrderBook(
        symbol=content["key"],
        book=service.removesuffix("_BOOK"),
        time=datetime.fromtimestamp(content["BOOK_TIME"] / 1000, tz=UTC),
        # Don't rely on Schwab's order: best prices first on both sides.
        bids=tuple(sorted(bids, key=lambda level: level.price, reverse=True)),
        asks=tuple(sorted(asks, key=lambda level: level.price)),
    )
