from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.alerts.center import AlertCenter
from app.api.scanner import ScannerRowOut
from app.brokers.models import Quote
from app.news.models import NewsItem
from app.scanner.engine import ScanRow, matches, to_row
from app.scanner.presets import MOMENTUM_SPIKES, PRESETS

# 4:10 PM ET, just after the close
NOW = datetime(2026, 12, 17, 21, 10, tzinfo=UTC)


def _quote(volume: int, last: str = "4.20", average: int = 7_800_000) -> Quote:
    return Quote(
        symbol="CNEY",
        bid=Decimal("4.18"),
        ask=Decimal("4.22"),
        last=Decimal(last),
        previous_close=Decimal("2.80"),
        volume=volume,
        average_volume=average,
        timestamp=NOW,
    )


def _spike_row(**changes: object) -> ScanRow:
    row = to_row(_quote(1_500_000), price_5m_ago=Decimal(
        "3.80"), volume_5m_ago=1_000_000)
    assert row is not None
    return ScanRow(**{**row.__dict__, **changes})


def test_measures_the_last_five_minutes_volume_and_rvol() -> None:
    row = to_row(_quote(1_500_000), volume_5m_ago=1_000_000)

    assert row is not None
    assert row.volume_5m == 500_000
    # a normal 5 minutes = 7.8M / 78 = 100K, so 500K is 5x
    assert row.rvol_5m == Decimal("5.00")


def test_no_five_minute_volume_without_history_or_after_a_reset() -> None:
    no_history = to_row(_quote(1_500_000))
    # a new day's total started over
    reset = to_row(_quote(20_000), volume_5m_ago=1_000_000)

    assert no_history is not None and no_history.volume_5m is None
    assert reset is not None and (
        reset.volume_5m, reset.rvol_5m) == (None, None)


def test_a_fast_move_matches_without_any_news() -> None:
    row = _spike_row()

    assert row.change_5m_pct == Decimal("10.53")
    assert row.news_at is None
    assert matches(row, MOMENTUM_SPIKES.criteria)


def test_a_slow_or_thin_move_does_not_match() -> None:
    assert not matches(_spike_row(rvol_5m=Decimal("4.99")),
                       MOMENTUM_SPIKES.criteria)
    assert not matches(_spike_row(volume_5m=99_999), MOMENTUM_SPIKES.criteria)
    assert not matches(_spike_row(
        change_5m_pct=Decimal("4.99")), MOMENTUM_SPIKES.criteria)
    assert not matches(_spike_row(spread_pct=Decimal("2.01")),
                       MOMENTUM_SPIKES.criteria)


def test_momentum_spikes_is_a_preset() -> None:
    assert "momentum-spikes" in [preset.id for preset in PRESETS]


def _primed() -> AlertCenter:
    center = AlertCenter()
    center.update(NOW, [], [], {})
    return center


def test_a_spike_alerts_once_and_says_when_there_is_no_news() -> None:
    center = _primed()

    [alert] = center.update(NOW, [], [], {}, momentum=[_spike_row()])
    again = center.update(NOW + timedelta(minutes=1), [],
                          [], {}, momentum=[_spike_row()])

    assert alert.kind == "momentum"
    assert alert.title == "🚀 CNEY momentum +10.53% in 5 min"
    assert alert.body == (
        "5-min RVol 5.00x · 500K shares in 5 min · up 50.00% today · no news in 3 days"
    )
    assert again == []


def test_a_spike_shows_the_age_of_older_news() -> None:
    center = _primed()
    old = NewsItem(
        1, "CNEY Announces Strategic Update", "benzinga", None,
        NOW - timedelta(days=2, hours=1), ("CNEY",),
    )

    [alert] = center.update(
        NOW, [], [], {"CNEY": old}, momentum=[_spike_row()])

    assert "news 2d ago" in alert.body


def test_the_scanner_api_sends_the_five_minute_numbers() -> None:
    out = ScannerRowOut(**asdict(_spike_row()))

    assert (out.volume_5m, out.rvol_5m) == (500_000, Decimal("5.00"))
