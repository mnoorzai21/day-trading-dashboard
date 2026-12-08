"""Stream live quotes and metrics from Schwab until you press Ctrl+C.

Usage (from the backend folder):
    python -m app.brokers.schwab.stream AAPL SPY
    python -m app.brokers.schwab.stream AAPL --count 20   # stop after 20 updates
"""

import argparse
import asyncio
import logging
from contextlib import aclosing
from datetime import UTC, datetime
from decimal import Decimal

from app.brokers.base import BrokerAdapter, BrokerError
from app.brokers.models import Timeframe
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.market.metrics import MetricsEngine, SymbolMetrics
from app.market.sessions import trade_date, trade_date_window

logger = logging.getLogger(__name__)

HEADER = (
    f"{'Symbol':<8}{'Last':>10}{'Chg%':>8}{'VWAP':>10}{'vsVWAP%':>9}"
    f"{'HOD':>10}{'LOD':>10}{'Sprd%':>7}{'Volume':>14}  Session"
)


def _num(value: Decimal | None, places: int = 2) -> str:
    return "-" if value is None else f"{value:.{places}f}"


def format_metrics_row(m: SymbolMetrics) -> str:
    return (
        f"{m.symbol:<8}{_num(m.last):>10}{_num(m.change_pct):>8}{_num(m.vwap):>10}"
        f"{_num(m.vwap_distance_pct):>9}{_num(m.high):>10}{_num(m.low):>10}"
        f"{_num(m.spread_pct):>7}{m.volume:>14,}  {m.session}"
    )


async def _seed_today(broker: BrokerAdapter, engine: MetricsEngine, symbols: list[str]) -> None:
    """Load today's 1-minute bars so VWAP and high/low of day are right from the start."""
    now = datetime.now(UTC)
    start, _ = trade_date_window(trade_date(now))
    for symbol in symbols:
        try:
            bars = await broker.get_history(symbol, Timeframe.MINUTE_1, start, now)
        except BrokerError as exc:
            logger.warning(
                "Could not load today's bars for %s: %s", symbol, exc)
            continue
        engine.tracker(symbol).seed_from_bars(bars)


async def _run(symbols: list[str], count: int | None) -> int:
    engine = MetricsEngine()
    received = 0
    async with SchwabBroker() as broker:
        await _seed_today(broker, engine, symbols)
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
