"""Tests for database migrations and the bar store."""

import sqlite3
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.brokers.models import Bar, Timeframe
from app.storage.bars import BarStore
from app.storage.migrate import applied_versions, discover, migrate

START = datetime(2026, 12, 9, 14, 30, tzinfo=UTC)
M1 = Timeframe("1m")


def make_bar(minute: int = 0, close: str = "10.25", symbol: str = "AAPL") -> Bar:
    return Bar(
        symbol=symbol,
        timeframe=M1,
        start=START + timedelta(minutes=minute),
        open=Decimal("10.00"),
        high=Decimal("10.50"),
        low=Decimal("9.95"),
        close=Decimal(close),
        volume=1_000,
    )


@pytest.fixture
def db_file(tmp_path: Path) -> Path:
    path = tmp_path / "test.sqlite3"
    migrate(db_file=path)
    return path


@pytest.fixture
def store(db_file: Path) -> BarStore:
    return BarStore(db_file=db_file)


# --- migrations ---------------------------------------------------------------


def test_migrate_is_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "test.sqlite3"
    assert len(migrate(db_file=path)) >= 1
    assert migrate(db_file=path) == []


def test_migrate_records_each_version(db_file: Path) -> None:
    with sqlite3.connect(db_file) as conn:
        assert 1 in set(applied_versions(conn))


@pytest.mark.parametrize("name", ["1_bars.sql", "0001-bars.sql", "0001_Bars.sql", "abcd_bars.sql"])
def test_discover_rejects_bad_file_names(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("SELECT 1;")
    with pytest.raises(ValueError):
        discover(tmp_path)


def test_discover_rejects_duplicate_versions(tmp_path: Path) -> None:
    (tmp_path / "0001_first.sql").write_text("SELECT 1;")
    (tmp_path / "0001_second.sql").write_text("SELECT 1;")
    with pytest.raises(ValueError):
        discover(tmp_path)


def test_failed_migration_rolls_back(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "0001_good.sql").write_text("CREATE TABLE good (x INTEGER);")
    (migrations / "0002_broken.sql").write_text("CREATE TABLE half (x INTEGER);\nNOT VALID SQL;")
    path = tmp_path / "test.sqlite3"

    with pytest.raises(sqlite3.Error):
        migrate(db_file=path, directory=migrations)

    with sqlite3.connect(path) as conn:
        assert set(applied_versions(conn)) == {1}
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    assert "good" in tables
    assert "half" not in tables


# --- bar store ----------------------------------------------------------------


def test_save_and_load_round_trip_keeps_exact_decimals(store: BarStore) -> None:
    bar = make_bar(close="10.1234")
    assert store.save([bar]) == 1

    loaded = store.load("AAPL", M1, START, START + timedelta(minutes=1))

    assert loaded == [bar]
    assert loaded[0].close == Decimal("10.1234")


def test_save_upserts_existing_bar(store: BarStore) -> None:
    store.save([make_bar(close="10.25")])
    store.save([make_bar(close="10.40")])

    loaded = store.load("AAPL", M1, START, START + timedelta(minutes=1))

    assert len(loaded) == 1
    assert loaded[0].close == Decimal("10.40")


def test_load_uses_half_open_range_in_order(store: BarStore) -> None:
    store.save([make_bar(2), make_bar(0), make_bar(1), make_bar(3)])

    loaded = store.load("AAPL", M1, START, START + timedelta(minutes=3))

    assert [bar.start for bar in loaded] == [
        START + timedelta(minutes=m) for m in (0, 1, 2)]


def test_load_filters_by_symbol(store: BarStore) -> None:
    store.save([make_bar(symbol="AAPL"), make_bar(symbol="TSLA")])

    loaded = store.load("TSLA", M1, START, START + timedelta(minutes=1))

    assert [bar.symbol for bar in loaded] == ["TSLA"]


def test_latest_start(store: BarStore) -> None:
    assert store.latest_start("AAPL", M1) is None

    store.save([make_bar(0), make_bar(5), make_bar(2)])

    assert store.latest_start("AAPL", M1) == START + timedelta(minutes=5)
