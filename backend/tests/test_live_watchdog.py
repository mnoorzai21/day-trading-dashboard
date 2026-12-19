"""The live feed must recover by itself: from a silent connection, and from a failed feed."""

import asyncio
from collections.abc import AsyncIterator, Sequence
from contextlib import aclosing
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Self

import pytest

from app.brokers.base import BrokerError
from app.brokers.models import Quote
from app.brokers.rate_limit import RateLimiter
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.live.service import LiveService

NOW = datetime(2026, 12, 18, 19, 36, tzinfo=UTC)  # 2:36 PM ET


async def _no_wait(_: float) -> None:
    return None


# --- the broker: a silent connection is reconnected ---


class SilentStream:
    """Opens fine, then never sends anything: the connection that froze the feed."""

    def __init__(self) -> None:
        self.logins = 0

    def add_level_one_equity_handler(self, handler: Any) -> None:
        pass

    async def login(self) -> None:
        self.logins += 1

    async def logout(self) -> None:
        pass

    async def level_one_equity_subs(self, keys: Sequence[str], fields: Any = None) -> None:
        pass

    async def handle_message(self) -> None:
        await asyncio.Event().wait()  # waits forever


class TalkingStream(SilentStream):
    """A healthy connection: every message carries a new AAPL price."""

    def __init__(self) -> None:
        super().__init__()
        self._handler: Any = None
        self._price = 337

    def add_level_one_equity_handler(self, handler: Any) -> None:
        self._handler = handler

    async def handle_message(self) -> None:
        self._price += 1
        self._handler(
            {"content": [{"key": "AAPL", "LAST_PRICE": self._price}]})


def test_a_silent_connection_is_replaced_by_a_new_one() -> None:
    silent, talking = SilentStream(), TalkingStream()
    streams = iter([silent, talking])

    async def first_quote() -> Quote | Any:
        broker = SchwabBroker(
            client_factory=object,
            stream_factory=lambda client: next(streams),
            sleep=_no_wait,
            rate_limiter=RateLimiter(100, period=60),
            stall_seconds=0.01,
        )
        await broker.connect()
        async with aclosing(broker.stream_market(["AAPL"])) as events:
            async for event in events:
                return event

    quote = asyncio.run(first_quote())

    # gave up on the silent one, reconnected
    assert (silent.logins, talking.logins) == (1, 1)
    assert quote.symbol == "AAPL"


# --- the live service: a failed feed starts again ---


class FlakyBroker:
    """Fails its first stream like a broker that gave up reconnecting, then streams a quote."""

    attempts = 0

    async def __aenter__(self) -> Self:
        FlakyBroker.attempts += 1
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def get_history(self, *args: Any) -> list[Any]:
        return []

    async def stream_market(self, symbols: Any, focus: Any = None) -> AsyncIterator[Quote]:
        if FlakyBroker.attempts == 1:
            raise BrokerError(
                "schwab: stream lost and reconnect failed (no data for 60s)")
        yield Quote(symbol="AAPL", last=Decimal("337.90"), volume=100, timestamp=NOW)


@pytest.mark.asyncio
async def test_a_failed_feed_starts_again_by_itself() -> None:
    FlakyBroker.attempts = 0
    service = LiveService(broker_factory=FlakyBroker,
                          restart_delays=(5,), sleep=_no_wait)

    service.start(["AAPL"])
    await service.join()

    assert FlakyBroker.attempts == 2
    # the second stream ended normally (fakes end)
    assert service.status == "stopped"
    assert service.error is None
    assert service.state.latest("AAPL") is not None


class ExpiredLoginBroker(FlakyBroker):
    async def __aenter__(self) -> Self:
        FlakyBroker.attempts += 1
        raise SchwabAuthError("Schwab login expired: run the login command")


@pytest.mark.asyncio
async def test_an_expired_login_stops_instead_of_retrying() -> None:
    FlakyBroker.attempts = 0
    service = LiveService(broker_factory=ExpiredLoginBroker, sleep=_no_wait)

    service.start(["AAPL"])
    await service.join()

    assert FlakyBroker.attempts == 1
    assert service.status == "error"
    assert "login" in (service.error or "")
