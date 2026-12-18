"""The market clock: which session it is right now in New York, by the exchange calendar.

Live metrics carry the session of their LAST quote, which stays behind when a stock stops
trading (halted, or quiet overnight). The dashboard uses this clock for "now" instead.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.market.sessions import Session, current_session, trade_date

router = APIRouter(tags=["market"])


def _utcnow() -> datetime:
    return datetime.now(UTC)


clock: Callable[[], datetime] = _utcnow  # tests swap this for a fixed time


class MarketClock(BaseModel):
    now: datetime
    session: Session
    trade_date: date


@router.get("/api/market/clock", response_model=MarketClock)
def market_clock() -> MarketClock:
    """The current session: overnight, pre_market, regular, after_hours or closed."""
    now = clock()
    return MarketClock(now=now, session=current_session(now), trade_date=trade_date(now))
