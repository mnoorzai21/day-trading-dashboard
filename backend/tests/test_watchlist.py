import asyncio
from collections.abc import Sequence
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.watchlist import router
from app.config import Settings, get_settings
from app.live.service import LiveService
from app.live.watchlist import (
    MAX_SYMBOLS,
    UnknownSymbolError,
    Watchlist,
    WatchlistError,
)
from app.storage.migrate import migrate
from app.storage.watchlist import WatchlistStore


class FakeLive:
    """Records what the feed was told to stream. `known` = None means the feed isn't running."""

    def __init__(self, known: set[str] | None = None) -> None:
        self.known = known
        self.streamed: list[list[str]] = []

    async def quote_exists(self, symbol: str) -> bool | None:
        return None if self.known is None else symbol in self.known

    async def set_symbols(self, symbols: Sequence[str]) -> None:
        self.streamed.append(list(symbols))


def settings() -> Settings:
    return Settings(_env_file=None, watchlist="SPY,AAPL", market_context="SPY,QQQ")


@pytest.fixture
def store(tmp_path: Path) -> WatchlistStore:
    db_file = tmp_path / "test.sqlite3"
    migrate(db_file)
    return WatchlistStore(db_file)


def test_add_streams_the_symbol_with_the_market_context(store: WatchlistStore):
    live = FakeLive()
    watchlist = Watchlist(store, live)
    assert asyncio.run(watchlist.add("nvql", settings())) == [
        "SPY", "AAPL", "NVQL"]
    assert live.streamed[-1] == ["SPY", "AAPL", "NVQL", "QQQ"]


def test_rejects_a_symbol_the_broker_does_not_know(store: WatchlistStore):
    watchlist = Watchlist(store, FakeLive(known={"SPY"}))
    with pytest.raises(UnknownSymbolError):
        asyncio.run(watchlist.add("ZZZZ", settings()))
    assert watchlist.symbols(settings()) == ["SPY", "AAPL"]


def test_rejects_text_that_is_not_a_symbol(store: WatchlistStore):
    watchlist = Watchlist(store, FakeLive())
    with pytest.raises(WatchlistError):
        asyncio.run(watchlist.add("NV QL", settings()))


def test_adding_twice_changes_nothing(store: WatchlistStore):
    live = FakeLive()
    watchlist = Watchlist(store, live)
    asyncio.run(watchlist.add("NVQL", settings()))
    assert asyncio.run(watchlist.add("NVQL", settings())) == [
        "SPY", "AAPL", "NVQL"]
    assert len(live.streamed) == 1


def test_remove_stops_streaming_except_the_market_context(store: WatchlistStore):
    live = FakeLive()
    watchlist = Watchlist(store, live)
    assert asyncio.run(watchlist.remove("AAPL", settings())) == ["SPY"]
    assert asyncio.run(watchlist.remove("SPY", settings())) == []
    # SPY is still in the market context bar
    assert live.streamed[-1] == ["SPY", "QQQ"]


def test_refuses_more_than_the_maximum(store: WatchlistStore):
    watchlist = Watchlist(store, FakeLive())
    for i in range(MAX_SYMBOLS - 2):
        store.add(f"T{i}")
    with pytest.raises(WatchlistError):
        asyncio.run(watchlist.add("NVQL", settings()))


def test_without_a_database_it_reads_the_setting_and_cannot_be_edited():
    watchlist = Watchlist(None, FakeLive())
    assert watchlist.symbols(settings()) == ["SPY", "AAPL"]
    with pytest.raises(WatchlistError):
        asyncio.run(watchlist.add("NVQL", settings()))


def test_live_service_follows_new_symbols_while_stopped():
    service = LiveService(broker_factory=object)
    asyncio.run(service.set_symbols(["spy", "aapl"]))
    assert service.symbols == ["SPY", "AAPL"]


# --- API ---


@pytest.fixture
def client(store: WatchlistStore) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.state.watchlist = Watchlist(
        store, FakeLive(known={"SPY", "AAPL", "QQQ", "NVQL"}))
    app.dependency_overrides[get_settings] = settings
    return TestClient(app)


def test_api_lists_adds_and_removes(client: TestClient):
    assert client.get("/api/watchlist").json() == {"symbols": ["SPY", "AAPL"]}
    added = client.post("/api/watchlist", json={"symbol": "nvql"})
    assert added.status_code == 200
    assert added.json() == {"symbols": ["SPY", "AAPL", "NVQL"]}
    removed = client.delete("/api/watchlist/AAPL")
    assert removed.json() == {"symbols": ["SPY", "NVQL"]}


def test_api_unknown_symbol_is_404(client: TestClient):
    response = client.post("/api/watchlist", json={"symbol": "ZZZZ"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown symbol: ZZZZ"


def test_api_invalid_symbol_is_422(client: TestClient):
    assert client.post(
        "/api/watchlist", json={"symbol": "NV QL"}).status_code == 422
