from datetime import datetime
from decimal import Decimal

import pytest

from app.brokers.models import Bar, Quote, Timeframe
from app.market.metrics import MetricsTracker
from app.market.rvol import VolumeProfile, session_minute
from app.market.sessions import MARKET_TZ, Session


def et(day, hour, minute=0, second=0):
    """A moment in New York time in December 2026 (Thu 3, Fri 4, Tue 8)."""
    return datetime(2026, 12, day, hour, minute, second, tzinfo=MARKET_TZ)


def bar(at, volume):
    return Bar(
        symbol="AAPL",
        timeframe=Timeframe.MINUTE_1,
        start=at,
        open="10",
        high="10",
        low="10",
        close="10",
        volume=volume,
    )


# Two past days, first two minutes of the regular session
PAST_BARS = [
    bar(et(3, 9, 30), 100),  # Thu cumulative: 100
    bar(et(3, 9, 31), 100),  # Thu cumulative: 200
    bar(et(4, 9, 30), 300),  # Fri cumulative: 300
    bar(et(4, 9, 31), 100),  # Fri cumulative: 400
]


@pytest.mark.parametrize(
    ("session", "moment", "expected"),
    [
        (Session.REGULAR, et(8, 9, 30), 0),
        (Session.REGULAR, et(8, 9, 45, 30), 15),
        (Session.REGULAR, et(8, 15, 59), 389),
        (Session.REGULAR, et(8, 16, 0), None),
        (Session.PRE_MARKET, et(8, 4, 0), 0),
        (Session.OVERNIGHT, et(8, 22, 0), None),
    ],
    ids=[
        "open is minute 0",
        "mid-minute rounds down",
        "last regular minute",
        "after the close",
        "pre-market start",
        "overnight not profiled",
    ],
)
def test_session_minute(session, moment, expected):
    assert session_minute(session, moment) == expected


def test_profile_averages_cumulative_volume_by_minute():
    profile = VolumeProfile.from_bars(PAST_BARS)
    assert profile.days(Session.REGULAR) == 2
    assert profile.expected_volume(
        Session.REGULAR, 0) == 200  # (100 + 300) / 2
    assert profile.expected_volume(
        Session.REGULAR, 1) == 300  # (200 + 400) / 2
    # no more trades: stays flat
    assert profile.expected_volume(Session.REGULAR, 200) == 300


def test_rvol_compares_today_with_normal_for_this_minute():
    profile = VolumeProfile.from_bars(PAST_BARS)
    # 600 shares by minute 1, when 300 is normal -> RVol 2.0
    assert profile.rvol(Session.REGULAR, et(
        8, 9, 31, 30), 600) == Decimal("2.0")


def test_rvol_is_none_without_history_for_the_session():
    profile = VolumeProfile.from_bars(PAST_BARS)
    assert profile.rvol(Session.PRE_MARKET, et(8, 8, 0), 1000) is None
    assert profile.days(Session.PRE_MARKET) == 0


def test_tracker_reports_rvol_for_the_current_session():
    tracker = MetricsTracker(
        "AAPL", volume_profile=VolumeProfile.from_bars(PAST_BARS))
    tracker.seed_from_bars([bar(et(8, 9, 30), 400), bar(et(8, 9, 31), 200)])
    m = tracker.update(Quote(symbol="AAPL", last="10",
                       volume=5000, timestamp=et(8, 9, 31, 30)))
    assert m.session_volume == 600
    assert m.rvol == Decimal("2.0")


def test_session_volume_counts_live_volume_per_session():
    tracker = MetricsTracker("AAPL")
    tracker.update(Quote(symbol="AAPL", last="10",
                   volume=1000, timestamp=et(8, 8, 0)))
    m = tracker.update(Quote(symbol="AAPL", last="10",
                       volume=1500, timestamp=et(8, 8, 1)))
    assert m.session_volume == 500  # pre-market shares only
    assert m.rvol is None  # no profile given
