"""Historical bars from the local database, for the chart panel.

With `fill=true`, missing or stale bars are fetched from the broker first and saved, so a
symbol that was never backfilled (for example one picked from the scanner) still charts.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import BarStoreDep, BrokerFactoryDep
from app.brokers.base import BrokerError
from app.brokers.models import Bar, Timeframe
from app.brokers.schwab.auth import SchwabAuthError
from app.storage.bars import BarStore

logger = logging.getLogger(__name__)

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

# With fill=true, stored bars older than this are topped up from the broker.
STALE_AFTER: dict[Timeframe, timedelta] = {
    Timeframe.MINUTE_1: timedelta(minutes=2),
    Timeframe.MINUTE_5: timedelta(minutes=10),
    Timeframe.MINUTE_15: timedelta(minutes=30),
    Timeframe.HOUR_1: timedelta(hours=2),
    Timeframe.DAY_1: timedelta(days=1),
}


@router.get("/api/bars", response_model=list[Bar], tags=["market data"])
async def get_bars(
    store: BarStoreDep,
    broker_factory: BrokerFactoryDep,
    symbol: Annotated[str, Query(min_length=1, max_length=12)],
    timeframe: Timeframe = Timeframe.MINUTE_1,
    start: datetime | None = None,
    end: datetime | None = None,
    fill: bool = False,
) -> list[Bar]:
    """Stored bars for one symbol, oldest first. Defaults to a recent window."""
    end = end or datetime.now(UTC)
    start = start or end - DEFAULT_WINDOW[timeframe]
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(
            422, detail="start and end need a timezone, e.g. 2026-12-09T14:30:00Z")
    if start >= end:
        raise HTTPException(422, detail="start must be before end")
    if fill:
        await _fill_from_broker(store, broker_factory, symbol.strip().upper(), timeframe, start, end)
    return store.load(symbol, timeframe, start, end)


async def _fill_from_broker(
    store: BarStore,
    broker_factory: BrokerFactoryDep,
        symbol: str,
    timeframe: Timeframe,
    start: datetime,
    end: datetime,
) -> None:
    """Fetch and save the bars between the newest stored bar (or `start`) and `end`."""
    latest = store.latest_start(symbol, timeframe)
    if latest is not None and end - latest <= STALE_AFTER[timeframe]:
        return  # fresh enough: no broker call
    fetch_from = start if latest is None else max(start, latest)
    try:
        async with broker_factory() as broker:
            bars = await broker.get_history(symbol, timeframe, fetch_from, end)
    except (BrokerError, SchwabAuthError) as exc:
        logger.warning("Could not fill %s %s bars: %s",
                       symbol, timeframe.value, exc)
        return  # serve what's stored; the chart still loads
    store.save(bars)

