"""Dilution warnings from SEC EDGAR: a company that just registered or priced new shares.

A small cap that files an S-3 (or S-1, F-1, F-3) can sell new shares into a run, and a 424B
prospectus is the offering itself. The SEC's submissions file, the same one the country lookup
reads, lists each company's recent filings.

Usage (from the backend folder), to check symbols by hand:
    python -m app.universe.filings SER BDRX NVDA
"""

import logging
import re
import sys
import time
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from functools import partial
from typing import Any

from app.config import get_settings
from app.storage.filings import DilutionFiling, FilingStore
from app.storage.migrate import migrate
from app.universe.countries import (
    REQUEST_PAUSE_SECONDS,
    SEC_TICKERS_URL,
    SUBMISSIONS_URL,
    Fetch,
    fetch_json,
    parse_ticker_map,
)

logger = logging.getLogger(__name__)

# Registration statements (with amendments, ASR and MEF) and 424B prospectuses
DILUTION_FORMS = re.compile(
    r"^(?:(?:S-1|S-3|F-1|F-3)(?:ASR|MEF)?(?:/A)?|424B[1-8])$")
WINDOW = timedelta(days=90)  # only filings this recent count
REFRESH_AFTER = timedelta(hours=6)  # check each symbol again after this long
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _filing_url(cik: str, accession: str, document: str) -> str | None:
    if not accession or not document:
        return None
    return ARCHIVE_URL.format(
        cik=int(cik), accession=accession.replace("-", ""), document=document
    )


def dilution_filing(
    symbol: str, cik: str, body: dict[str, Any], today: date
) -> DilutionFiling | None:
    """The newest dilution filing within WINDOW in a submissions file, or None."""
    recent = (body.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accessions = recent.get("accessionNumber") or []
    documents = recent.get("primaryDocument") or []
    newest: DilutionFiling | None = None
    for i, form in enumerate(forms):
        if not isinstance(form, str) or not DILUTION_FORMS.match(form) or i >= len(dates):
            continue
        try:
            filed = date.fromisoformat(dates[i])
        except (TypeError, ValueError):
            continue
        if today - filed > WINDOW or (newest is not None and filed <= newest.filed_on):
            continue
        accession = accessions[i] if i < len(accessions) else ""
        document = documents[i] if i < len(documents) else ""
        newest = DilutionFiling(symbol, form, filed,
                                _filing_url(cik, accession, document))
    return newest


class FilingsWatcher:
    """Checks the dilution filings of symbols not checked in the last REFRESH_AFTER."""

    def __init__(
        self,
        store: FilingStore | None = None,
        fetch: Fetch | None = None,
        pause: Callable[[float], None] = time.sleep,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._store = store or FilingStore()
        self._fetch = fetch or partial(
            fetch_json, user_agent=get_settings().sec_user_agent)
        self._pause = pause
        self._clock = clock

    def refresh(self, ciks: Mapping[str, str], limit: int = 10) -> int:
        """Check at most `limit` symbols that need it (blocking: run it in a thread).

        `ciks` maps symbols to SEC company numbers. Returns how many were checked; a failed
        request is retried next time.
        """
        now = self._clock()
        fresh = self._store.checked_since(now - REFRESH_AFTER)
        checked = 0
        for symbol, cik in ciks.items():
            if checked >= limit:
                break
            if symbol in fresh:
                continue
            checked += 1
            try:
                body = self._fetch(SUBMISSIONS_URL.format(cik=cik))
            except RuntimeError as exc:
                logger.warning(
                    "Could not check filings for %s: %s", symbol, exc)
                continue
            finally:
                self._pause(REQUEST_PAUSE_SECONDS)
            self._store.save(symbol, dilution_filing(
                symbol, cik, body, now.date()), now)
        return checked

    def recent(self) -> dict[str, DilutionFiling]:
        """The stored dilution filings, by symbol."""
        return self._store.recent()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    symbols = [s.strip().upper()
               for s in (argv if argv is not None else sys.argv[1:])]
    if not symbols:
        print("Usage: python -m app.universe.filings SYMBOL [SYMBOL ...]")
        return 1
    migrate()
    fetch = partial(fetch_json, user_agent=get_settings().sec_user_agent)
    ciks = parse_ticker_map(fetch(SEC_TICKERS_URL))
    store = FilingStore()
    today = datetime.now(UTC).date()
    for symbol in symbols:
        cik = ciks.get(symbol)
        if cik is None:
            print(f"{symbol:<6} not found in SEC EDGAR")
            continue
        filing = dilution_filing(symbol, cik, fetch(
            SUBMISSIONS_URL.format(cik=cik)), today)
        store.save(symbol, filing)
        if filing is None:
            print(f"{symbol:<6} no dilution filing in the last {WINDOW.days} days")
        else:
            age = (today - filing.filed_on).days
            print(
                f"{symbol:<6} {filing.form:<8} filed {filing.filed_on} ({age}d ago)  {filing.url}")
        time.sleep(REQUEST_PAUSE_SECONDS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
