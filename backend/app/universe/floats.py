"""Download every stock's free float from Massive (formerly Polygon.io).

Usage (from the backend folder), about once a day:
    python -m app.universe.floats
"""

import json
import logging
import time
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.config import get_settings
from app.storage.floats import FloatRecord, FloatStore
from app.storage.migrate import migrate

logger = logging.getLogger(__name__)

MASSIVE_FLOAT_URL = "https://api.massive.com/stocks/vX/float?limit=5000"
PAGE_PAUSE_SECONDS = 13.0  # the free plan allows 5 calls a minute
MIN_FLOATS = 2000  # far fewer means a broken download, so the old floats are kept

Fetch = Callable[[str], dict[str, Any]]


def with_key(url: str, api_key: str) -> str:
    """The URL with apiKey added. Massive's next-page links don't include it."""
    parts = urlsplit(url)
    query = [*parse_qsl(parts.query), ("apiKey", api_key)]
    return urlunsplit(parts._replace(query=urlencode(query)))


def fetch_json(url: str) -> dict[str, Any]:
    """GET a JSON object. Errors never show the URL, because the URL holds the API key."""
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            body: dict[str, Any] = json.loads(response.read())
            return body
    except OSError as exc:  # HTTP errors, connection errors and timeouts
        code = getattr(exc, "code", None)
        detail = f"HTTP {code}" if code else type(exc).__name__
        raise RuntimeError(f"Massive request failed: {detail}") from None


def parse_page(body: dict[str, Any]) -> list[FloatRecord]:
    """One page's floats; entries without a ticker or a whole share count are skipped."""
    records = []
    for item in body.get("results", []):
        ticker, shares = item.get("ticker"), item.get("free_float")
        if isinstance(ticker, str) and isinstance(shares, int) and shares >= 0:
            records.append(FloatRecord(ticker.upper(), shares,
                           item.get("effective_date")))
    return records


def download_floats(
    api_key: str,
    fetch: Fetch = fetch_json,
    pause: Callable[[float], None] = time.sleep,
) -> list[FloatRecord]:
    """Every page of floats, following next_url and pausing between pages for the rate limit."""
    records: list[FloatRecord] = []
    url: str | None = MASSIVE_FLOAT_URL
    while url is not None:
        body = fetch(with_key(url, api_key))
        records.extend(parse_page(body))
        url = body.get("next_url")
        if url is not None:
            pause(PAGE_PAUSE_SECONDS)
    return records


def refresh_floats(
    store: FloatStore | None = None,
    api_key: str | None = None,
    fetch: Fetch = fetch_json,
    pause: Callable[[float], None] = time.sleep,
) -> int:
    """Download all floats and replace the stored set. Returns how many were saved."""
    key = api_key if api_key is not None else get_settings(
    ).massive_api_key.get_secret_value()
    if not key:
        raise RuntimeError("MASSIVE_API_KEY is not set in .env")
    records = download_floats(key, fetch, pause)
    if len(records) < MIN_FLOATS:
        raise RuntimeError(
            f"Only {len(records)} floats downloaded (expected {MIN_FLOATS}+); kept the old floats"
        )
    count = (store or FloatStore()).replace_all(records)
    logger.info("Saved %d floats", count)
    return count


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    migrate()
    count = refresh_floats()
    print(f"Saved {count} floats.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
