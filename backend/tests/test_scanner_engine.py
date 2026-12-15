from datetime import UTC, datetime
from decimal import Decimal

from app.brokers.models import Quote
from app.scanner.engine import DEFAULT_CRITERIA, Criteria, ScanRow, scan, to_row

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)


def quote(
    symbol: str, last: str, previous_close: str | None, volume: int, average: int | None
) -> Quote:
    return Quote(
        symbol=symbol,
        last=Decimal(last),
        previous_close=Decimal(previous_close) if previous_close else None,
        volume=volume,
        average_volume=average,
        timestamp=NOW,
    )


def test_row_has_change_and_rvol() -> None:
    row = to_row(quote("ABCD", "6.50", "5.00", 6_000_000, 1_000_000))
    assert row == ScanRow("ABCD", Decimal("6.50"), Decimal(
        "30.00"), 6_000_000, Decimal("6.00"))


def test_row_without_previous_close_is_skipped() -> None:
    assert to_row(quote("NEW", "4.00", None, 100, 100)) is None


def test_rvol_is_none_without_an_average() -> None:
    row = to_row(quote("ABCD", "6.50", "5.00", 6_000_000, None))
    assert row is not None
    assert row.rvol is None


def test_default_scan_keeps_matches_biggest_gain_first() -> None:
    quotes = [
        quote("HIT1", "6.50", "5.00", 6_000_000, 1_000_000),  # +30%, RVol 6
        quote("HIT2", "3.00", "2.00", 9_000_000, 1_000_000),  # +50%, RVol 9
        quote("PRICY", "40.00", "30.00", 9_000_000, 1_000_000),  # above $20
        quote("SLOW", "5.50", "5.00", 9_000_000, 1_000_000),  # only +10%
        quote("QUIET", "6.50", "5.00", 2_000_000, 1_000_000),  # RVol 2
        quote("NOAVG", "6.50", "5.00", 9_000_000, None),  # RVol unknown
    ]
    assert [row.symbol for row in scan(quotes, DEFAULT_CRITERIA)] == [
        "HIT2", "HIT1"]


def test_unset_criteria_do_not_filter() -> None:
    quotes = [quote("SLOW", "5.50", "5.00", 100, None)]
    assert [row.symbol for row in scan(
        quotes, Criteria(min_change_pct=Decimal(10)))] == ["SLOW"]


def test_spread_is_a_percent_of_the_midpoint() -> None:
    row = to_row(
        Quote(
            symbol="ABCD",
            bid=Decimal("4.95"),
            ask=Decimal("5.05"),
            last=Decimal("5.00"),
            previous_close=Decimal("4.00"),
            volume=1000,
            timestamp=NOW,
        )
    )
    assert row is not None
    assert row.spread_pct == Decimal("2.00")  # 0.10 / 5.00


def test_five_minute_change_uses_the_earlier_price() -> None:
    row = to_row(quote("ABCD", "6.50", "5.00", 6_000_000,
                 1_000_000), price_5m_ago=Decimal("6.25"))
    assert row is not None
    assert row.change_5m_pct == Decimal("4.00")  # 0.25 / 6.25


def test_float_under_the_limit_or_unknown_passes() -> None:
    quotes = [
        quote("SMALL", "6.50", "5.00", 6_000_000, 1_000_000),
        quote("BIG", "6.50", "5.00", 6_000_000, 1_000_000),
        quote("NOFL", "6.50", "5.00", 6_000_000, 1_000_000),
    ]
    floats = {"SMALL": 6_900_000, "BIG": 37_000_000}  # NOFL: no float data

    rows = scan(quotes, DEFAULT_CRITERIA, floats=floats)

    assert {row.symbol: row.float_shares for row in rows} == {
        "SMALL": 6_900_000, "NOFL": None}
