from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.alerts.center import AlertCenter, ordinal
from app.news.models import NewsItem
from app.scanner.engine import ScanRow

MORNING = datetime(2026, 12, 18, 14, 58, tzinfo=UTC)  # 9:58 AM ET
MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)


def _row(symbol: str = "SER") -> ScanRow:
    return ScanRow(
        symbol=symbol,
        last=Decimal("1.91"),
        change_pct=Decimal("21.02"),
        volume=11_300_000,
        rvol=Decimal("214.07"),
        change_5m_pct=Decimal("2.18"),
        float_shares=12_200_000,
        news_at=MORNING - timedelta(minutes=55),
        fresh_news=True,
    )


NEWS = {
    "SER": NewsItem(
        1, "Serina Therapeutics Reports Positive Unblinded Results", "benzinga", None,
        MORNING - timedelta(minutes=55), ("SER",),
    )
}


def _primed() -> AlertCenter:
    center = AlertCenter()
    center.update(MORNING - HOUR, [], [], {})
    return center


def _sweep(center: AlertCenter, when: datetime, *, in_list: bool) -> list[str]:
    """One sweep with SER in Early movers (or not); returns the titles it alerted."""
    alerts = center.update(when, [_row()] if in_list else [], [], NEWS)
    return [alert.title for alert in alerts]


def test_a_stock_that_comes_back_hours_later_alerts_its_second_move() -> None:
    center = _primed()

    first = _sweep(center, MORNING, in_list=True)
    # it fades out of the list
    _sweep(center, MORNING + 10 * MINUTE, in_list=False)
    second = _sweep(center, MORNING + 6 * HOUR,
                    in_list=True)  # the afternoon move

    assert first == ["🟢 SER early mover +21.02%"]
    assert second == ["🟢 SER early mover +21.02% · 2nd move"]


def test_staying_in_the_list_is_the_same_move() -> None:
    center = _primed()
    _sweep(center, MORNING, in_list=True)

    assert _sweep(center, MORNING + 3 * HOUR, in_list=True) == []  # never left


def test_a_quick_return_is_not_a_new_move() -> None:
    center = _primed()
    _sweep(center, MORNING, in_list=True)
    _sweep(center, MORNING + 10 * MINUTE, in_list=False)

    # back within 2 hours
    assert _sweep(center, MORNING + HOUR, in_list=True) == []


def test_counts_each_new_move() -> None:
    center = _primed()
    _sweep(center, MORNING, in_list=True)
    _sweep(center, MORNING + 10 * MINUTE, in_list=False)
    _sweep(center, MORNING + 3 * HOUR, in_list=True)
    _sweep(center, MORNING + 3 * HOUR + 10 * MINUTE, in_list=False)

    third = _sweep(center, MORNING + 6 * HOUR, in_list=True)

    assert third == ["🟢 SER early mover +21.02% · 3rd move"]


def test_writes_ordinals() -> None:
    assert [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23)] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "23rd",
    ]
