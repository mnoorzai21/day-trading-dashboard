"""Headquarters country for US-listed companies, from SEC EDGAR (free, no account).

Every company listed in the US files with the SEC, foreign ones included, and its record holds
a business address. The SEC asks every program to identify itself with a User-Agent (a name and
an email), set as SEC_USER_AGENT in .env.

Usage (from the backend folder), to look up symbols by hand (always looked up again):
    python -m app.universe.countries NIO FUTU TEVA
"""

import json
import logging
import sys
import time
import urllib.request
from collections.abc import Callable, Iterable
from functools import partial
from typing import Any

from app.config import get_settings
from app.storage.companies import Company, CompanyStore
from app.storage.migrate import migrate

logger = logging.getLogger(__name__)

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
REQUEST_PAUSE_SECONDS = 0.2  # the SEC allows 10 requests a second; stay well under

UNITED_STATES = ("US", "United States")

# EDGAR country names (upper case) -> (ISO code, display name). Others show EDGAR's own name.
COUNTRIES: dict[str, tuple[str, str]] = {
    "UNITED STATES": UNITED_STATES,
    "CHINA": ("CN", "China"),
    "HONG KONG": ("HK", "Hong Kong"),
    "ISRAEL": ("IL", "Israel"),
    "UNITED KINGDOM": ("GB", "United Kingdom"),
    "SINGAPORE": ("SG", "Singapore"),
    "JAPAN": ("JP", "Japan"),
    "MALAYSIA": ("MY", "Malaysia"),
    "AUSTRALIA": ("AU", "Australia"),
    "CAYMAN ISLANDS": ("KY", "Cayman Islands"),
    "BERMUDA": ("BM", "Bermuda"),
    "VIRGIN ISLANDS, BRITISH": ("VG", "British Virgin Islands"),
    "GREECE": ("GR", "Greece"),
    "IRELAND": ("IE", "Ireland"),
    "NETHERLANDS": ("NL", "Netherlands"),
    "GERMANY": ("DE", "Germany"),
    "SWITZERLAND": ("CH", "Switzerland"),
    "INDIA": ("IN", "India"),
    "BRAZIL": ("BR", "Brazil"),
    "MEXICO": ("MX", "Mexico"),
    "KOREA, REPUBLIC OF": ("KR", "South Korea"),
    "THAILAND": ("TH", "Thailand"),
    "INDONESIA": ("ID", "Indonesia"),
}

# EDGAR keeps an address's place in one of two pairs of fields: newer records use
# countryCode/country ("F4"/"China"), older ones stateOrCountry/stateOrCountryDescription.
_ADDRESS_FIELDS = (("countryCode", "country"),
                   ("stateOrCountry", "stateOrCountryDescription"))

Fetch = Callable[[str], dict[str, Any]]


def country_for(
    state_or_country: str | None, description: str | None
) -> tuple[str | None, str | None]:
    """EDGAR's address code and name -> (ISO code, display name), or (None, None) if unknown.

    US states use two letters (CA, NY); EDGAR's foreign codes include a digit (F4 = China).
    """
    code = (state_or_country or "").strip().upper()
    name = (description or "").strip().upper()
    if not code or code == "XX":  # XX = EDGAR's "unknown"
        return None, None
    if code.isalpha():
        return UNITED_STATES
    if name.endswith("CANADA"):  # provinces arrive as "ONTARIO, CANADA"
        return "CA", "Canada"
    if name.startswith("TAIWAN"):
        return "TW", "Taiwan"
    if name in COUNTRIES:
        return COUNTRIES[name]
    return None, name.title() or None


def country_from_submissions(body: dict[str, Any]) -> tuple[str | None, str | None]:
    """The business address's country (falling back to the mailing address), in either format."""
    addresses = body.get("addresses") or {}
    for kind in ("business", "mailing"):
        address = addresses.get(kind) or {}
        for code_field, name_field in _ADDRESS_FIELDS:
            code, name = country_for(address.get(
                code_field), address.get(name_field))
            if name:
                return code, name
    return None, None


def parse_ticker_map(body: dict[str, Any]) -> dict[str, str]:
    """SEC's company_tickers.json -> {"AAPL": "0000320193", ...} (CIKs padded to 10 digits)."""
    tickers: dict[str, str] = {}
    for entry in body.values():
        ticker, cik = entry.get("ticker"), entry.get("cik_str")
        if isinstance(ticker, str) and isinstance(cik, int):
            tickers.setdefault(ticker.upper(), f"{cik:010d}")
    return tickers


def fetch_json(url: str, user_agent: str) -> dict[str, Any]:
    """GET a JSON object from the SEC, identifying this program as the SEC asks."""
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body: dict[str, Any] = json.loads(response.read())
            return body
    except OSError as exc:  # HTTP errors, connection errors and timeouts
        code = getattr(exc, "code", None)
        detail = f"HTTP {code}" if code else type(exc).__name__
        raise RuntimeError(f"SEC request failed: {detail}") from exc


class CountryResolver:
    """Looks up and saves the headquarters country of symbols the store doesn't know yet."""

    def __init__(
        self,
        store: CompanyStore | None = None,
        fetch: Fetch | None = None,
        pause: Callable[[float], None] = time.sleep,
    ) -> None:
        self._store = store or CompanyStore()
        self._fetch = fetch or partial(
            fetch_json, user_agent=get_settings().sec_user_agent)
        self._pause = pause
        # SEC's ticker list, downloaded once
        self._ciks: dict[str, str] | None = None

    def _cik(self, symbol: str) -> str | None:
        if self._ciks is None:
            self._ciks = parse_ticker_map(self._fetch(SEC_TICKERS_URL))
        return self._ciks.get(symbol)

    def resolve(self, symbols: Iterable[str], limit: int = 10, force: bool = False) -> int:
        """Look up at most `limit` symbols that need it (blocking: run it in a thread).

        Returns how many were looked up. `force` looks up every given symbol again. A symbol the
        SEC doesn't list yet is skipped without a request; a failed request is retried next time.
        """
        settled = set() if force else self._store.symbols()
        looked_up = 0
        for symbol in dict.fromkeys(symbols):
            if looked_up >= limit:
                break
            if symbol in settled:
                continue
            cik = self._cik(symbol)
            if cik is None:
                continue
            looked_up += 1
            try:
                body = self._fetch(SUBMISSIONS_URL.format(cik=cik))
            except RuntimeError as exc:
                logger.warning("Could not look up %s: %s", symbol, exc)
                continue
            finally:
                self._pause(REQUEST_PAUSE_SECONDS)
            code, name = country_from_submissions(body)
            self._store.save(Company(symbol, cik, code, name))
        return looked_up


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    symbols = [s.strip().upper()
               for s in (argv if argv is not None else sys.argv[1:])]
    if not symbols:
        print("Usage: python -m app.universe.countries SYMBOL [SYMBOL ...]")
        return 1
    migrate()
    store = CompanyStore()
    CountryResolver(store).resolve(symbols, limit=len(symbols), force=True)
    companies = store.all()
    for symbol in symbols:
        company = companies.get(symbol)
        if company is None:
            print(f"{symbol:<6} not found in SEC EDGAR")
        else:
            print(
                f"{symbol:<6} {company.country_code or '--':<3} {company.country or 'unknown'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
