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
        change_pct=Decimal("30.00"),
        volume=7_000_000,
        rvol=Decimal("7.00"),
        change_5m_pct=Decimal("2.73"),
        float_shares=4_800_000,
        news_at=NOW - timedelta(minutes=6),
        fresh_news=fresh,
    )


def _article(symbol: str, headline: str = "Receives FDA Clearance", minutes_ago: int = 6) -> NewsItem:
    return NewsItem(
        1, f"{symbol} {headline}", "benzinga", None, NOW -
        timedelta(minutes=minutes_ago), (symbol,)
    )


def _primed() -> AlertCenter:
    center = AlertCenter()
    center.update(NOW, [], [], {})
    return center


def test_the_first_sweep_lists_what_is_already_there_quietly() -> None:
    center = AlertCenter()

    created = center.update(NOW, [_row("OLD")], [_row("OLD")], {
                            "OLD": _article("OLD")})

    assert [(alert.kind, alert.quiet) for alert in created] == [
        ("early_mover", True),
        ("five_pillars", True),
    ]
    assert created[1].body.startswith(
        "Already passing when the app started · Float 4.8M")
    assert center.latest_id == 2


def test_a_quiet_alert_still_counts_as_sent_today() -> None:
    center = AlertCenter()
    news = {"OLD": _article("OLD")}
    center.update(NOW, [_row("OLD")], [], news)

    assert center.update(NOW + timedelta(minutes=1),
                         [_row("OLD")], [], news) == []


def test_alerts_after_the_first_sweep_are_not_quiet() -> None:
    center = _primed()

    [alert] = center.update(NOW, [_row("NEW")], [], {"NEW": _article("NEW")})

    assert alert.quiet is False
    assert not alert.body.startswith("Already passing")


def test_an_early_mover_alerts_once_with_its_catalyst() -> None:
    center = _primed()

    [alert] = center.update(NOW, [_row("NEW")], [], {"NEW": _article("NEW")})
    again = center.update(NOW + timedelta(minutes=1),
                          [_row("NEW")], [], {"NEW": _article("NEW")})

    assert (alert.kind, alert.title) == (
        "early_mover", "🟢 NEW early mover +30.00%")
    assert alert.body == "Up 2.73% in 5 min · RVol 7.0x · news 6m ago · [FDA] NEW Receives FDA Clearance"
    assert again == []  # the same move: no second alert


def test_five_pillars_alerts_with_fresh_news() -> None:
    center = _primed()

    [alert] = center.update(NOW, [], [_row("SKIL")], {
                            "SKIL": _article("SKIL")})

    assert (alert.kind, alert.title) == (
        "five_pillars", "⭐ SKIL 5 Pillars +30.00%")
    assert alert.body.startswith(
        "Float 4.8M · RVol 7.0x · news 6m ago · [FDA]")


def test_five_pillars_waits_for_news_under_an_hour_old() -> None:
    center = _primed()
    old = {"SKIL": _article("SKIL", minutes_ago=120)}

    assert center.update(NOW, [], [_row("SKIL")], old) == []
    fresh = center.update(NOW, [], [_row("SKIL")], {
                          "SKIL": _article("SKIL", minutes_ago=2)})

    assert [alert.symbol for alert in fresh] == [
        "SKIL"]  # new news later still alerts


def test_negative_news_never_alerts() -> None:
    center = _primed()
    offering = {"ABCD": _article(
        "ABCD", "Announces Pricing of $5 Million Public Offering")}

    assert center.update(NOW, [_row("ABCD")], [_row("ABCD")], offering) == []


def test_both_alerts_can_fire_for_the_same_stock() -> None:
    center = _primed()

    created = center.update(NOW, [_row("PPCB")], [_row("PPCB")], {
                            "PPCB": _article("PPCB")})

    assert [alert.kind for alert in created] == ["early_mover", "five_pillars"]


def test_the_same_stock_can_alert_again_the_next_day() -> None:
    center = _primed()
    news = {"NEW": _article("NEW")}
    center.update(NOW, [_row("NEW")], [], news)

    # 6 min before tomorrow
    tomorrow_news = {"NEW": _article("NEW", minutes_ago=6 - 24 * 60)}
    tomorrow = center.update(NOW + timedelta(days=1),
                             [_row("NEW")], [], tomorrow_news)

    assert [alert.symbol for alert in tomorrow] == ["NEW"]


def test_api_returns_alerts_after_an_id() -> None:
    center = _primed()
    news = {"AAA": _article("AAA"), "BBB": _article("BBB")}
    center.update(NOW, [_row("AAA"), _row("BBB")], [], news)

    class Scanner:
        alerts = center

    app = FastAPI()
    app.state.scanner = Scanner()
    app.include_router(router)
    body = TestClient(app).get("/api/alerts", params={"after": 1}).json()

    assert body["latest_id"] == 2
    assert [alert["symbol"] for alert in body["alerts"]] == ["BBB"]
    assert body["alerts"][0]["quiet"] is False
