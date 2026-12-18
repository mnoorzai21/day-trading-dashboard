"""Save and load the live watchlist in SQLite."""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from app.db import get_connection
from app.storage.bars import to_db_time

_SEEDED_KEY = "watchlist_seeded"
_INSERT = "INSERT OR IGNORE INTO watchlist (symbol, position, added_at) VALUES (?, ?, ?)"


class WatchlistStore:
    """The watchlist's symbols, in the order they were added.

    The first load fills it from a default list (the WATCHLIST setting). After that the table is
    the source of truth, even if every symbol is removed.
    """

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def load(self, default: Iterable[str], now: datetime | None = None) -> list[str]:
        """The symbols in order, filling the table from `default` the very first time."""
        with get_connection(self._db_file) as conn:
            seeded = conn.execute(
                "SELECT 1 FROM app_meta WHERE key = ?", (_SEEDED_KEY,)
            ).fetchone()
            if seeded is None:
                stamp = to_db_time(now or datetime.now(UTC))
                rows = [(symbol, i, stamp)
                        for i, symbol in enumerate(dict.fromkeys(default))]
                conn.executemany(_INSERT, rows)
                conn.execute(
                    "INSERT INTO app_meta (key, value) VALUES (?, '1')", (_SEEDED_KEY,))
            found = conn.execute(
                "SELECT symbol FROM watchlist ORDER BY position").fetchall()
        return [row[0] for row in found]

    def add(self, symbol: str, now: datetime | None = None) -> bool:
        """Append a symbol at the end. False if it was already there."""
        stamp = to_db_time(now or datetime.now(UTC))
        with get_connection(self._db_file) as conn:
            position = conn.execute(
                "SELECT COALESCE(MAX(position) + 1, 0) FROM watchlist"
            ).fetchone()[0]
            cursor = conn.execute(_INSERT, (symbol, position, stamp))
        return cursor.rowcount == 1

    def remove(self, symbol: str) -> bool:
        """Remove a symbol. False if it wasn't there."""
        with get_connection(self._db_file) as conn:
            cursor = conn.execute(
                "DELETE FROM watchlist WHERE symbol = ?", (symbol,))
        return cursor.rowcount == 1
