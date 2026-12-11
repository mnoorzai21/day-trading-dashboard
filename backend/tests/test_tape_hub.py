"""Tests for TapeHub, and for the feed turning quotes into trades."""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.brokers.models import Quote
from app.live.feed import run_feed
from app.live.state import LiveState
from app.live.tape import TapeHub
from app.market.metrics import MetricsEngine
from app.market.tape import Trade

T0 = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


def trade(symbol: str = "TSLA", size: int = 100) -> Trade:
    return Trade(symbol=symbol, time=T0, price=Decimal("348.50"), size=size, side="buy")


def test_keeps_only_the_most_recent_trades() -> None:
    hub = TapeHub(history_size=3)
    for size in range(1, 6):
        hub.publish(trade(size=size))

    assert [t.size for t in hub.recent("tsla")] == [3, 4, 5]
    assert hub.recent("AAPL") == []


@pytest.mark.asyncio
async def test_trades_go_only_to_watchers_of_that_symbol() -> None:
    hub = TapeHub()

    async with hub.watch("TSLA") as tsla, hub.watch("AAPL") as aapl:
        assert hub.watcher_count == 2
        hub.publish(trade("TSLA"))

        assert (await asyncio.wait_for(tsla.get(), timeout=1)).symbol == "TSLA"
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(aapl.get(), timeout=0.05)

    assert hub.watcher_count == 0


class QuoteBroker:
    def __init__(self, quotes):
        self.quotes = quotes

    async def stream_market(self, symbols, focus=None):
        for quote in self.quotes:
            yield quote


@pytest.mark.asyncio
async def test_the_feed_turns_volume_increases_into_trades() -> None:
    quotes = [
        Quote(
            symbol="TSLA",
            bid=Decimal("348.40"),
            ask=Decimal("348.60"),
            last=Decimal(last),
            volume=volume,
            timestamp=T0 + timedelta(seconds=i),
        )
        for i, (last, volume) in enumerate([("348.50", 1_000), ("348.60", 1_300)])
    ]
    tape = TapeHub()

    await run_feed(QuoteBroker(quotes), MetricsEngine(), LiveState(), ["TSLA"], tape=tape)

    [only] = tape.recent("TSLA")
    assert only.size == 300
    assert only.side == "buy"
