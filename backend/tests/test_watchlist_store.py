from pathlib import Path

import pytest

from app.storage.migrate import migrate
from app.storage.watchlist import WatchlistStore


@pytest.fixture
def store(tmp_path: Path) -> WatchlistStore:
    db_file = tmp_path / "test.sqlite3"
    migrate(db_file)
    return WatchlistStore(db_file)


def test_first_load_fills_from_the_default(store: WatchlistStore):
    assert store.load(["SPY", "AAPL"]) == ["SPY", "AAPL"]


def test_later_loads_ignore_the_default(store: WatchlistStore):
    store.load(["SPY", "AAPL"])
    assert store.load(["TSLA"]) == ["SPY", "AAPL"]


def test_add_appends_once(store: WatchlistStore):
    store.load(["SPY"])
    assert store.add("NVQL") is True
    assert store.add("NVQL") is False
    assert store.load([]) == ["SPY", "NVQL"]


def test_remove_keeps_the_order_of_the_rest(store: WatchlistStore):
    store.load(["SPY", "AAPL", "TSLA"])
    assert store.remove("AAPL") is True
    assert store.remove("AAPL") is False
    store.add("NVQL")
    assert store.load([]) == ["SPY", "TSLA", "NVQL"]


def test_an_empty_watchlist_stays_empty(store: WatchlistStore):
    store.load(["SPY"])
    store.remove("SPY")
    # not filled again from the default
    assert store.load(["SPY", "QQQ"]) == []
