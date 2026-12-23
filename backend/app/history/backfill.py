"""Backfill historical bars from the broker into the local database.

Each run looks at the whole lookback window and saves the bars that are missing in it,
including holes in the middle (days the app didn't backfill but stored newer bars). The
newest stored bar is saved again, because it may have been incomplete when it was saved;
the upsert in BarStore replaces it. Other stored bars are left as they are.
"""

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.brokers.base import BrokerAdapter
from app.brokers.models import Timeframe
from app.brokers.schwab.broker import SchwabBroker
from app.config import get_settings
from app.storage.bars import BarStore
from app.storage.migrate import migrate

logger = logging.getLogger(__name__)

# How far back to go the first time a symbol is backfilled.
LOOKBACK: dict[Timeframe, timedelta] = {
    Timeframe.MINUTE_1: timedelta(days=10),
    Timeframe.MINUTE_5: timedelta(days=30),
    Timeframe.MINUTE_15: timedelta(days=30),
    Timeframe.HOUR_1: timedelta(days=90),
    Timeframe.DAY_1: timedelta(days=365),
}

DEFAULT_TIMEFRAMES: tuple[Timeframe, ...] = (
    Timeframe.MINUTE_1, Timeframe.DAY_1)


@dataclass
class BackfillReport:
    """Bars saved per "SYMBOL timeframe" key, and the error for any that failed."""

    saved: dict[str, int] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)

    @property
    def total_saved(self) -> int:
        return sum(self.saved.values())


async def backfill_symbol(
    broker: BrokerAdapter, store: BarStore, symbol: str, timeframe: Timeframe, now: datetime
) -> int:
    """Fetch and save the missing bars for one symbol and timeframe. Returns bars saved."""
    symbol = symbol.strip().upper()
    start = now - LOOKBACK[timeframe]
    stored = store.starts(symbol, timeframe, start, now)
    newest = max(stored) if stored else None

    bars = await broker.get_history(symbol, timeframe, start, now)
    # Some brokers return more than asked (Schwab sends at least a day of minute bars):
    # keep the window. Then save the bars missing anywhere in it (holes in the middle too),
    # plus the newest stored one again, which may have been saved before it was complete.
    wanted = [
        bar
        for bar in bars
        if start <= bar.start < now
        and (bar.start not in stored or (newest is not None and bar.start >= newest))
    ]
    if not wanted:
        return 0
    return store.save(wanted)


async def backfill(
    broker: BrokerAdapter,
    store: BarStore,
    symbols: Iterable[str],
    timeframes: Iterable[Timeframe] = DEFAULT_TIMEFRAMES,
    now: datetime | None = None,
) -> BackfillReport:
    """Backfill every symbol and timeframe. One failure does not stop the rest."""
    now = now or datetime.now(UTC)
    timeframes = tuple(timeframes)
    report = BackfillReport()

    for symbol in symbols:
        for timeframe in timeframes:
            key = f"{symbol.strip().upper()} {timeframe.value}"
            try:
                report.saved[key] = await backfill_symbol(broker, store, symbol, timeframe, now)
            except Exception as exc:  # noqa: BLE001 - one bad symbol must not stop the backfill
                logger.warning("Backfill failed for %s: %s", key, exc)
                report.failed[key] = str(exc)

    return report


async def run(symbols: Iterable[str]) -> BackfillReport:
    """Backfill with the real Schwab broker, and always close its connection."""
    broker = SchwabBroker()
    try:
        await broker.connect()
        return await backfill(broker, BarStore(), symbols)
    finally:
        await broker.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = get_settings()
    migrate()

    report = asyncio.run(run(settings.live_symbols))

    for key, count in report.saved.items():
        print(f"{key}: {count} bars")
    for key, error in report.failed.items():
        print(f"{key}: FAILED ({error})")
    print(f"Saved {report.total_saved} bar(s).")
    if report.failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
