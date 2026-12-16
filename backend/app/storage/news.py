"""Save and load news articles in SQLite."""

import sqlite3
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from app.db import get_connection
from app.news.models import NewsItem
from app.storage.bars import to_db_time

_SAVE = (
    "INSERT OR REPLACE INTO news (id, headline, source, url, created_at) VALUES (?, ?, ?, ?, ?)"
)
_COLUMNS = "n.id, n.headline, n.source, n.url, n.created_at"


class NewsStore:
    """News articles and the symbols each one is about."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def save(self, items: Iterable[NewsItem]) -> int:
        """Insert or update articles (the same id twice is one article). Returns how many."""
        saved = list(items)
        with get_connection(self._db_file) as conn:
            for item in saved:
                conn.execute(
                    _SAVE,
                    (item.id, item.headline, item.source,
                     item.url, to_db_time(item.created_at)),
                )
                conn.execute(
                    "DELETE FROM news_symbols WHERE news_id = ?", (item.id,))
                conn.executemany(
                    "INSERT INTO news_symbols (news_id, symbol) VALUES (?, ?)",
                    [(item.id, symbol) for symbol in item.symbols],
                )
        return len(saved)

    def latest_time(self) -> datetime | None:
        """When the newest stored article was published, or None if there are none."""
        with get_connection(self._db_file) as conn:
            value = conn.execute(
                "SELECT MAX(created_at) FROM news").fetchone()[0]
        return None if value is None else datetime.fromisoformat(value)

    def latest_times(self, since: datetime) -> dict[str, datetime]:
        """Each symbol's newest article time at or after `since`: one query for all symbols."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT s.symbol, MAX(n.created_at) FROM news_symbols s "
                "JOIN news n ON n.id = s.news_id WHERE n.created_at >= ? GROUP BY s.symbol",
                (to_db_time(since),),
            ).fetchall()
        return {row[0]: datetime.fromisoformat(row[1]) for row in rows}

    def for_symbol(self, symbol: str, since: datetime, limit: int = 20) -> list[NewsItem]:
        """One symbol's articles published at or after `since`, newest first."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM news n JOIN news_symbols s ON s.news_id = n.id "
                "WHERE s.symbol = ? AND n.created_at >= ? "
                "ORDER BY n.created_at DESC, n.id DESC LIMIT ?",
                (symbol.strip().upper(), to_db_time(since), limit),
            ).fetchall()
            return [self._item(conn, row) for row in rows]

    def recent(self, limit: int = 50) -> list[NewsItem]:
        """The newest articles for any symbol, newest first."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM news n ORDER BY n.created_at DESC, n.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [self._item(conn, row) for row in rows]

    @staticmethod
    def _item(conn: sqlite3.Connection, row: sqlite3.Row) -> NewsItem:
        symbols = conn.execute(
            "SELECT symbol FROM news_symbols WHERE news_id = ? ORDER BY rowid", (
                row[0],)
        ).fetchall()
        return NewsItem(
            id=row[0],
            headline=row[1],
            source=row[2],
            url=row[3],
            created_at=datetime.fromisoformat(row[4]),
            symbols=tuple(s[0] for s in symbols),
        )
