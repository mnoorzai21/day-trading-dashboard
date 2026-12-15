"""Tests for Level 2 books on the shared Schwab stream (SchwabBroker.stream_market)."""

from contextlib import aclosing

import pytest

from app.brokers.base import BrokerError
from app.brokers.models import OrderBook
from app.brokers.schwab.book import BookFocus
from app.brokers.schwab.broker import SchwabBroker


def book_entry(symbol: str, price: float = 100.0) -> dict:
    return {
        "key": symbol,
        "BOOK_TIME": 1796935804607,
        "BIDS": [
            {
                "BID_PRICE": price,
                "TOTAL_VOLUME": 100,
                "NUM_BIDS": 1,
                "BIDS": [{"EXCHANGE": "NSDQ", "BID_VOLUME": 100}],
            }
        ],
    }


class FakeBookStream:
    """Stands in for schwab-py's StreamClient. Each script item is either a (service, entry)
    message or a plain function to run at that point (e.g. the user switching symbols).
    Drops the connection when the script runs out."""

    def __init__(self, script=()):
        self.script = list(script)
        self.handlers = {}
        self.calls: list[tuple[str, list[str]]] = []

    def add_level_one_equity_handler(self, handler):
        self.handlers["LEVELONE_EQUITIES"] = handler

    def add_nasdaq_book_handler(self, handler):
        self.handlers["NASDAQ_BOOK"] = handler

    def add_nyse_book_handler(self, handler):
        self.handlers["NYSE_BOOK"] = handler

    async def login(self):
        pass

    async def logout(self):
        pass

    async def level_one_equity_subs(self, symbols, *, fields=None):
        self.calls.append(("L1", list(symbols)))

    async def level_one_equity_add(self, symbols, *, fields=None):
        self.calls.append(("L1 add", list(symbols)))

    async def level_one_equity_unsubs(self, symbols):
        self.calls.append(("L1 unsubs", list(symbols)))

    async def nasdaq_book_subs(self, symbols):
        self.calls.append(("NASDAQ subs", list(symbols)))

    async def nyse_book_subs(self, symbols):
        self.calls.append(("NYSE subs", list(symbols)))

    async def nasdaq_book_unsubs(self, symbols):
        self.calls.append(("NASDAQ unsubs", list(symbols)))

    async def nyse_book_unsubs(self, symbols):
        self.calls.append(("NYSE unsubs", list(symbols)))

    async def handle_message(self):
        if not self.script:
            raise ConnectionError("connection closed")
        item = self.script.pop(0)
        if callable(item):
            item()
            return
        service, entry = item
        if service in self.handlers:  # like schwab-py: messages with no handler are dropped
            self.handlers[service]({"service": service, "content": [entry]})


class FakeClient:
    async def close_async_session(self):
        pass


async def no_sleep(_seconds):
    pass


async def make_broker(*streams) -> SchwabBroker:
    # Plenty of empty spares, so reconnect attempts never run out of fake streams.
    remaining = iter([*streams, *(FakeBookStream() for _ in range(10))])
    broker = SchwabBroker(
        client_factory=FakeClient,
        stream_factory=lambda client: next(remaining),
        sleep=no_sleep,
    )
    await broker.connect()
    return broker


async def take(broker: SchwabBroker, focus: BookFocus, count: int) -> list:
    events = []
    async with aclosing(broker.stream_market(["AAPL"], focus)) as stream:
        async for event in stream:
            events.append(event)
            if len(events) == count:
                break
    return events


@pytest.mark.asyncio
async def test_subscribes_to_both_books_for_the_focused_symbol():
    focus = BookFocus()
    focus.set("TSLA")
    stream = FakeBookStream([("NASDAQ_BOOK", book_entry("TSLA"))])
    broker = await make_broker(stream)

    [book] = await take(broker, focus, 1)

    assert isinstance(book, OrderBook)
    assert book.symbol == "TSLA"
    assert stream.calls == [
        ("L1", ["AAPL"]),
        ("NASDAQ subs", ["TSLA"]),
        ("NYSE subs", ["TSLA"]),
        # TSLA isn't on the watchlist, so its quotes are added too
        ("L1 add", ["TSLA"]),
    ]


@pytest.mark.asyncio
async def test_switches_books_on_the_same_connection_when_focus_changes():
    focus = BookFocus()
    focus.set("TSLA")
    stream = FakeBookStream(
        [
            ("NASDAQ_BOOK", book_entry("TSLA")),
            lambda: focus.set("AAPL"),
            ("NASDAQ_BOOK", book_entry("AAPL")),
        ]
    )
    broker = await make_broker(stream)

    books = await take(broker, focus, 2)

    assert [b.symbol for b in books] == ["TSLA", "AAPL"]
    assert ("NASDAQ subs", ["AAPL"]) in stream.calls
    # SUBS replaces; no UNSUBS needed
    assert ("NASDAQ unsubs", ["TSLA"]) not in stream.calls


