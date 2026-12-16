from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.alerts.center import AlertCenter
from app.api.alerts import router
from app.news.models import NewsItem
from app.scanner.engine import ScanRow

NOW = datetime(2026, 12, 16, 15, 0, tzinfo=UTC)  # 10:00 AM ET


def _row(symbol: str, fresh: bool = True) -> ScanRow:
    return ScanRow(
        symbol=symbol,
        last=Decimal("5.65"),
        change_pct=Decimal("13.00"),
        volume=7_000_000,
        rvol=Decimal("7.00"),
        change_5m_pct=Decimal("2.73"),
        news_at=NOW - timedelta(minutes=8),
        fresh_news=fresh,
    )


def _article(symbol: str) -> NewsItem:
    return NewsItem(1, f"{symbol} Announces Deal", "benzinga", None, NOW, (symbol,))


def test_the_first_sweep_only_remembers_what_is_there() -> None:
    center = AlertCenter()

    assert center.update(NOW, [_row("OLD")], [], {}) == []
    assert center.latest_id == 0


def test_a_new_early_mover_alerts_once() -> None:
    center = AlertCenter()
    center.update(NOW, [_row("OLD")], [], {})

    [alert] = center.update(
        NOW + timedelta(seconds=30), [_row("OLD"),
                                      _row("NEW")], [], {"NEW": _article("NEW")}
    )
    again = center.update(NOW + timedelta(seconds=60), [_row("NEW")], [], {})

    assert (alert.id, alert.kind, alert.symbol) == (1, "early_mover", "NEW")
    assert alert.title == "NEW early mover +13.00%"
    assert alert.body == "Up 2.73% in 5 min · RVol 7.00x · NEW Announces Deal"
    assert again == []  # once per stock per day


def test_older_news_early_movers_do_not_alert() -> None:
    center = AlertCenter()
    center.update(NOW, [], [], {})

    assert center.update(NOW, [_row("OLDNEWS", fresh=False)], [], {}) == []


def test_the_same_stock_can_alert_again_the_next_day() -> None:
    center = AlertCenter()
    center.update(NOW, [], [], {})
    center.update(NOW, [_row("NEW")], [], {})

    tomorrow = center.update(NOW + timedelta(days=1), [_row("NEW")], [], {})

    assert [alert.symbol for alert in tomorrow] == ["NEW"]


def test_news_alerts_are_separate_from_early_mover_alerts() -> None:
    center = AlertCenter()
    center.update(NOW, [], [], {})

    created = center.update(NOW, [_row("PPCB")], [
                            (_row("PPCB"), _article("PPCB"))], {})

    assert [(a.kind, a.symbol) for a in created] == [
        ("early_mover", "PPCB"), ("news", "PPCB")]
    assert created[1].body == "PPCB Announces Deal"


def test_api_returns_alerts_after_an_id() -> None:
    center = AlertCenter()
    center.update(NOW, [], [], {})
    center.update(NOW, [_row("AAA"), _row("BBB")], [], {})

    class Scanner:
        alerts = center

    app = FastAPI()
    app.state.scanner = Scanner()
    app.include_router(router)
    body = TestClient(app).get("/api/alerts", params={"after": 1}).json()

    assert body["latest_id"] == 2
    assert [alert["symbol"] for alert in body["alerts"]] == ["BBB"]
