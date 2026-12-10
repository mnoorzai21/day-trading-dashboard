"""Historical bars from the local database, for the chart panel."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import BarStoreDep
from app.brokers.models import Bar, Timeframe

router = APIRouter()

# How much history to return when the request gives no start time.
DEFAULT_WINDOW: dict[Timeframe, timedelta] = {
    # 5 days, so the previous trading day is complete even after a weekend plus a holiday.
    Timeframe.MINUTE_1: timedelta(days=5),
    Timeframe.MINUTE_5: timedelta(days=5),
    Timeframe.MINUTE_15: timedelta(days=10),
    Timeframe.HOUR_1: timedelta(days=30),
    Timeframe.DAY_1: timedelta(days=365),
}


@router.get("/api/bars", response_model=list[Bar], tags=["market data"])
def get_bars(
    store: BarStoreDep,
    symbol: Annotated[str, Query(min_length=1, max_length=12)],
    timeframe: Timeframe = Timeframe.MINUTE_1,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[Bar]:
    """Stored bars for one symbol, oldest first. Defaults to a recent window."""
    end = end or datetime.now(UTC)
    start = start or end - DEFAULT_WINDOW[timeframe]
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(
            422, detail="start and end need a timezone, e.g. 2026-12-09T14:30:00Z")
    if start >= end:
        raise HTTPException(422, detail="start must be before end")
    return store.load(symbol, timeframe, start, end)
