"""Print live quotes from Schwab.

Usage (from the backend folder):
    python -m app.brokers.schwab.quote AAPL MSFT SPY
"""

import argparse
import asyncio
from decimal import Decimal

from app.brokers.base import BrokerError
from app.brokers.models import Quote
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker


def _fmt(value: Decimal | None) -> str:
    return "-" if value is None else f"{value:.2f}"


HEADER = f"{'Symbol':<8}{'Bid':>10}{'Ask':>10}{'Last':>10}{'Spread':>9}{'Volume':>14}  Time"


def format_quote_row(quote: Quote) -> str:
    time_local = quote.timestamp.astimezone()  # this computer's time zone
    return (
        f"{quote.symbol:<8}{_fmt(quote.bid):>10}{_fmt(quote.ask):>10}{_fmt(quote.last):>10}"
        f"{_fmt(quote.spread):>9}{quote.volume:>14,}  {time_local:%I:%M:%S %p}"
    )


async def _run(symbols: list[str]) -> int:
    async with SchwabBroker() as broker:
        quotes = await broker.get_quotes(symbols)

    print(HEADER)
    for quote in quotes.values():
        print(format_quote_row(quote))

    missing = [s.upper() for s in symbols if s.upper() not in quotes]
    if missing:
        print(f"No quote returned for: {', '.join(missing)}")
    return 0 if quotes else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Print live quotes from Schwab.")
    parser.add_argument("symbols", nargs="+",
                        help="ticker symbols, e.g. AAPL MSFT")
    args = parser.parse_args()
    try:
        return asyncio.run(_run(args.symbols))
    except (SchwabAuthError, BrokerError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
