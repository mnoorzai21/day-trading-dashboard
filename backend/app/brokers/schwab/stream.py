"""Stream live quotes and metrics from Schwab until you press Ctrl+C.

Usage (from the backend folder):
    python -m app.brokers.schwab.stream AAPL SPY
    python -m app.brokers.schwab.stream AAPL --count 20   # stop after 20 updates
"""

import argparse
import asyncio
import logging
from contextlib import aclosing
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.brokers.base import BrokerAdapter, BrokerError
from app.brokers.models import Timeframe
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.market.metrics import MetricsEngine, SymbolMetrics
from app.market.rvol import VolumeProfile
from app.market.sessions import trade_date

logger = logging.getLogger(__name__)

LOOKBACK_DAYS = 14  # calendar days of 1-minute bars (about 10 trading days)

HEADER = (
    f"{'Symbol':<8}{'Last':>10}{'Chg%':>8}{'VWAP':>10}{'vsVWAP%':>9}"
    f"{'HOD':>10}{'LOD':>10}{'RVol':>7}{'Sess Vol':>13}  Session"
)


def _num(value: Decimal | None, places: int = 2) -> str:
    return "-" if value is None else f"{value:.{places}f}"


def format_metrics_row(m: SymbolMetrics) -> str:
    return (
        f"{m.symbol:<8}{_num(m.last):>10}{_num(m.change_pct):>8}{_num(m.vwap):>10}"
        f"{_num(m.vwap_distance_pct):>9}{_num(m.high):>10}{_num(m.low):>10}"
        f"{_num(m.rvol):>7}{m.session_volume:>13,}  {m.session}"
    )


async def _prepare(broker: BrokerAdapter, engine: MetricsEngine, symbols: list[str]) -> None:
    """Build each symbol's volume profile from past days and seed today's metrics."""
    now = datetime.now(UTC)
    today = trade_date(now)
    for symbol in symbols:
        try:
            bars = await broker.get_history(
                symbol, Timeframe.MINUTE_1, now -
                timedelta(days=LOOKBACK_DAYS), now
            )
        except BrokerError as exc:
            logger.warning("Could not load history for %s: %s", symbol, exc)
            continue
        past = [bar for bar in bars if trade_date(bar.start) < today]
        todays = [bar for bar in bars if trade_date(bar.start) == today]
        tracker = engine.tracker(symbol)
        tracker.volume_profile = VolumeProfile.from_bars(past)
        tracker.seed_from_bars(todays)


async def _run(symbols: list[str], count: int | None) -> int:
    engine = MetricsEngine()
    received = 0
    async with SchwabBroker() as broker:
        await _prepare(broker, engine, symbols)
        print(HEADER)
        async with aclosing(broker.stream_quotes(symbols)) as quotes:
            async for quote in quotes:
                print(format_metrics_row(engine.update(quote)))
                received += 1
                if count is not None and received >= count:
                    break
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Stream live quotes and metrics from Schwab.")
    parser.add_argument("symbols", nargs="+",
                        help="ticker symbols, e.g. AAPL SPY")
    parser.add_argument("--count", type=int,
                        help="stop after this many updates")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING,
                        format="%(levelname)s %(message)s")

    try:
        return asyncio.run(_run(args.symbols, args.count))
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0
    except (SchwabAuthError, BrokerError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
