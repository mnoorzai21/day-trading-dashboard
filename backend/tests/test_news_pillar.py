from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.brokers.models import Quote
from app.news.freshness import news_day_start
from app.news.models import NewsItem
from app.scanner.engine import DEFAULT_CRITERIA, scan
from app.scanner.presets import EARLY_MOVERS, FIVE_PILLARS
from app.storage.migrate import migrate
from app.storage.news import NewsStore

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)  # 10:00 AM in New York
TODAY_4AM = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)  # 4:00 AM in New York


def test_news_day_starts_at_4am_new_york_time() -> None:
    assert news_day_start(NOW) == TODAY_4AM


def test_before_4am_it_is_still_the_previous_news_day() -> None:
    three_am = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)  # 3:00 AM in New York
    assert news_day_start(three_am) == TODAY_4AM - timedelta(days=1)


def test_latest_times_gives_each_symbols_newest_article(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    store = NewsStore(db_file)
    store.save([
        NewsItem(1, "Older", "benzinga", None, NOW -
                 timedelta(hours=5), ("PPCB",)),
        NewsItem(2, "Newer", "benzinga", None, NOW -
                 timedelta(hours=1), ("PPCB", "XYZ")),
        NewsItem(3, "Too old", "benzinga", None,
                 NOW - timedelta(days=4), ("OLD",)),
    ])

    times = store.latest_times(NOW - timedelta(days=3))

    assert times == {"PPCB": NOW -
                     timedelta(hours=1), "XYZ": NOW - timedelta(hours=1)}


def _quote(symbol: str) -> Quote:
    return Quote(
        symbol=symbol,
        bid=Decimal("6.49"),
        ask=Decimal("6.51"),
        last=Decimal("6.50"),
        previous_close=Decimal("5.00"),  # +30%
        volume=6_000_000,
        average_volume=1_000_000,
        timestamp=NOW,
    )


def test_five_pillars_needs_news_from_today() -> None:
    quotes = [_quote("TODAY"), _quote("YDAY"), _quote("NONE")]
    news = {"TODAY": NOW - timedelta(hours=2), "YDAY": NOW - timedelta(days=1)}

    rows = scan(quotes, FIVE_PILLARS.criteria,
                news_times=news, today_start=TODAY_4AM)

    assert [(row.symbol, row.fresh_news) for row in rows] == [("TODAY", True)]


def test_early_movers_takes_news_up_to_three_days_old() -> None:
    quotes = [_quote("TODAY"), _quote("YDAY"), _quote("NONE")]
    news = {"TODAY": NOW - timedelta(hours=2), "YDAY": NOW - timedelta(days=1)}
    past = {"TODAY": Decimal("6.30"), "YDAY": Decimal(
        "6.30"), "NONE": Decimal("6.30")}

    rows = scan(quotes, EARLY_MOVERS.criteria, past,
                news_times=news, today_start=TODAY_4AM)

    assert {row.symbol: row.fresh_news for row in rows} == {
        "TODAY": True, "YDAY": False}


def test_the_price_pillars_alone_ignore_news() -> None:
    assert [row.symbol for row in scan([_quote("NONE")], DEFAULT_CRITERIA)] == [
        "NONE"]