@pytest.mark.asyncio
async def test_drops_a_late_book_for_the_previous_symbol():
    focus = BookFocus()
    focus.set("TSLA")
    stream = FakeBookStream(
        [
            lambda: focus.set("AAPL"),
            ("NASDAQ_BOOK", book_entry("TSLA")),  # was already on its way
            ("NASDAQ_BOOK", book_entry("AAPL")),
        ]
    )
    broker = await make_broker(stream)

    [book] = await take(broker, focus, 1)

    assert book.symbol == "AAPL"


@pytest.mark.asyncio
async def test_unsubscribes_when_the_focus_is_cleared():
    focus = BookFocus()
    focus.set("TSLA")
    stream = FakeBookStream(
        [
            lambda: focus.set(None),
            ("NASDAQ_BOOK", book_entry("TSLA")),  # ignored: nobody is watching
        ]
    )
    broker = await make_broker(stream)

    # No events arrive; the fake connection drops until reconnects run out.
    with pytest.raises(BrokerError):
        await take(broker, focus, 1)

    assert ("NASDAQ unsubs", ["TSLA"]) in stream.calls
    assert ("NYSE unsubs", ["TSLA"]) in stream.calls
    assert ("L1 unsubs", ["TSLA"]) in stream.calls


@pytest.mark.asyncio
async def test_resubscribes_the_book_after_a_reconnect():
    focus = BookFocus()
    focus.set("TSLA")
    dropped = FakeBookStream()  # connection drops right away
    second = FakeBookStream([("NASDAQ_BOOK", book_entry("TSLA"))])
    broker = await make_broker(dropped, second)

    [book] = await take(broker, focus, 1)

    assert book.symbol == "TSLA"
    assert ("NASDAQ subs", ["TSLA"]) in second.calls


@pytest.mark.asyncio
async def test_prefers_the_nyse_book_once_it_has_data():
    focus = BookFocus()
    focus.set("SPY")
    stream = FakeBookStream(
        [
            ("NASDAQ_BOOK", book_entry("SPY", 705.37)),
            ("NYSE_BOOK", book_entry("SPY", 705.45)),
            ("NASDAQ_BOOK", book_entry("SPY", 705.37)),  # ignored from now on
            ("NYSE_BOOK", book_entry("SPY", 705.46)),
        ]
    )
    broker = await make_broker(stream)

    books = await take(broker, focus, 3)

    assert [b.book for b in books] == ["NASDAQ", "NYSE", "NYSE"]


@pytest.mark.asyncio
async def test_quotes_only_stream_never_touches_books():
    stream = FakeBookStream([("NASDAQ_BOOK", book_entry("TSLA"))])
    broker = await make_broker(stream)

    with pytest.raises(BrokerError):
        async with aclosing(broker.stream_market(["AAPL"])) as events:
            async for _ in events:
                pass

    assert "NASDAQ_BOOK" not in stream.handlers
    assert stream.calls == [("L1", ["AAPL"])]


@pytest.mark.asyncio
async def test_streams_level_one_for_a_focused_symbol_off_the_watchlist():
    focus = BookFocus()
    focus.set("PPCB")  # picked from the scanner; the watchlist is ["AAPL"]
    stream = FakeBookStream(
        [
            ("NASDAQ_BOOK", book_entry("PPCB")),
            lambda: focus.set("NWGL"),  # another scanner pick
            ("NASDAQ_BOOK", book_entry("NWGL")),
            lambda: focus.set("AAPL"),  # back to a watchlist symbol
            ("NASDAQ_BOOK", book_entry("AAPL")),
        ]
    )
    broker = await make_broker(stream)

    await take(broker, focus, 3)

    level_one = [call for call in stream.calls if call[0].startswith("L1")]
    assert level_one == [
        ("L1", ["AAPL"]),  # the watchlist, subscribed once and never touched
        ("L1 add", ["PPCB"]),
        ("L1 unsubs", ["PPCB"]),
        ("L1 add", ["NWGL"]),
        # AAPL is already streaming, so nothing is added
        ("L1 unsubs", ["NWGL"]),
    ]


@pytest.mark.asyncio
async def test_adds_the_extra_symbol_again_after_a_reconnect():
    focus = BookFocus()
    focus.set("PPCB")
    dropped = FakeBookStream()  # connection drops right away
    second = FakeBookStream([("NASDAQ_BOOK", book_entry("PPCB"))])
    broker = await make_broker(dropped, second)

    await take(broker, focus, 1)

    assert ("L1 add", ["PPCB"]) in dropped.calls
    assert ("L1 add", ["PPCB"]) in second.calls
