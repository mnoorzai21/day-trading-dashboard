"""Market sessions and trading days, always computed in New York time.

Daily schedule (Eastern time), 23 hours a day from Sunday 9:00 PM to Friday 8:00 PM:
    Overnight     9:00 PM - 4:00 AM
    Pre-market    4:00 AM - 9:30 AM
    Regular       9:30 AM - 4:00 PM
    After-hours   4:00 PM - 8:00 PM
    Daily pause   8:00 PM - 9:00 PM

A trading day starts at 8:00 PM ET the evening before (5:00 PM PT). So a trade at
10:00 PM ET on Sunday belongs to Monday's trading day.
"""

from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from app.market.calendar import is_trading_day

MARKET_TZ = ZoneInfo("America/New_York")

PRE_MARKET_START = time(4, 0)
REGULAR_START = time(9, 30)
REGULAR_END = time(16, 0)
AFTER_HOURS_END = time(20, 0)
OVERNIGHT_START = time(21, 0)
TRADE_DATE_RESET = time(20, 0)


class Session(StrEnum):
    OVERNIGHT = "overnight"
    PRE_MARKET = "pre_market"
    REGULAR = "regular"
    AFTER_HOURS = "after_hours"
    CLOSED = "closed"

    @property
    def is_extended(self) -> bool:
        """True for sessions where only limit orders are allowed."""
        return self in (Session.OVERNIGHT, Session.PRE_MARKET, Session.AFTER_HOURS)


def to_market_time(moment: datetime) -> datetime:
    """Convert a time-zone-aware datetime to New York time."""
    if moment.tzinfo is None:
        raise ValueError("datetime must include a time zone")
    return moment.astimezone(MARKET_TZ)


def trade_date(moment: datetime) -> date:
    """The trading day a moment belongs to. Rolls over at 8:00 PM ET."""
    local = to_market_time(moment)
    if local.time() >= TRADE_DATE_RESET:
        return local.date() + timedelta(days=1)
    return local.date()


def current_session(moment: datetime) -> Session:
    """Which market session a moment falls in."""
    local = to_market_time(moment)
    if not is_trading_day(trade_date(local)):
        return Session.CLOSED  # weekends and holidays

    now = local.time()
    if now >= OVERNIGHT_START or now < PRE_MARKET_START:
        return Session.OVERNIGHT
    if now < REGULAR_START:
        return Session.PRE_MARKET
    if now < REGULAR_END:
        return Session.REGULAR
    if now < AFTER_HOURS_END:
        return Session.AFTER_HOURS
    return Session.CLOSED  # daily pause, 8:00 - 9:00 PM ET


def trade_date_window(day: date) -> tuple[datetime, datetime]:
    """Start and end (UTC) of a trading day: 8:00 PM ET the evening before to 8:00 PM ET."""
    start = datetime.combine(day - timedelta(days=1),
                             TRADE_DATE_RESET, tzinfo=MARKET_TZ)
    end = datetime.combine(day, TRADE_DATE_RESET, tzinfo=MARKET_TZ)
    return start.astimezone(UTC), end.astimezone(UTC)
