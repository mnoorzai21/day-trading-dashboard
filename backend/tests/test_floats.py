import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.storage.floats import FloatRecord, FloatStore
from app.storage.migrate import migrate
from app.universe.floats import (
    MIN_FLOATS,
    download_floats,
    fetch_json,
    parse_page,
    refresh_floats,
    with_key,
)


@pytest.fixture
def store(tmp_path: Path) -> FloatStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return FloatStore(db_file)


def _page(tickers: list[str], next_url: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "results": [
            {"ticker": t, "free_float": 10_000_000, "effective_date": "2026-10-17"} for t in tickers
        ]
    }
    if next_url:
        body["next_url"] = next_url
    return body


def test_parse_page_skips_entries_without_a_ticker_or_share_count() -> None:
    body = {
        "results": [
            {"ticker": "abcd", "free_float": 12_500_000,
                "effective_date": "2026-10-17"},
            {"ticker": "NOFL", "free_float": None},
            {"free_float": 5_000_000},
        ]
    }
    assert parse_page(body) == [FloatRecord("ABCD", 12_500_000, "2026-10-17")]


def test_with_key_keeps_the_existing_query() -> None:
    url = with_key(
        "https://api.massive.com/stocks/vX/float?cursor=abc&limit=5000", "KEY")
    assert url == "https://api.massive.com/stocks/vX/float?cursor=abc&limit=5000&apiKey=KEY"


def test_download_follows_every_page_and_pauses_between_them() -> None:
    pages = {
        "first": _page(["AAA", "BBB"], next_url="https://api.massive.com/stocks/vX/float?cursor=2"),
        "second": _page(["CCC"]),
    }
    requested: list[str] = []
    pauses: list[float] = []

    def fetch(url: str) -> dict[str, Any]:
        requested.append(url)
        return pages["second"] if "cursor=2" in url else pages["first"]

    records = download_floats("KEY", fetch=fetch, pause=pauses.append)

    assert [r.symbol for r in records] == ["AAA", "BBB", "CCC"]
    assert all("apiKey=KEY" in url for url in requested)
    assert len(pauses) == 1  # one pause between two pages, none after the last


def test_errors_never_show_the_url_with_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(url: str, timeout: float) -> None:
        raise urllib.error.HTTPError(
            url, 401, "Unauthorized", hdrs=None, fp=None)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", fail)

    with pytest.raises(RuntimeError) as info:
        fetch_json("https://api.massive.com/stocks/vX/float?apiKey=SECRET123")

    assert str(info.value) == "Massive request failed: HTTP 401"
    assert "SECRET123" not in str(info.value)
    # the original error, with the URL, is dropped
    assert info.value.__suppress_context__


def test_refresh_saves_a_full_download(store: FloatStore) -> None:
    tickers = [f"T{i:04d}" for i in range(MIN_FLOATS)]
    when = datetime(2026, 12, 15, 22, 0, tzinfo=UTC)

    count = refresh_floats(store, api_key="KEY",
                           fetch=lambda url: _page(tickers), pause=print)
    store.replace_all([FloatRecord("ABCD", 12_500_000)], now=when)

    assert count == MIN_FLOATS
    assert store.shares() == {"ABCD": 12_500_000}
    assert store.updated_at() == when


def test_refresh_keeps_the_old_floats_when_the_download_looks_broken(store: FloatStore) -> None:
    store.replace_all([FloatRecord("ABCD", 12_500_000)])

    with pytest.raises(RuntimeError, match="kept the old floats"):
        refresh_floats(store, api_key="KEY",
                       fetch=lambda url: _page(["AAA"]), pause=print)

    assert store.shares() == {"ABCD": 12_500_000}


def test_refresh_needs_an_api_key(store: FloatStore) -> None:
    with pytest.raises(RuntimeError, match="MASSIVE_API_KEY"):
        refresh_floats(store, api_key="",
                       fetch=lambda url: _page([]), pause=print)
