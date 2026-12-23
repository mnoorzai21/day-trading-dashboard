"""Save and load price bars in SQLite."""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from app.brokers.models import Bar, Timeframe
from app.db import get_connection

_UPSERT = """
INSERT INTO bars (symbol, timeframe, start, open, high, low, close, volume)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (symbol, timeframe, start) DO UPDATE SET
    open = excluded.open,
    high = excluded.high,
    low = excluded.low,
    close = excluded.close,
    volume = excluded.volume
"""


def to_db_time(moment: datetime) -> str:
    """UTC in one fixed format, e.g. 2026-12-09T14:30:00Z, so text order matches time order."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class BarStore:
    """Saves bars (insert, or update if the bar already exists) and loads them by time range."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def save(self, bars: Iterable[Bar]) -> int:
        """Insert or update bars. Returns how many were written."""
        rows = [
            (
                bar.symbol,
                bar.timeframe.value,
                to_db_time(bar.start),
                str(bar.open),
                str(bar.high),
                str(bar.low),
                str(bar.close),
                bar.volume,
            )
            for bar in bars
        ]
        if rows:
            with get_connection(self._db_file) as conn:
                conn.executemany(_UPSERT, rows)
        return len(rows)

    def load(self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime) -> list[Bar]:
        """Bars with start <= bar.start < end, oldest first."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol, timeframe, start, open, high, low, close, volume FROM bars "
                "WHERE symbol = ? AND timeframe = ? AND start >= ? AND start < ? "
                "ORDER BY start",
                (symbol.strip().upper(), timeframe.value,
                 to_db_time(start), to_db_time(end)),
            ).fetchall()
        return [Bar(**dict(row)) for row in rows]

    def latest_start(self, symbol: str, timeframe: Timeframe) -> datetime | None:
        """Start time of the newest stored bar, or None if there are none."""
        with get_connection(self._db_file) as conn:
            value = conn.execute(
                "SELECT MAX(start) FROM bars WHERE symbol = ? AND timeframe = ?",
                (symbol.strip().upper(), timeframe.value),
            ).fetchone()[0]
        return None if value is None else datetime.fromisoformat(value)

    def starts(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> set[datetime]:
        """Start times of the stored bars with start <= bar.start < end."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT start FROM bars "
                "WHERE symbol = ? AND timeframe = ? AND start >= ? AND start < ?",
                (symbol.strip().upper(), timeframe.value,
                 to_db_time(start), to_db_time(end)),
            ).fetchall()
        return {datetime.fromisoformat(row[0]) for row in rows}
