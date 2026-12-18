"""The Schwab stream follows watchlist changes with ADD and UNSUBS, never SUBS."""

import asyncio
from collections.abc import Callable, Sequence
from contextlib import aclosing
from typing import Any

from app.brokers.rate_limit import RateLimiter
from app.brokers.schwab.book import BookFocus
from app.brokers.schwab.broker import SchwabBroker
from app.brokers.symbols import StreamSymbols


class FakeStream:
    """Records Level 1 subscription calls. Each message first runs the next scripted step."""

    def __init__(self, steps: Sequence[Callable[[], None]]) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self._steps = list(steps)
        self._count = 0
        self._level_one: Callable[[dict[str, Any]], None] | None = None

    def add_level_one_equity_handler(self, handler: Callable[[dict[str, Any]], None]) -> None:
        self._level_one = handler

    def add_nasdaq_book_handler(self, handler: Any) -> None:
        pass

    def add_nyse_book_handler(self, handler: Any) -> None:
        pass

    async def login(self) -> None:
        pass

    async def logout(self) -> None:
        pass

    async def level_one_equity_subs(self, keys: Sequence[str], fields: Any = None) -> None:
        self.calls.append(("subs", list(keys)))

    async def level_one_equity_add(self, keys: Sequence[str], fields: Any = None) -> None:
        self.calls.append(("add", list(keys)))

    async def level_one_equity_unsubs(self, keys: Sequence[str]) -> None:
        self.calls.append(("unsubs", list(keys)))

    async def nasdaq_book_subs(self, keys: Sequence[str]) -> None:
        pass

    async def nasdaq_book_unsubs(self, keys: Sequence[str]) -> None:
        pass

    async def nyse_book_subs(self, keys: Sequence[str]) -> None:
        pass

    async def nyse_book_unsubs(self, keys: Sequence[str]) -> None:
        pass

    async def handle_message(self) -> None:
        if self._steps:
            self._steps.pop(0)()
        self._count += 1
        assert self._level_one is not None
        # A new price each time, so every message yields a quote
        self._level_one(
            {"content": [{"key": "SPY", "LAST_PRICE": self._count}]})


def run(
    stream: FakeStream, symbols: StreamSymbols, focus: BookFocus | None, messages: int
) -> None:
    async def consume() -> None:
        broker = SchwabBroker(
            client_factory=object,
            stream_factory=lambda client: stream,
            rate_limiter=RateLimiter(100, period=60),
        )
        await broker.connect()
        seen = 0
        async with aclosing(broker.stream_market(symbols, focus)) as events:
            async for _ in events:
                seen += 1
                if seen == messages:
                    break

    asyncio.run(consume())


def test_adds_and_drops_watchlist_symbols_while_streaming():
    symbols = StreamSymbols(["SPY", "AAPL"])
    stream = FakeStream([
        lambda: symbols.set(["SPY", "AAPL", "NVQL"]),
        lambda: symbols.set(["SPY", "NVQL"]),
    ])
    run(stream, symbols, None, messages=3)
    assert stream.calls == [
        ("subs", ["SPY", "AAPL"]),
        ("add", ["NVQL"]),
        ("unsubs", ["AAPL"]),
    ]


def test_keeps_the_charted_symbol_until_the_chart_moves():
    symbols = StreamSymbols(["SPY", "AAPL"])
    focus = BookFocus()
    focus.set("AAPL")
    stream = FakeStream([
        # AAPL leaves the watchlist while it's charted
        lambda: symbols.set(["SPY"]),
        lambda: focus.set("SPY"),  # then the chart moves away
    ])
    run(stream, symbols, focus, messages=3)
    assert stream.calls == [
        ("subs", ["SPY", "AAPL"]),
        ("unsubs", ["AAPL"]),  # only once the chart left it
    ]


def test_a_charted_symbol_that_joins_the_watchlist_stays_after_the_chart_moves():
    symbols = StreamSymbols(["SPY"])
    focus = BookFocus()
    focus.set("NVQL")
    stream = FakeStream([
        # the charted symbol joins the watchlist
        lambda: symbols.set(["SPY", "NVQL"]),
        lambda: focus.set("SPY"),  # then the chart moves away
    ])
    run(stream, symbols, focus, messages=3)
    assert stream.calls == [
        ("subs", ["SPY"]),
        # added as the charted extra, never added twice or dropped
        ("add", ["NVQL"]),
    ]
