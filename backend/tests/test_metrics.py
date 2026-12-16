from datetime import date, datetime
from decimal import Decimal

from app.brokers.models import Bar, Quote, Timeframe
from app.market.metrics import MetricsEngine, MetricsTracker
from app.market.sessions import MARKET_TZ, Session


def et(day, hour, minute=0):
    """A moment in New York time in December 2026 (Mon 7, Tue 8)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=MARKET_TZ)


def quote(last, volume, at, bid=None, ask=None, previous_close=None, symbol="AAPL"):
    return Quote(
        symbol=symbol,
        last=last,
        volume=volume,
        timestamp=at,
        bid=bid,
        ask=ask,
        previous_close=previous_close,
    )


def test_change_and_percent_change_from_previous_close():
    m = MetricsTracker("AAPL").update(
        quote("105", 1000, et(8, 10), previous_close="100"))
    assert m.change == Decimal(5)
    assert m.change_pct == Decimal("5.00")


def test_percent_change_is_none_without_previous_close():
    assert MetricsTracker("AAPL").update(
        quote("105", 1000, et(8, 10))).change_pct is None


def test_vwap_weights_price_by_new_volume():
    tracker = MetricsTracker("AAPL")
    # starting point, no prior volume
    tracker.update(quote("10", 1000, et(8, 10, 0)))
    tracker.update(quote("11", 1100, et(8, 10, 1)))  # 100 shares at 11
    m = tracker.update(quote("12", 1400, et(8, 10, 2)))  # 300 shares at 12
    # (100 * 11 + 300 * 12) / 400 = 11.75
    assert m.vwap == Decimal("11.7500")


def test_vwap_distance_percent():
    tracker = MetricsTracker("AAPL")
    tracker.update(quote("10", 1000, et(8, 10, 0)))
    tracker.update(quote("10", 2000, et(8, 10, 1)))  # VWAP = 10
    m = tracker.update(quote("10.5", 2000, et(8, 10, 2)))
    assert m.vwap_distance_pct == Decimal("5.00")


def test_extended_hours_volume_is_not_in_vwap():
    tracker = MetricsTracker("AAPL")
    tracker.update(quote("10", 1000, et(8, 8, 0)))  # pre-market
    m = tracker.update(quote("11", 2000, et(8, 8, 1)))
    assert m.vwap is None
    assert m.session is Session.PRE_MARKET


def test_high_low_of_day_use_regular_session_only():
    tracker = MetricsTracker("AAPL")
    tracker.update(quote("15", 100, et(8, 7)))  # pre-market spike
    tracker.update(quote("9", 200, et(8, 8)))  # pre-market dip
    tracker.update(quote("11", 300, et(8, 10)))
    m = tracker.update(quote("12", 400, et(8, 11)))
    assert (m.high, m.low) == (Decimal(12), Decimal(11))
    assert (m.pre_market_high, m.pre_market_low) == (
        Decimal(15), Decimal(9))


def test_spread_percent_of_mid_price():
    m = MetricsTracker("AAPL").update(
        quote("10", 100, et(8, 10), bid="9.99", ask="10.01"))
    assert m.spread == Decimal("0.02")
    assert m.spread_pct == Decimal("0.20")


def test_new_trading_day_starts_fresh():
    tracker = MetricsTracker("AAPL")
    tracker.update(quote("50", 100, et(7, 10)))  # Monday
    tracker.update(quote("50", 200, et(7, 11)))
    m = tracker.update(quote("40", 300, et(8, 10)))  # Tuesday
    assert m.trade_date == date(2026, 12, 8)
    assert m.high == Decimal(40)
    assert m.vwap is None  # no new volume yet today


def test_seed_from_bars_rebuilds_vwap_and_highs():
    tracker = MetricsTracker("AAPL")
    bars = [
        Bar(symbol="AAPL", timeframe=Timeframe.MINUTE_1, start=et(8, 9, 31),
            open="10.0", high="10.6", low="10.0", close="10.5", volume=1000),
        Bar(symbol="AAPL", timeframe=Timeframe.MINUTE_1, start=et(8, 9, 30),
            open="10.0", high="10.2", low="9.8", close="10.0", volume=1000),
    ]
    tracker.seed_from_bars(bars)
    m = tracker.update(quote("10.4", 5000, et(8, 9, 32)))
    # typical prices: 10.0 and 10.3667, equal volume -> 10.1833
    assert m.vwap == Decimal("10.1833")
    assert (m.high, m.low) == (Decimal("10.6"), Decimal("9.8"))


def test_engine_keeps_symbols_separate():
    engine = MetricsEngine()
    engine.update(quote("100", 100, et(8, 10), symbol="AAPL"))
    m = engine.update(quote("5", 100, et(8, 10), symbol="TSLA"))
    assert m.symbol == "TSLA"
    assert m.high == Decimal(5)


def _q(at: str, last: str, volume: int) -> Quote:
    return Quote(
        symbol="ABCD",
        last=Decimal(last),
        previous_close=Decimal("10.00"),
        volume=volume,
        timestamp=datetime.fromisoformat(at),
    )


def test_yesterdays_levels_carry_over_until_the_regular_session_trades() -> None:
    tracker = MetricsTracker("ABCD")
    tracker.update(_q("2026-12-15T15:00:00+00:00",
                   "10.00", 1000))  # 10:00 AM ET
    tracker.update(_q("2026-12-15T15:01:00+00:00",
                   "11.00", 2000))  # +1,000 at 11.00

    night = tracker.update(
        _q("2026-12-16T02:00:00+00:00", "11.50", 0))  # 9:00 PM ET

    assert night.trade_date == date(2026, 12, 16)
    assert (night.vwap, night.high, night.low) == (
        Decimal("11.00"), Decimal("11.00"), Decimal("10.00"))
    assert night.levels_from == date(2026, 12, 15)
    assert night.rvol is None  # no volume yet this session: "–", not "0.00x"


def test_todays_levels_replace_yesterdays_once_the_regular_session_trades() -> None:
    tracker = MetricsTracker("ABCD")
    tracker.update(_q("2026-12-15T15:00:00+00:00", "10.00", 1000))
    tracker.update(_q("2026-12-15T15:01:00+00:00", "11.00", 2000))
    tracker.update(_q("2026-12-16T02:00:00+00:00", "11.50", 0))
    # next day, 10:00 AM ET
    tracker.update(_q("2026-12-16T15:00:00+00:00", "12.00", 100))

    today = tracker.update(_q("2026-12-16T15:01:00+00:00", "13.00", 200))

    assert (today.vwap, today.high, today.low) == (
        Decimal("13.00"), Decimal("13.00"), Decimal("12.00"))
    assert today.levels_from is None
