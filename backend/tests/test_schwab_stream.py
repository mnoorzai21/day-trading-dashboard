from contextlib import aclosing
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.brokers import BrokerError
from app.brokers.schwab.broker import (
    RECONNECT_DELAYS,
    STREAM_FIELDS,
    SchwabBroker,
    merge_level_one,
)

NOW = datetime(2026, 12, 8, 21, 38, tzinfo=UTC)
TIME_MS = int(NOW.timestamp() * 1000)


def message(**fields):
    return {"content": [fields]}


class FakeStream:
    """Stands in for schwab-py's StreamClient. Drops the connection when out of messages."""

    def __init__(self, messages):
        self.messages = list(messages)
        self.handlers = []
        self.subscribed = None
        self.fields = None
        self.logins = 0
        self.logouts = 0

    def add_level_one_equity_handler(self, handler):
        self.handlers.append(handler)

    async def login(self):
        self.logins += 1

    async def level_one_equity_subs(self, symbols, *, fields=None):
        self.subscribed = list(symbols)
        self.fields = fields

    async def handle_message(self):
        if not self.messages:
            raise ConnectionError("connection closed")
        msg = self.messages.pop(0)
        for handler in self.handlers:
            handler(msg)

    async def logout(self):
        self.logouts += 1


class FakeClient:
    async def close_async_session(self):
        pass


def make_broker(streams, sleeps):
    remaining = iter(streams)

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    return SchwabBroker(
        client_factory=FakeClient,
        stream_factory=lambda client: next(remaining),
        sleep=fake_sleep,
    )


async def take(broker, symbols, count):
    """Collect `count` streamed quotes, then stop the stream cleanly."""
    received = []
    async with aclosing(broker.stream_quotes(symbols)) as quotes:
        async for quote in quotes:
            received.append(quote)
            if len(received) == count:
                break
    return received


# Merging partial updates
def test_merge_keeps_fields_missing_from_later_updates():
    state = {}
    merge_level_one(
        state,
        {"key": "AAPL", "BID_PRICE": 352.9,
            "ASK_PRICE": 353.0,
            "CLOSE_PRICE": 350.0,
            "QUOTE_TIME_MILLIS": TIME_MS},
        NOW,
    )
    quote = merge_level_one(state, {"key": "AAPL", "LAST_PRICE": 352.95}, NOW)
    assert quote.bid == Decimal("352.9")
    assert quote.ask == Decimal("353.0")
    assert quote.last == Decimal("352.95")
    assert quote.timestamp == NOW
    assert quote.previous_close == Decimal("350.0")


def test_merge_ignores_entries_without_symbol():
    assert merge_level_one({}, {"BID_PRICE": 1.0}, NOW) is None


# Streaming
@pytest.mark.asyncio
async def test_stream_subscribes_and_yields_merged_quotes():
    stream = FakeStream(
        [
            message(key="AAPL", BID_PRICE=352.9,
                    ASK_PRICE=353.0, LAST_PRICE=352.95),
            message(key="AAPL", LAST_PRICE=353.0),
        ]
    )
    async with make_broker([stream], []) as broker:
        quotes = await take(broker, [" aapl "], 2)

    assert stream.subscribed == ["AAPL"]
    assert stream.fields == STREAM_FIELDS
    assert [q.last for q in quotes] == [Decimal("352.95"), Decimal("353.0")]
    assert quotes[1].bid == Decimal("352.9")  # kept from the first update


@pytest.mark.asyncio
async def test_identical_updates_are_skipped():
    stream = FakeStream(
        [
            message(key="SPY", LAST_PRICE=723.18),
            message(key="SPY", LAST_PRICE=723.18),  # nothing we show changed
            message(key="SPY", LAST_PRICE=723.17),
        ]
    )
    async with make_broker([stream], []) as broker:
        quotes = await take(broker, ["SPY"], 2)
    assert [q.last for q in quotes] == [Decimal("723.18"), Decimal("723.17")]


@pytest.mark.asyncio
async def test_reconnects_after_connection_drops():
    dropped = FakeStream([])  # fails on the first read
    healthy = FakeStream([message(key="TSLA", LAST_PRICE=363.5)])
    sleeps = []
    async with make_broker([dropped, healthy], sleeps) as broker:
        quotes = await take(broker, ["TSLA"], 1)

    assert quotes[0].symbol == "TSLA"
    assert sleeps == [RECONNECT_DELAYS[0]]
    assert dropped.logins == 1
    assert healthy.logins == 1


@pytest.mark.asyncio
async def test_gives_up_after_all_reconnect_attempts():
    streams = [FakeStream([]) for _ in range(len(RECONNECT_DELAYS) + 1)]
    sleeps = []
    async with make_broker(streams, sleeps) as broker:
        with pytest.raises(BrokerError, match="reconnect failed"):
            await take(broker, ["AAPL"], 1)
    assert sleeps == list(RECONNECT_DELAYS)


@pytest.mark.asyncio
async def test_logs_out_when_caller_stops_early():
    stream = FakeStream([message(key="AAPL", LAST_PRICE=353.0)])
    async with make_broker([stream], []) as broker:
        await take(broker, ["AAPL"], 1)
    assert stream.logouts == 1


@pytest.mark.asyncio
async def test_stream_before_connect_raises_broker_error():
    broker = make_broker([FakeStream([])], [])
    with pytest.raises(BrokerError, match="not connected"):
        await take(broker, ["AAPL"], 1)
