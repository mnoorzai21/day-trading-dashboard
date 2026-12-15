"""Parse the Nasdaq Trader symbol directory into the stocks the scanner watches.

Two pipe-separated files, both refreshed every business day:
- nasdaqlisted.txt: Nasdaq-listed securities
- otherlisted.txt: NYSE, NYSE American, NYSE Arca, Cboe and IEX listings
"""

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass

EXCHANGES = {"A": "NYSE American", "N": "NYSE", "P": "NYSE Arca", "Z": "Cboe BZX", "V": "IEX"}

# Plain symbols: 1-5 capital letters. Drops class shares (BRK.A), preferreds (ABC$A) and
# anything else with a special character.
_PLAIN_SYMBOL = re.compile(r"^[A-Z]{1,5}$")

# Listings that trade like stock but are not common shares.
_NOT_COMMON = re.compile(
    r"\b(warrants?|units?|rights?|preferred|notes?|debentures?)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Ticker:
    symbol: str
    name: str
    exchange: str


def _rows(text: str) -> Iterable[dict[str, str]]:
    """Data rows. The last line is a 'File Creation Time' footer, not a security."""
    lines = [
        line
        for line in text.splitlines()
        if line.strip() and not line.startswith("File Creation Time")
    ]
    return csv.DictReader(lines, delimiter="|")


def _is_common_stock(symbol: str, name: str, row: dict[str, str]) -> bool:
    return (
        _PLAIN_SYMBOL.match(symbol) is not None
        and row.get("Test Issue") == "N"
        and row.get("ETF") == "N"
        and _NOT_COMMON.search(name) is None
    )


def parse_nasdaq_listed(text: str) -> list[Ticker]:
    """Common stocks from nasdaqlisted.txt."""
    tickers = []
    for row in _rows(text):
        symbol, name = row["Symbol"].strip(), row["Security Name"].strip()
        if _is_common_stock(symbol, name, row):
            tickers.append(Ticker(symbol, name, "Nasdaq"))
    return tickers


def parse_other_listed(text: str) -> list[Ticker]:
    """Common stocks from otherlisted.txt (NYSE and the other exchanges)."""
    tickers = []
    for row in _rows(text):
        symbol, name = row["ACT Symbol"].strip(), row["Security Name"].strip()
        code = row["Exchange"].strip()
        if _is_common_stock(symbol, name, row):
            tickers.append(Ticker(symbol, name, EXCHANGES.get(code, code)))
    return tickers


def build_universe(nasdaq_text: str, other_text: str) -> list[Ticker]:
    """Both files merged, one entry per symbol, sorted A-Z."""
    merged = parse_nasdaq_listed(nasdaq_text) + parse_other_listed(other_text)
    by_symbol = {ticker.symbol: ticker for ticker in merged}
    return sorted(by_symbol.values(), key=lambda ticker: ticker.symbol)
