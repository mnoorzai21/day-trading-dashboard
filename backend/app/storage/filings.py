"""Save and load each company's newest dilution filing in SQLite."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from app.db import get_connection
from app.storage.bars import to_db_time

_SAVE = (
    "INSERT OR REPLACE INTO dilution_filings (symbol, form, filed_on, url, checked_at) "
    "VALUES (?, ?, ?, ?, ?)"
)


@dataclass(frozen=True)
class DilutionFiling:
    symbol: str
    form: str  # e.g. "S-3", "424B5"
    filed_on: date
    url: str | None  # the filing on sec.gov


class FilingStore:
    """One row per checked symbol: its newest dilution filing, or none, and when checked."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def save(self, symbol: str, filing: DilutionFiling | None, now: datetime | None = None) -> None:
        """Record a check: the filing found, or None (so the symbol isn't checked again soon)."""
        stamp = to_db_time(now or datetime.now(UTC))
        row = (
            symbol,
            filing.form if filing else None,
            filing.filed_on.isoformat() if filing else None,
            filing.url if filing else None,
            stamp,
        )
        with get_connection(self._db_file) as conn:
            conn.execute(_SAVE, row)

    def checked_since(self, cutoff: datetime) -> set[str]:
        """Symbols checked at or after `cutoff`."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol FROM dilution_filings WHERE checked_at >= ?",
                (to_db_time(cutoff),),
            ).fetchall()
        return {row[0] for row in rows}

    def recent(self) -> dict[str, DilutionFiling]:
        """Every stored dilution filing, by symbol (symbols with none are left out)."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol, form, filed_on, url FROM dilution_filings WHERE form IS NOT NULL"
            ).fetchall()
        return {
            row[0]: DilutionFiling(
                row[0], row[1], date.fromisoformat(row[2]), row[3])
            for row in rows
        }
