from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.news.models import NewsItem, parse_news
from app.storage.migrate import migrate
from app.storage.news import NewsStore

NOW = datetime(2026, 12, 15, 22, 0, tzinfo=UTC)


def _item(news_id: int, minutes_ago: int, *symbols: str) -> NewsItem:
    return NewsItem(
        id=news_id,
        headline=f"Headline {news_id}",
        source="benzinga",
        url=f"https://example.com/{news_id}",
        created_at=NOW - timedelta(minutes=minutes_ago),
        symbols=symbols,
    )


def test_parse_news_reads_an_alpaca_message() -> None:
    message = {
        "T": "n",
        "id": 24918784,
        "headline": " PPCB Announces FDA Clearance ",
        "created_at": "2026-12-15T22:33:45Z",
        "symbols": ["ppcb", "PPCB", "XYZ"],
        "source": "benzinga",
        "url": "https://www.benzinga.com/news/24918784",
    }

    item = parse_news(message)

    assert item == NewsItem(
        id=24918784,
        headline="PPCB Announces FDA Clearance",
        source="benzinga",
        url="https://www.benzinga.com/news/24918784",
        created_at=datetime(2026, 12, 15, 22, 33, 45, tzinfo=UTC),
        symbols=("PPCB", "XYZ"),  # upper case, duplicates removed, order kept
    )


@pytest.mark.parametrize(
    "message",
    [
        {"headline": "No id", "created_at": "2026-12-15T22:33:45Z"},
        {"id": 1, "headline": "  ", "created_at": "2026-12-15T22:33:45Z"},
        {"id": 2, "headline": "Bad time", "created_at": "yesterday"},
    ],
)
def test_parse_news_skips_incomplete_messages(message: dict[str, object]) -> None:
    assert parse_news(message) is None


@pytest.fixture
def store(tmp_path: Path) -> NewsStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return NewsStore(db_file)


def test_for_symbol_returns_recent_news_newest_first(store: NewsStore) -> None:
    store.save([
        _item(1, 120, "PPCB"),
        _item(2, 10, "PPCB", "XYZ"),
        _item(3, 5, "XYZ"),
        _item(4, 60 * 24 * 5, "PPCB"),  # 5 days old
    ])

    since = NOW - timedelta(hours=72)
    assert [item.id for item in store.for_symbol("ppcb", since)] == [2, 1]
    assert store.for_symbol("PPCB", since)[0].symbols == ("PPCB", "XYZ")


def test_saving_the_same_article_twice_keeps_one(store: NewsStore) -> None:
    store.save([_item(1, 10, "PPCB")])
    # e.g. the catch-up fetch after a restart
    store.save([_item(1, 10, "PPCB", "XYZ")])

    assert [item.id for item in store.recent()] == [1]
    assert store.recent()[0].symbols == ("PPCB", "XYZ")


def test_latest_time(store: NewsStore) -> None:
    assert store.latest_time() is None
    store.save([_item(1, 30, "PPCB"), _item(2, 5, "XYZ")])
    assert store.latest_time() == NOW - timedelta(minutes=5)
