import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Self

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.news import router
from app.news.models import NewsItem
from app.news.service import CATCH_UP_WINDOW, ConnectionLimitError, NewsError, NewsService
from app.storage.migrate import migrate
from app.storage.news import NewsStore

NOW = datetime(2026, 12, 15, 22, 0, tzinfo=UTC)


def _article(news_id: int, *symbols: str) -> dict[str, Any]:
    return {
        "T": "n",
        "id": news_id,
        "headline": f"Headline {news_id}",
        "created_at": "2026-12-15T21:55:00Z",
        "symbols": list(symbols),
        "source": "benzinga",
        "url": f"https://example.com/{news_id}",
    }


class FakeWebSocket:
    """Plays a script of server messages and records what the client sends."""

    def __init__(self, *messages: list[dict[str, Any]]) -> None:
        self.incoming = [json.dumps(message) for message in messages]
        self.sent: list[dict[str, Any]] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def send(self, raw: str) -> None:
        self.sent.append(json.loads(raw))

    async def recv(self) -> str:
        return self.incoming.pop(0)

    async def __aiter__(self) -> AsyncIterator[str]:
        while self.incoming:
            yield self.incoming.pop(0)


@pytest.fixture
def store(tmp_path: Path) -> NewsStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return NewsStore(db_file)


def _service(store: NewsStore, **options: Any) -> NewsService:
    return NewsService(store, key="KEY", secret="SECRET", clock=lambda: NOW, **options)


@pytest.mark.asyncio
async def test_stream_logs_in_subscribes_to_all_and_saves_articles(store: NewsStore) -> None:
    ws = FakeWebSocket(
        [{"T": "success", "msg": "connected"}],
        [{"T": "success", "msg": "authenticated"}],
        [{"T": "subscription", "news": ["*"]}],
        [_article(1, "PPCB"), _article(2, "NWGL", "XYZ")],
    )
    service = _service(store, connect=lambda url: ws)

    await service.stream()

    assert ws.sent == [
        {"action": "auth", "key": "KEY", "secret": "SECRET"},
        {"action": "subscribe", "news": ["*"]},
    ]
    assert [item.id for item in store.recent()] == [2, 1]
    assert service.received == 2
    assert service.status == "streaming"


@pytest.mark.asyncio
async def test_a_refused_login_raises_with_alpacas_message(store: NewsStore) -> None:
    ws = FakeWebSocket(
        [{"T": "success", "msg": "connected"}],
        [{"T": "error", "code": 402, "msg": "auth failed"}],
    )

    with pytest.raises(NewsError, match="auth failed"):
        await _service(store, connect=lambda url: ws).stream()

    assert ws.sent == [{"action": "auth", "key": "KEY",
                        "secret": "SECRET"}]  # never subscribed


@pytest.mark.asyncio
async def test_catch_up_follows_pages_from_the_newest_stored_article(store: NewsStore) -> None:
    newest = NOW - timedelta(hours=1)
    store.save([NewsItem(1, "Old", "benzinga", None, newest, ("PPCB",))])
    pages = [
        {"news": [_article(2, "PPCB")], "next_page_token": "abc"},
        {"news": [_article(3, "XYZ")], "next_page_token": None},
    ]
    requests: list[tuple[str, dict[str, str]]] = []

    def fetch(url: str, headers: dict[str, str]) -> dict[str, Any]:
        requests.append((url, headers))
        return pages.pop(0)

    saved = await _service(store, fetch=fetch).catch_up()

    assert saved == 2
    # from the newest stored article
    assert "start=2026-12-15T21%3A00%3A00Z" in requests[0][0]
    assert "page_token=abc" in requests[1][0]
    # keys in headers, never in the URL
    assert requests[0][1]["APCA-API-KEY-ID"] == "KEY"
    assert all("KEY" not in url and "SECRET" not in url for url, _ in requests)


@pytest.mark.asyncio
async def test_first_catch_up_goes_back_three_days(store: NewsStore) -> None:
    urls: list[str] = []

    def fetch(url: str, headers: dict[str, str]) -> dict[str, Any]:
        urls.append(url)
        return {"news": []}

    await _service(store, fetch=fetch).catch_up()

    start = (NOW - CATCH_UP_WINDOW).strftime("%Y-%m-%dT%H:%M:%SZ").replace(":", "%3A")
    assert f"start={start}" in urls[0]


def test_api_filters_by_symbol(store: NewsStore) -> None:
    now = datetime.now(UTC)
    store.save([
        NewsItem(1, "PPCB news", "benzinga", None,
                 now - timedelta(hours=1), ("PPCB",)),
        NewsItem(2, "Other news", "benzinga", None,
                 now - timedelta(minutes=5), ("XYZ",)),
    ])
    app = FastAPI()
    app.state.news = _service(store)
    app.include_router(router)
    client = TestClient(app)

    by_symbol = client.get("/api/news", params={"symbol": "ppcb"}).json()
    latest = client.get("/api/news").json()

    assert [item["headline"] for item in by_symbol["items"]] == ["PPCB news"]
    assert [item["id"] for item in latest["items"]] == [2, 1]
    assert by_symbol["status"] == "idle"


@pytest.mark.asyncio
async def test_a_taken_stream_is_reported_as_a_connection_limit(store: NewsStore) -> None:
    ws = FakeWebSocket(
        [{"T": "success", "msg": "connected"}],
        [{"T": "error", "code": 406, "msg": "connection limit exceeded"}],
    )

    with pytest.raises(ConnectionLimitError):
        await _service(store, connect=lambda url: ws).stream()


@pytest.mark.asyncio
async def test_poll_keeps_catching_up_over_rest(store: NewsStore) -> None:
    pages = [{"news": [_article(1, "PPCB")]}, {"news": []}, {
        "news": [_article(2, "XYZ")]}]
    pauses: list[float] = []

    async def sleep(seconds: float) -> None:
        pauses.append(seconds)

    service = _service(store, fetch=lambda url,
                       headers: pages.pop(0), sleep=sleep)

    await service.poll(rounds=3)

    assert service.status == "polling"
    assert [item.id for item in store.recent()] == [2, 1]
    assert pauses == [30, 30, 30]
