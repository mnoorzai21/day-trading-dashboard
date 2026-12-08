"""Stream live quotes from Schwab until you press Ctrl+C.

Usage (from the backend folder):
    python -m app.brokers.schwab.stream AAPL SPY
    python -m app.brokers.schwab.stream AAPL --count 20   # stop after 20 updates
"""

import argparse
import asyncio
import logging
from contextlib import aclosing

from app.brokers.base import BrokerError
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.brokers.schwab.quote import HEADER, format_quote_row


async def _run(symbols: list[str], count: int | None) -> int:
    print(HEADER)
    received = 0
    async with SchwabBroker() as broker, aclosing(broker.stream_quotes(symbols)) as quotes:
        async for quote in quotes:
            print(format_quote_row(quote))
            received += 1
            if count is not None and received >= count:
                break
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Stream live quotes from Schwab.")
    parser.add_argument("symbols", nargs="+", help="ticker symbols, e.g. AAPL SPY")
    parser.add_argument("--count", type=int, help="stop after this many updates")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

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
