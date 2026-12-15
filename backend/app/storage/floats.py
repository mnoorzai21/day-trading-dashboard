"""Save and load each stock's free float in SQLite."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.db import get_connection
from app.storage.bars import to_db_time

_INSERT = (
    "INSERT OR REPLACE INTO floats (symbol, float_shares, effective_date, updated_at) "
    "VALUES (?, ?, ?, ?)"
)


@dataclass(frozen=True)
class FloatRecord:
    symbol: str
    float_shares: int
    # the date the source measured it, e.g. "2026-10-17"
    effective_date: str | None = None


class FloatStore:
    """Free float per symbol, replaced whole on each refresh."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def replace_all(self, records: Iterable[FloatRecord], now: datetime | None = None) -> int:
        """Swap in a fresh set in one transaction, so readers never see a half-written table."""
        stamp = to_db_time(now or datetime.now(UTC))
        rows = [(r.symbol, r.float_shares, r.effective_date, stamp)
                for r in records]
        with get_connection(self._db_file) as conn:
            conn.execute("DELETE FROM floats")
            conn.executemany(_INSERT, rows)
        return len(rows)

    def shares(self) -> dict[str, int]:
        """Float shares by symbol."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol, float_shares FROM floats").fetchall()
        return {row[0]: int(row[1]) for row in rows}

    def count(self) -> int:
        with get_connection(self._db_file) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM floats").fetchone()[0])

    def updated_at(self) -> datetime | None:
        """When the floats were last refreshed, or None if they never were."""
        with get_connection(self._db_file) as conn:
            value = conn.execute(
                "SELECT MAX(updated_at) FROM floats").fetchone()[0]
        return None if value is None else datetime.fromisoformat(value)
