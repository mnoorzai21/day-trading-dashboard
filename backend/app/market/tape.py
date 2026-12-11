"""Time & Sales built from Level 1 quotes.

Schwab's streamer has no time-and-sales service (schwab-py 1.x has no such stream), so trades are
inferred: whenever a symbol's total volume rises, a trade happened. Its size is the volume
increase and its price is the last price. Several trades between two quote updates merge into
one print, so this is an approximate tape.
"""

from decimal import Decimal
from typing import Literal

from app.brokers.models import BrokerModel, Price, Quote, Symbol, UtcDatetime

Side = Literal["buy", "sell", "mid"]


class Trade(BrokerModel):
    """One print on the tape."""

    symbol: Symbol
    time: UtcDatetime
    price: Price
    size: int  # shares
    side: Side


def classify(price: Decimal, bid: Decimal | None, ask: Decimal | None) -> Side:
    """At or above the ask: a buyer lifted the offer. At or below the bid: a seller hit the bid."""
    if ask is not None and price >= ask:
        return "buy"
    if bid is not None and price <= bid:
        return "sell"
    return "mid"


class TapeBuilder:
    """Turns a stream of quotes into trades, one symbol at a time."""

    def __init__(self) -> None:
        self._previous: dict[str, Quote] = {}

    def update(self, quote: Quote) -> Trade | None:
        previous = self._previous.get(quote.symbol)
        self._previous[quote.symbol] = quote
        if previous is None or quote.last is None:
            return None  # the first quote is only a baseline

        size = quote.volume - previous.volume
        if size <= 0:
            return None  # no trade, or volume reset because a new trading day started

        # Judge the trade against the quote that was showing when it happened.
        bid = previous.bid if previous.bid is not None else quote.bid
        ask = previous.ask if previous.ask is not None else quote.ask
        return Trade(
            symbol=quote.symbol,
            time=quote.timestamp,
            price=quote.last,
            size=size,
            side=classify(quote.last, bid, ask),
        )