from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.alerts.center import AlertCenter, _rvol
from app.news.models import NewsItem
from app.scanner.engine import ScanRow

NOW = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)


def test_rvol_reads_like_the_scanner() -> None:
    assert _rvol(Decimal("5.98")) == "6.0x"
    assert _rvol(Decimal("32.84")) == "32.8x"
    assert _rvol(Decimal("314.00")) == "314x"
    assert _rvol(Decimal("6027.57")) == "6,028x"


def test_alerts_use_the_short_rvol() -> None:
    center = AlertCenter()
    center.update(NOW - timedelta(minutes=1), [],
                  [], {})  # the quiet first sweep
    row = ScanRow(
        symbol="BDRX",
        last=Decimal("2.39"),
        change_pct=Decimal("143.46"),
        volume=16_100_000,
        rvol=Decimal("6027.57"),
        change_5m_pct=Decimal("6.11"),
        news_at=NOW - timedelta(minutes=20),
        fresh_news=True,
    )
    news = {"BDRX": NewsItem(1, "Biodexa Provides Update", "benzinga", None,
                             NOW - timedelta(minutes=20), ("BDRX",))}

    [alert] = center.update(NOW, [row], [], news)

    assert "RVol 6,028x" in alert.body
