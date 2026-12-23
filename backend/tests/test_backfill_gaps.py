from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.brokers.models import Bar, Timeframe
from app.history.backfill import backfill_symbol
from app.storage.bars import BarStore
from app.storage.migrate import migrate

NOW = datetime(2026, 12, 23, 20, 0, tzinfo=UTC)


def _bar(minutes_ago: int) -> Bar:
    price = Decimal(100)
    return Bar(
        symbol="SPY",
        timeframe=Timeframe.MINUTE_1,
        start=NOW - timedelta(minutes=minutes_ago),
        open=price,
        high=price,
        low=price,
        close=price,
        volume=10,
    )


class FakeBroker:
    """Has every minute bar of the last 100 minutes."""

    def __init__(self) -> None:
        self.bars = [_bar(m) for m in range(100, 0, -1)]

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        return [bar for bar in self.bars if start <= bar.start < end]


@pytest.fixture
def store(tmp_path: Path) -> BarStore:
    db_file = tmp_path / "test.sqlite3"
    migrate(db_file)
    return BarStore(db_file)


@pytest.mark.asyncio
async def test_fills_a_hole_in_the_middle_of_stored_bars(store: BarStore) -> None:
    # Stored: an older stretch and a newer one, with 80 minutes missing between them
    store.save([_bar(m) for m in range(100, 90, -1)] + [_bar(m)
               for m in range(10, 0, -1)])

    # type: ignore[arg-type]
    saved = await backfill_symbol(FakeBroker(), store, "SPY", Timeframe.MINUTE_1, NOW)

    assert saved == 81  # the 80 missing bars, plus the newest one again
    stored = store.load("SPY", Timeframe.MINUTE_1, NOW -
                        timedelta(minutes=100), NOW)
    assert len(stored) == 100


@pytest.mark.asyncio
async def test_with_nothing_missing_only_the_newest_bar_is_saved_again(store: BarStore) -> None:
    store.save(FakeBroker().bars)

    # type: ignore[arg-type]
    saved = await backfill_symbol(FakeBroker(), store, "SPY", Timeframe.MINUTE_1, NOW)

    assert saved == 1
