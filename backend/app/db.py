"""SQLite connection helpers."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import get_settings


def connect(db_file: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with safe defaults, creating the folder if needed."""
    path = db_file or get_settings().database_file
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_connection(db_file: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a connection that commits on success, rolls back on error, and always closes."""
    conn = connect(db_file)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def check_database(db_file: Path | None = None) -> bool:
    """Return True if the database answers a simple query."""
    with get_connection(db_file) as conn:
        return conn.execute("SELECT 1").fetchone()[0] == 1
