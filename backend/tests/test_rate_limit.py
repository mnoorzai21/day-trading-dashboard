import pytest

from app.brokers.rate_limit import RateLimiter
from app.brokers.schwab.broker import SchwabBroker

pytestmark = pytest.mark.asyncio


class FakeClock:
    """Pretend time: sleeping moves the clock forward instantly."""

    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def time(self):
        return self.now

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def make_limiter(clock, max_calls=2, period=60):
    return RateLimiter(max_calls, period, clock=clock.time, sleep=clock.sleep)


async def test_calls_under_the_limit_do_not_wait():
    clock = FakeClock()
    limiter = make_limiter(clock)
    await limiter.acquire()
    await limiter.acquire()
    assert clock.sleeps == []


async def test_extra_call_waits_until_the_oldest_leaves_the_window():
    clock = FakeClock()
    limiter = make_limiter(clock)
    await limiter.acquire()  # t=0
    await limiter.acquire()  # t=0
    await limiter.acquire()  # window full -> waits until t=60
    assert clock.sleeps == [60]
    assert clock.now == 60


async def test_calls_spread_over_time_do_not_wait():
    clock = FakeClock()
    limiter = make_limiter(clock)
    await limiter.acquire()  # t=0
    clock.now = 30
    await limiter.acquire()  # t=30
    clock.now = 61
    await limiter.acquire()  # the t=0 call has left the window
    assert clock.sleeps == []


async def test_never_more_than_max_calls_in_any_window():
    clock = FakeClock()
    limiter = make_limiter(clock, max_calls=3, period=10)
    call_times = []
    for _ in range(10):
        await limiter.acquire()
        call_times.append(clock.now)
    for t in call_times:
        in_window = [c for c in call_times if t <= c < t + 10]
        assert len(in_window) <= 3


@pytest.mark.parametrize(("max_calls", "period"), [(0, 60), (5, 0), (-1, 60)])
async def test_invalid_settings_are_rejected(max_calls, period):
    with pytest.raises(ValueError):
        RateLimiter(max_calls, period)


class CountingClient:
    def __init__(self):
        self.calls = 0

    async def get_quotes(self, symbols):
        self.calls += 1
        return FakeResponse()

    async def close_async_session(self):
        pass


class FakeResponse:
    status_code = 200

    def json(self):
        return {}


async def test_schwab_requests_go_through_the_limiter():
    clock = FakeClock()
    client = CountingClient()
    broker = SchwabBroker(
        client_factory=lambda: client,
        rate_limiter=make_limiter(clock, max_calls=1, period=60),
    )
    async with broker:
        await broker.get_quotes(["AAPL"])
        # second request must wait a full minute
        await broker.get_quotes(["AAPL"])
    assert client.calls == 2
    assert clock.sleeps == [60]
