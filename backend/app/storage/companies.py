"""Save and load company facts (headquarters country) in SQLite."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.db import get_connection
from app.storage.bars import to_db_time

_SAVE = (
    "INSERT OR REPLACE INTO companies (symbol, cik, country_code, country, updated_at) "
    "VALUES (?, ?, ?, ?, ?)"
)

# A company whose country couldn't be found is looked up again after this long.
RETRY_UNKNOWN_AFTER = timedelta(days=7)


@dataclass(frozen=True)
class Company:
    symbol: str
    cik: str | None  # SEC's company number, 10 digits
    country_code: str | None  # e.g. "CN"; None when there is no standard code for it
    country: str | None  # e.g. "China"; None when the SEC record has no address


class CompanyStore:
    """One row per symbol, written when the company is looked up."""

    def __init__(self, db_file: Path | None = None) -> None:
        self._db_file = db_file

    def save(self, company: Company, now: datetime | None = None) -> None:
        stamp = to_db_time(now or datetime.now(UTC))
        row = (company.symbol, company.cik,
               company.country_code, company.country, stamp)
        with get_connection(self._db_file) as conn:
            conn.execute(_SAVE, row)

    def symbols(self, now: datetime | None = None) -> set[str]:
        """Symbols that need no lookup: those with a country, and unknowns checked recently."""
        cutoff = to_db_time((now or datetime.now(UTC)) - RETRY_UNKNOWN_AFTER)
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol FROM companies WHERE country IS NOT NULL OR updated_at >= ?",
                (cutoff,),
            ).fetchall()
        return {row[0] for row in rows}

    def all(self) -> dict[str, Company]:
        """Every stored company, by symbol."""
        with get_connection(self._db_file) as conn:
            rows = conn.execute(
                "SELECT symbol, cik, country_code, country FROM companies"
            ).fetchall()
        return {row[0]: Company(row[0], row[1], row[2], row[3]) for row in rows}
