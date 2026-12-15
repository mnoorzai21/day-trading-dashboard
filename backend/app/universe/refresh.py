"""Refresh the ticker universe from the Nasdaq Trader symbol directory.

Usage (from the backend folder):
    python -m app.universe.refresh
"""

import logging
import urllib.request
from collections.abc import Callable

from app.storage.migrate import migrate
from app.storage.tickers import TickerStore
from app.universe.symbols import build_universe

logger = logging.getLogger(__name__)

NASDAQ_LISTED_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_LISTED_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"

# A real refresh finds several thousand stocks. Far fewer means a broken or partial download,
# and saving it would leave the scanner nearly blind, so the old list is kept instead.
MIN_TICKERS = 2000


def fetch_text(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def refresh(store: TickerStore | None = None, fetch: Callable[[str], str] = fetch_text) -> int:
    """Download both files, keep common stocks, and replace the stored list. Returns the count."""
    tickers = build_universe(fetch(NASDAQ_LISTED_URL), fetch(OTHER_LISTED_URL))
    if len(tickers) < MIN_TICKERS:
        message = f"Only {len(tickers)} tickers parsed (expected {MIN_TICKERS}+); kept the old list"
        raise RuntimeError(message)
    count = (store or TickerStore()).replace_all(tickers)
    logger.info("Saved %d tickers", count)
    return count


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    migrate()
    count = refresh()
    print(f"Saved {count} tickers.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
