"""Apply database migrations: numbered .sql files in app/storage/migrations/, in order.

Usage (from the backend folder):
    python -m app.storage.migrate
"""

import logging
import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.db import get_connection

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_FILE_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    path: Path


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """All migration files, oldest first. Names must look like 0001_create_bars.sql."""
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.match(path.name)
        if match is None:
            raise ValueError(
                f"Bad migration file name: {path.name} (expected 0001_description.sql)")
        migrations.append(Migration(int(match[1]), match[2], path))

    versions = [m.version for m in migrations]
    if len(versions) != len(set(versions)):
        raise ValueError("Two migration files share the same version number")
    return migrations


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    """Versions already applied to this database (creates the tracking table if needed)."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )
    return {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}


def migrate(db_file: Path | None = None, directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Apply every pending migration in order, each in its own transaction."""
    applied: list[Migration] = []
    with get_connection(db_file) as conn:
        done = applied_versions(conn)
        conn.commit()

        for migration in discover(directory):
            if migration.version in done:
                continue
            sql = migration.path.read_text(encoding="utf-8")
            applied_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            # version is an int and name is checked by the regex above, so this is safe
            record = (
                "INSERT INTO schema_migrations (version, name, applied_at) "
                f"VALUES ({migration.version}, '{migration.name}', '{applied_at}');"
            )
            try:
                conn.executescript(f"BEGIN;\n{sql}\n{record}\nCOMMIT;")
            except sqlite3.Error:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            logger.info("Applied migration %04d_%s",
                        migration.version, migration.name)
            applied.append(migration)
    return applied


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    applied = migrate()
    if applied:
        print(f"Applied {len(applied)} migration(s).")
    else:
        print("Database is up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
