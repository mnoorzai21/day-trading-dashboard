"""Tests for the history backfill job."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.brokers.models import Bar, Timeframe
from app.history.backfill import LOOKBACK, backfill, backfill_symbol
from app.storage.bars import BarStore
from app.storage.migrate import migrate

NOW = datetime(2026, 12, 9, 21, 0, tzinfo=UTC)
M1 = Timeframe.MINUTE_1
D1 = Timeframe.DAY_1


def make_bar(
    start: datetime, symbol: str = "AAPL", timeframe: Timeframe = M1, close: str = "10.25"
) -> Bar:
    return Bar(
        symbol=symbol,
        timeframe=timeframe,
        start=start,
        open=Decimal("10.00"),
        high=Decimal("10.50"),
        low=Decimal("9.95"),
        close=Decimal(close),
        volume=1_000,
    )


class FakeBroker:
    """Only implements get_history. Records every call so tests can check the time range."""

    def __init__(self, bars: list[Bar] | None = None, fail: set[str] | None = None) -> None:
        self.bars = bars or []
        self.fail = fail or set()
        self.calls: list[tuple[str, Timeframe, datetime, datetime]] = []

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        self.calls.append((symbol, timeframe, start, end))
        if symbol in self.fail:
            raise RuntimeError(f"no data for {symbol}")
        return [
            bar
            for bar in self.bars
            if bar.symbol == symbol and bar.timeframe == timeframe and start <= bar.start < end
        ]


class SloppyBroker(FakeBroker):
    """Like Schwab: returns every bar it has, ignoring the requested range."""

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        self.calls.append((symbol, timeframe, start, end))
        return [bar for bar in self.bars if bar.symbol == symbol and bar.timeframe == timeframe]


@pytest.fixture
def store(tmp_path: Path) -> BarStore:
    path = tmp_path / "test.sqlite3"
    migrate(db_file=path)
    return BarStore(db_file=path)


@pytest.mark.asyncio
async def test_first_run_uses_the_lookback_window(store: BarStore) -> None:
    broker = FakeBroker()

    await backfill_symbol(broker, store, "AAPL", M1, NOW)

    assert broker.calls == [("AAPL", M1, NOW - LOOKBACK[M1], NOW)]


@pytest.mark.asyncio
async def test_saves_the_bars_it_fetches(store: BarStore) -> None:
    bars = [make_bar(NOW - timedelta(minutes=m)) for m in (3, 2, 1)]
    broker = FakeBroker(bars)

    saved = await backfill_symbol(broker, store, "AAPL", M1, NOW)

    assert saved == 3
    assert store.load("AAPL", M1, NOW - timedelta(hours=1), NOW) == bars


@pytest.mark.asyncio
async def test_replaces_the_newest_stored_bar(store: BarStore) -> None:
    last = NOW - timedelta(minutes=5)
    store.save([make_bar(last, close="10.25")])  # saved mid-minute, incomplete
    broker = FakeBroker([make_bar(last, close="10.40"),
                        make_bar(last + timedelta(minutes=1))])

    saved = await backfill_symbol(broker, store, "AAPL", M1, NOW)

    # the whole window, to find any holes
    assert broker.calls[0][2] == NOW - LOOKBACK[M1]
    assert saved == 2
    loaded = store.load("AAPL", M1, last, NOW)
    assert len(loaded) == 2
    assert loaded[0].close == Decimal("10.40")


@pytest.mark.asyncio
async def test_saves_nothing_when_the_broker_has_nothing_new(store: BarStore) -> None:
    store.save([make_bar(NOW)])
    broker = FakeBroker()

    assert await backfill_symbol(broker, store, "AAPL", M1, NOW) == 0


@pytest.mark.asyncio
async def test_normalizes_the_symbol(store: BarStore) -> None:
    broker = FakeBroker()

    await backfill_symbol(broker, store, " aapl ", M1, NOW)

    assert broker.calls[0][0] == "AAPL"


@pytest.mark.asyncio
async def test_backfill_covers_every_symbol_and_timeframe(store: BarStore) -> None:
    bars = [
        make_bar(NOW - timedelta(minutes=1), symbol="AAPL"),
        make_bar(NOW - timedelta(minutes=1), symbol="TSLA"),
        make_bar(NOW - timedelta(days=1), symbol="AAPL", timeframe=D1),
    ]
    broker = FakeBroker(bars)

    report = await backfill(broker, store, ["AAPL", "TSLA"], [M1, D1], now=NOW)

    assert report.saved == {"AAPL 1m": 1,
                            "AAPL 1d": 1, "TSLA 1m": 1, "TSLA 1d": 0}
    assert report.failed == {}
    assert report.total_saved == 3


@pytest.mark.asyncio
async def test_one_failure_does_not_stop_the_rest(store: BarStore) -> None:
    broker = FakeBroker([make_bar(NOW - timedelta(minutes=1))], fail={"BAD"})

    report = await backfill(broker, store, ["BAD", "AAPL"], [M1], now=NOW)

    assert report.failed == {"BAD 1m": "no data for BAD"}
    assert report.saved == {"AAPL 1m": 1}


@pytest.mark.asyncio
async def test_ignores_bars_outside_the_requested_range(store: BarStore) -> None:
    start = NOW - LOOKBACK[M1]
    last = NOW - timedelta(minutes=5)
    store.save([make_bar(last)])
    outside = [make_bar(start - timedelta(minutes=m))
               for m in (3, 2, 1)] + [make_bar(NOW)]
    broker = SloppyBroker(
        [*outside, make_bar(last), make_bar(last + timedelta(minutes=1))])

    saved = await backfill_symbol(broker, store, "AAPL", M1, NOW)

    assert saved == 2  # the refreshed last bar + the new one, not the bars outside the window
