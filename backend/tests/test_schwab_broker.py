from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.brokers import BrokerError, Timeframe
from app.brokers.schwab.broker import SchwabBroker, parse_candles, parse_quotes

NOW = datetime(2026, 12, 8, 19, 26, tzinfo=UTC)
QUOTE_TIME_MS = int(datetime(2026, 12, 8, 19, 26, 20,
                    tzinfo=UTC).timestamp() * 1000)

# Trimmed examples of Schwab's JSON responses
QUOTES_PAYLOAD = {
    "AAPL": {
        "symbol": "AAPL",
        "quote": {
            "bidPrice": 352.53,
            "askPrice": 352.57,
            "lastPrice": 352.55,
            "closePrice": 350.00,
            "totalVolume": 15451298,
            "quoteTime": QUOTE_TIME_MS,
        },
    },
    "errors": {"invalidSymbols": ["ZZZZ"]},
}

CANDLES_PAYLOAD = {
    "symbol": "AAPL",
    "empty": False,
    "candles": [
        {"open": 352.0, "high": 352.9, "low": 351.8, "close": 352.5, "volume": 1200,
         "datetime": QUOTE_TIME_MS},
        {"open": 352.5, "high": 353.1, "low": 352.2, "close": 352.9, "volume": 900,
         "datetime": QUOTE_TIME_MS + 300_000},
    ],
}


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeClient:
    """Stands in for schwab-py's async client: records calls, returns canned JSON."""

    def __init__(self, status_code=200):
        self.status_code = status_code
        self.calls = []
        self.closed = False

    async def get_quotes(self, symbols):
        self.calls.append(("get_quotes", list(symbols)))
        return FakeResponse(self.status_code, QUOTES_PAYLOAD)

    async def get_price_history_every_five_minutes(self, symbol, **kwargs):
        self.calls.append(("history_5m", symbol, kwargs))
        return FakeResponse(self.status_code, CANDLES_PAYLOAD)

    async def close_async_session(self):
        self.closed = True


def make_broker(client):
    return SchwabBroker(client_factory=lambda: client)


# Parsing (no network)
def test_parse_quotes_converts_prices_and_time():
    quotes = parse_quotes(QUOTES_PAYLOAD, now=NOW)
    aapl = quotes["AAPL"]
    assert aapl.bid == Decimal("352.53")
    assert aapl.ask == Decimal("352.57")
    assert aapl.spread == Decimal("0.04")
    assert aapl.volume == 15451298
    assert aapl.timestamp == datetime(2026, 12, 8, 19, 26, 20, tzinfo=UTC)
    assert aapl.previous_close == Decimal("350.0")
    assert "errors" not in quotes


def test_parse_quotes_uses_now_when_quote_time_is_missing():
    payload = {"MSFT": {"quote": {"lastPrice": 475.93}}}
    assert parse_quotes(payload, now=NOW)["MSFT"].timestamp == NOW


def test_parse_candles_builds_bars_oldest_first():
    bars = parse_candles("AAPL", Timeframe.MINUTE_5, CANDLES_PAYLOAD)
    assert len(bars) == 2
    assert bars[0].open == Decimal("352.0")
    assert bars[1].start > bars[0].start
    assert all(bar.timeframe is Timeframe.MINUTE_5 for bar in bars)


# Broker behavior (fake client)
@pytest.mark.asyncio
async def test_get_quotes_uppercases_symbols():
    client = FakeClient()
    async with make_broker(client) as broker:
        quotes = await broker.get_quotes([" aapl ", "zzzz"])
    assert client.calls == [("get_quotes", ["AAPL", "ZZZZ"])]
    assert list(quotes) == ["AAPL"]


@pytest.mark.asyncio
async def test_http_error_becomes_broker_error():
    async with make_broker(FakeClient(status_code=401)) as broker:
        with pytest.raises(BrokerError, match="HTTP 401"):
            await broker.get_quotes(["AAPL"])


@pytest.mark.asyncio
async def test_get_history_calls_matching_method_with_extended_hours():
    client = FakeClient()
    start = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
    async with make_broker(client) as broker:
        bars = await broker.get_history("aapl", Timeframe.MINUTE_5, start, NOW)
    name, symbol, kwargs = client.calls[0]
    assert (name, symbol) == ("history_5m", "AAPL")
    assert kwargs == {"start_datetime": start,
                      "end_datetime": NOW, "need_extended_hours_data": True}
    assert len(bars) == 2


@pytest.mark.asyncio
async def test_unsupported_timeframe_raises_broker_error():
    async with make_broker(FakeClient()) as broker:
        with pytest.raises(BrokerError, match="not supported"):
            await broker.get_history("AAPL", Timeframe.HOUR_1, NOW, NOW)


@pytest.mark.asyncio
async def test_calls_before_connect_raise_broker_error():
    with pytest.raises(BrokerError, match="not connected"):
        await make_broker(FakeClient()).get_quotes(["AAPL"])


@pytest.mark.asyncio
async def test_close_ends_the_client_session():
    client = FakeClient()
    async with make_broker(client):
        pass
    assert client.closed
