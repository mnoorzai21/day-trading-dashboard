from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.storage.companies import Company, CompanyStore
from app.storage.migrate import migrate
from app.universe.countries import (
    SEC_TICKERS_URL,
    CountryResolver,
    country_for,
    country_from_submissions,
    parse_ticker_map,
)

TICKERS = {
    "0": {"cik_str": 1111, "ticker": "NWGL", "title": "New Global Ltd"},
    "1": {"cik_str": 2222, "ticker": "PPCB", "title": "Propanc Biopharma"},
    "2": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    "3": {"cik_str": 3333, "ticker": "FAIL", "title": "Unreachable Corp"},
}


def _submissions(code: str, name: str) -> dict[str, Any]:
    return {"addresses": {"business": {"stateOrCountry": code, "stateOrCountryDescription": name}}}


SUBMISSIONS = {
    "0000001111": _submissions("F4", "CHINA"),
    "0000002222": _submissions("C3", "AUSTRALIA"),
}


@pytest.mark.parametrize(
    ("code", "name", "expected"),
    [
        ("CA", "CA", ("US", "United States")),  # a US state
        ("F4", "CHINA", ("CN", "China")),
        ("A6", "ONTARIO, CANADA", ("CA", "Canada")),
        ("C1", "ARGENTINA", (None, "Argentina")),  # no badge, still named
        ("XX", "UNKNOWN", (None, None)),
        (None, None, (None, None)),
    ],
)
def test_country_for(code: str | None, name: str | None, expected: tuple[str | None, str | None]) -> None:
    assert country_for(code, name) == expected


def test_mailing_address_is_the_fallback() -> None:
    body = {"addresses": {"business": {}, "mailing": {
        "stateOrCountry": "L3", "stateOrCountryDescription": "ISRAEL"}}}
    assert country_from_submissions(body) == ("IL", "Israel")


def test_ticker_map_pads_ciks_to_ten_digits() -> None:
    assert parse_ticker_map(TICKERS)["AAPL"] == "0000320193"


@pytest.fixture
def store(tmp_path: Path) -> CompanyStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return CompanyStore(db_file)


def _fetcher(requested: list[str]) -> Callable[[str], dict[str, Any]]:
    def fetch(url: str) -> dict[str, Any]:
        requested.append(url)
        if url == SEC_TICKERS_URL:
            return TICKERS
        cik = url.split("CIK")[1].removesuffix(".json")
        if cik not in SUBMISSIONS:
            raise RuntimeError("SEC request failed: HTTP 404")
        return SUBMISSIONS[cik]

    return fetch


def test_resolve_looks_up_only_new_symbols_and_saves_them(store: CompanyStore) -> None:
    store.save(Company("AAPL", "0000320193", "US", "United States"))
    requested: list[str] = []
    resolver = CountryResolver(store, fetch=_fetcher(
        requested), pause=lambda _s: None)

    count = resolver.resolve(["NWGL", "AAPL", "NOPE", "PPCB"])

    assert count == 2  # AAPL is known; NOPE isn't listed by the SEC, so it costs no request
    assert requested[0] == SEC_TICKERS_URL
    assert len(requested) == 3  # the ticker list + NWGL + PPCB
    companies = store.all()
    assert companies["NWGL"] == Company("NWGL", "0000001111", "CN", "China")
    assert companies["PPCB"] == Company(
        "PPCB", "0000002222", "AU", "Australia")


def test_resolve_respects_the_limit_and_retries_failures_later(store: CompanyStore) -> None:
    resolver = CountryResolver(
        store, fetch=_fetcher([]), pause=lambda _s: None)

    assert resolver.resolve(["FAIL", "NWGL", "PPCB"], limit=2) == 2

    # FAIL wasn't saved, so it's tried again next time
    assert set(store.all()) == {"NWGL"}


def test_newer_edgar_records_keep_the_country_in_other_fields() -> None:
    body = {
        "addresses": {
            "business": {
                "stateOrCountry": None,
                "stateOrCountryDescription": None,
                "isForeignLocation": 1,
                "country": "China",
                "countryCode": "F4",
            }
        }
    }
    assert country_from_submissions(body) == ("CN", "China")


def test_an_unknown_country_is_retried_after_a_week(store: CompanyStore) -> None:
    now = datetime(2026, 12, 15, 22, 0, tzinfo=UTC)
    store.save(Company("OLD", "0000000001", None, None),
               now=now - timedelta(days=8))
    store.save(Company("NEW", "0000000002", None, None),
               now=now - timedelta(days=1))
    store.save(Company("KNOWN", "0000000003", "CN", "China"),
               now=now - timedelta(days=30))

    # OLD gets looked up again
    assert store.symbols(now=now) == {"NEW", "KNOWN"}


def test_force_looks_up_saved_symbols_again(store: CompanyStore) -> None:
    # saved as unknown by an older bug
    store.save(Company("NWGL", "0000001111", None, None))
    resolver = CountryResolver(
        store, fetch=_fetcher([]), pause=lambda _s: None)

    assert resolver.resolve(["NWGL"], force=True) == 1
    assert store.all()["NWGL"].country == "China"
