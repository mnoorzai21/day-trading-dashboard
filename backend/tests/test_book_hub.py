"""Tests for BookHub: who gets which books, and where the stream's focus points."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.brokers.models import OrderBook
from app.brokers.schwab.book import BookFocus
from app.live.books import BookHub


def book(symbol: str) -> OrderBook:
    return OrderBook(symbol=symbol, book="NASDAQ", time=datetime.now(UTC))


async def nothing_arrives(subscription) -> bool:
    try:
        await asyncio.wait_for(subscription.get(), timeout=0.05)
    except TimeoutError:
        return True
    return False


@pytest.mark.asyncio
async def test_watching_sets_the_focus_and_leaving_clears_it():
    focus = BookFocus()
    hub = BookHub(focus)

    async with hub.watch("tsla"):
        assert focus.symbol == "TSLA"
        assert hub.watcher_count == 1

    assert focus.symbol is None
    assert hub.watcher_count == 0


@pytest.mark.asyncio
async def test_newest_watcher_takes_the_focus_then_hands_it_back():
    focus = BookFocus()
    hub = BookHub(focus)

    async with hub.watch("TSLA"):
        async with hub.watch("AAPL"):
            assert focus.symbol == "AAPL"
        assert focus.symbol == "TSLA"


@pytest.mark.asyncio
async def test_books_go_only_to_watchers_of_that_symbol():
    hub = BookHub(BookFocus())

    async with hub.watch("TSLA") as tsla, hub.watch("AAPL") as aapl:
        hub.publish(book("AAPL"))

        assert (await asyncio.wait_for(aapl.get(), timeout=1)).symbol == "AAPL"
        assert await nothing_arrives(tsla)


@pytest.mark.asyncio
async def test_a_slow_watcher_keeps_only_the_newest_books():
    hub = BookHub(BookFocus(), queue_size=2)

    async with hub.watch("TSLA") as watcher:
        for _ in range(5):
            hub.publish(book("TSLA"))

        assert watcher.dropped == 3
