import pytest

from app.db import check_database, connect, get_connection


def test_creates_database_file_and_folders(tmp_path):
    db_file = tmp_path / "nested" / "test.sqlite3"
    assert check_database(db_file)
    assert db_file.exists()


def test_connection_uses_wal_and_foreign_keys(tmp_path):
    conn = connect(tmp_path / "test.sqlite3")
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()


def test_changes_roll_back_on_error(tmp_path):
    db_file = tmp_path / "test.sqlite3"
    with get_connection(db_file) as conn:
        conn.execute("CREATE TABLE items (name TEXT)")

        with pytest.raises(RuntimeError), get_connection(db_file) as conn:
            conn.execute("INSERT INTO items VALUES ('a')")
            raise RuntimeError("boom")

    with get_connection(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0
