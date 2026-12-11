from datetime import datetime

import pytest

from app.brokers import BrokerError
from app.brokers.models import Bar, Quote, Timeframe
from app.live.feed import prepare_metrics, run_feed
from app.live.state import LiveState
from app.market.metrics import MetricsEngine
from app.market.sessions import MARKET_TZ, Session

pytestmark = pytest.mark.asyncio


def et(day, hour, minute=0):
    """A moment in New York time in December 2026 (Mon 7, Tue 8)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=MARKET_TZ)


def bar(symbol, at, high, volume):
    return Bar(
        symbol=symbol,
        timeframe=Timeframe.MINUTE_1,
        start=at,
        open=high,
        high=high,
        low=high,
        close=high,
        volume=volume,
    )


class StubBroker:
    """Returns canned history and streams a fixed list of quotes, then stops."""

    def __init__(self, bars=None, quotes=None, failing=()):
        self.bars = bars or []
        self.quotes = quotes or []
        self.failing = set(failing)

    async def get_history(self, symbol, timeframe, start, end):
        if symbol in self.failing:
            raise BrokerError(f"no history for {symbol}")
        return [b for b in self.bars if b.symbol == symbol]

    async def stream_quotes(self, symbols):
        for quote in self.quotes:
            yield quote

    async def stream_market(self, symbols, focus=None):
        async for quote in self.stream_quotes(symbols):
            yield quote


async def test_prepare_builds_profile_from_past_days_and_seeds_today():
    broker = StubBroker(
        bars=[
            bar("AAPL", et(7, 9, 30), "100", 1000),  # yesterday -> profile
            bar("AAPL", et(8, 9, 30), "105", 500),  # today -> seed
        ]
    )
    engine = MetricsEngine()
    await prepare_metrics(broker, engine, ["AAPL"], now=et(8, 10, 0))

    tracker = engine.tracker("AAPL")
    assert tracker.volume_profile.days(Session.REGULAR) == 1
    m = tracker.update(Quote(symbol="AAPL", last="104",
                       volume=9000, timestamp=et(8, 10, 0)))
    assert m.high == 105  # from today's seeded bar, not yesterday's


async def test_prepare_skips_symbols_whose_history_fails():
    broker = StubBroker(
        bars=[bar("SPY", et(8, 9, 30), "723", 100)], failing={"AAPL"})
    engine = MetricsEngine()
    await prepare_metrics(broker, engine, ["AAPL", "SPY"], now=et(8, 10, 0))
    assert engine.tracker("AAPL").volume_profile is None
    assert engine.tracker("SPY").volume_profile is not None


async def test_run_feed_publishes_metrics_for_each_quote():
    broker = StubBroker(
        quotes=[
            Quote(symbol="AAPL", last="350",
                  volume=100, timestamp=et(8, 10, 0)),
            Quote(symbol="TSLA", last="360",
                  volume=100, timestamp=et(8, 10, 1)),
        ]
    )
    state = LiveState()
    await run_feed(broker, MetricsEngine(), state, ["AAPL", "TSLA"])
    assert [m.symbol for m in state.snapshot()] == ["AAPL", "TSLA"]
