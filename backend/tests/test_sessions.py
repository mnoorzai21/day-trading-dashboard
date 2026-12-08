from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.market.calendar import is_trading_day
from app.market.sessions import (
    MARKET_TZ,
    Session,
    current_session,
    trade_date,
    trade_date_window,
)

PACIFIC = ZoneInfo("America/Los_Angeles")


def et(year, month, day, hour, minute=0):
    """A moment in New York time."""
    return datetime(year, month, day, hour, minute, tzinfo=MARKET_TZ)


# Dec 2026: Sat 5, Sun 6, Mon 7, Tue 8, Fri 11; Christmas is Fri 25.
@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (et(2026, 12, 7, 3, 0), Session.OVERNIGHT),
        (et(2026, 12, 7, 8, 0), Session.PRE_MARKET),
        (et(2026, 12, 7, 9, 30), Session.REGULAR),
        (et(2026, 12, 7, 15, 59), Session.REGULAR),
        (et(2026, 12, 7, 16, 0), Session.AFTER_HOURS),
        (et(2026, 12, 7, 20, 30), Session.CLOSED),
        (et(2026, 12, 7, 22, 0), Session.OVERNIGHT),
        (et(2026, 12, 6, 22, 0), Session.OVERNIGHT),
        (et(2026, 12, 6, 15, 0), Session.CLOSED),
        (et(2026, 12, 5, 12, 0), Session.CLOSED),
        (et(2026, 12, 11, 21, 0), Session.CLOSED),
        (et(2026, 12, 25, 10, 0), Session.CLOSED),
        (et(2026, 12, 24, 22, 0), Session.CLOSED),
    ],
    ids=[
        "overnight before dawn",
        "pre-market",
        "regular opens 9:30",
        "regular last minute",
        "after-hours starts 4:00",
        "daily pause",
        "overnight evening",
        "sunday night opens week",
        "sunday afternoon closed",
        "saturday closed",
        "friday night closed",
        "christmas closed",
        "night before christmas closed",
    ],
)
def test_current_session(moment, expected):
    assert current_session(moment) is expected


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 12, 8, 16, 59, tzinfo=PACIFIC), date(2026, 12, 8)),
        (datetime(2026, 12, 8, 17, 0, tzinfo=PACIFIC), date(2026, 12, 9)),
        (et(2026, 12, 6, 22, 0), date(2026, 12, 7)),
    ],
    ids=["4:59 PM PT is today", "5:00 PM PT is tomorrow", "sunday night is monday"],
)
def test_trade_date_rolls_over_at_8pm_eastern(moment, expected):
    assert trade_date(moment) == expected


def test_works_with_pacific_time_input():
    assert current_session(
        datetime(2026, 12, 8, 5, 0, tzinfo=PACIFIC)) is Session.PRE_MARKET


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 7, 14, 13, 30, tzinfo=UTC),
         Session.REGULAR),  # summer: 9:30 AM EDT
        (datetime(2026, 12, 8, 13, 30, tzinfo=UTC),
         Session.PRE_MARKET),  # winter: 8:30 AM EST
    ],
    ids=["summer daylight time", "winter standard time"],
)
def test_daylight_saving_time_is_handled(moment, expected):
    assert current_session(moment) is expected


def test_datetime_without_time_zone_is_rejected():
    with pytest.raises(ValueError):
        current_session(datetime(2026, 12, 8, 10, 0))


def test_trade_date_window_runs_8pm_to_8pm_eastern_in_utc():
    start, end = trade_date_window(date(2026, 12, 8))
    assert start == datetime(
        2026, 12, 8, 1, 0, tzinfo=UTC)  # Dec 7, 8:00 PM EST
    assert end == datetime(2026, 12, 9, 1, 0, tzinfo=UTC)  # Dec 8, 8:00 PM EST


@pytest.mark.parametrize(
    ("session", "expected"),
    [
        (Session.OVERNIGHT, True),
        (Session.PRE_MARKET, True),
        (Session.REGULAR, False),
        (Session.AFTER_HOURS, True),
        (Session.CLOSED, False),
    ],
)
def test_extended_sessions(session, expected):
    assert session.is_extended is expected


# Calendar
@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 8), True),
        (date(2026, 12, 12), False),
        (date(2026, 12, 25), False),
        (date(2026, 7, 3), False),
    ],
    ids=["tuesday", "saturday", "christmas", "independence day observed"],
)
def test_is_trading_day(day, expected):
    assert is_trading_day(day) is expected
