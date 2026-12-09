"""Stream live quotes and metrics from Schwab until you press Ctrl+C.

Usage (from the backend folder):
    python -m app.brokers.schwab.stream AAPL SPY
    python -m app.brokers.schwab.stream AAPL --count 20   # stop after 20 updates
"""

import argparse
import asyncio
import logging
from contextlib import aclosing
from decimal import Decimal

from app.brokers.base import BrokerError
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.live.feed import prepare_metrics
from app.market.metrics import MetricsEngine, SymbolMetrics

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


async def _run(symbols: list[str], count: int | None) -> int:
    engine = MetricsEngine()
    received = 0
    async with SchwabBroker() as broker:
        await prepare_metrics(broker, engine, symbols)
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
