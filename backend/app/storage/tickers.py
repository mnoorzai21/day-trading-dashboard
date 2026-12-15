"""Save and load the ticker universe in SQLite."""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from app.db import get_connection
from app.storage.bars import to_db_time
from app.universe.symbols import Ticker

_INSERT = "INSERT INTO tickers (symbol, name, exchange, updated_at) VALUES (?, ?, ?, ?)"


class TickerStore:
    """The list of stocks the scanner watches, replaced whole on each refresh."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def replace_all(self, tickers: Iterable[Ticker], now: datetime | None = None) -> int:
        """Swap in a fresh list in one transaction, so readers never see a half-written table."""
        stamp = to_db_time(now or datetime.now(UTC))
        rows = [(t.symbol, t.name, t.exchange, stamp) for t in tickers]
        with get_connection(self._db_file) as conn:
            conn.execute("DELETE FROM tickers")
            conn.executemany(_INSERT, rows)
        return len(rows)

    def symbols(self) -> list[str]:
        """Every symbol, A-Z."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute("SELECT symbol FROM tickers ORDER BY symbol").fetchall()
        return [row[0] for row in rows]

    def count(self) -> int:
        with get_connection(self._db_file) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM tickers").fetchone()[0])

    def updated_at(self) -> datetime | None:
        """When the list was last refreshed, or None if it never was."""
        with get_connection(self._db_file) as conn:
            value = conn.execute("SELECT MAX(updated_at) FROM tickers").fetchone()[0]
        return None if value is None else datetime.fromisoformat(value)
