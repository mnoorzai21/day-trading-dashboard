import asyncio
from datetime import datetime

import pytest

from app.brokers.models import Quote
from app.live.state import LiveState
from app.market.metrics import MetricsTracker
from app.market.sessions import MARKET_TZ

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=MARKET_TZ)

pytestmark = pytest.mark.asyncio


def metrics(symbol, last):
    quote = Quote(symbol=symbol, last=last, volume=100, timestamp=NOW)
    return MetricsTracker(symbol).update(quote)


async def next_update(subscription):
    return await asyncio.wait_for(subscription.get(), timeout=1)


async def test_publish_keeps_latest_per_symbol_and_sorted_snapshot():
    state = LiveState()
    state.publish(metrics("TSLA", "360"))
    state.publish(metrics("AAPL", "350"))
    state.publish(metrics("AAPL", "351"))
    assert state.latest("aapl").last == 351
    assert [m.symbol for m in state.snapshot()] == ["AAPL", "TSLA"]


async def test_subscriber_receives_updates_in_order():
    state = LiveState()
    async with state.subscribe() as updates:
        state.publish(metrics("AAPL", "350"))
        state.publish(metrics("AAPL", "351"))
        assert (await next_update(updates)).last == 350
        assert (await next_update(updates)).last == 351


async def test_every_subscriber_gets_each_update():
    state = LiveState()
    async with state.subscribe() as first, state.subscribe() as second:
        state.publish(metrics("SPY", "723"))
        assert (await next_update(first)).symbol == "SPY"
        assert (await next_update(second)).symbol == "SPY"


async def test_leaving_the_block_unsubscribes():
    state = LiveState()
    async with state.subscribe():
        assert state.subscriber_count == 1
    assert state.subscriber_count == 0
    state.publish(metrics("AAPL", "350"))  # no listeners, no error


async def test_slow_subscriber_drops_oldest_updates():
    state = LiveState(queue_size=2)
    async with state.subscribe() as updates:
        for price in ("1", "2", "3"):
            state.publish(metrics("AAPL", price))
        assert updates.dropped == 1
        assert (await next_update(updates)).last == 2  # "1" was dropped
        assert (await next_update(updates)).last == 3


async def test_remove_forgets_a_symbol():
    state = LiveState()
    state.publish(metrics("AAPL", "350"))
    state.remove("aapl")
    assert state.latest("AAPL") is None
    assert state.snapshot() == []
