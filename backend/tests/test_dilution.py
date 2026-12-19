from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.alerts.center import AlertCenter
from app.api.scanner import _row_out
from app.news.models import NewsItem
from app.scanner.engine import ScanRow
from app.storage.filings import DilutionFiling, FilingStore
from app.storage.migrate import migrate
from app.universe.filings import DILUTION_FORMS, FilingsWatcher, dilution_filing

TODAY = date(2026, 12, 19)
NOW = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)
CIK = "0001234567"


def _submissions(*filings: tuple[str, str]) -> dict[str, Any]:
    """A submissions file with (form, filing date) pairs, newest first like EDGAR's."""
    return {
        "filings": {
            "recent": {
                "form": [form for form, _ in filings],
                "filingDate": [day for _, day in filings],
                "accessionNumber": [f"0001234567-26-{i:06d}" for i in range(len(filings))],
                "primaryDocument": [f"doc{i}.htm" for i in range(len(filings))],
            }
        }
    }


def test_knows_which_forms_mean_dilution() -> None:
    for form in ("S-1", "S-1/A", "S-3", "S-3ASR", "S-1MEF", "F-1", "F-3/A", "424B5", "424B3"):
        assert DILUTION_FORMS.match(form), form
    for form in ("10-Q", "8-K", "S-8", "4", "SC 13G", "424A", "DEF 14A"):
        assert not DILUTION_FORMS.match(form), form


def test_finds_the_newest_dilution_filing_in_the_window() -> None:
    body = _submissions(
        ("8-K", "2026-12-18"),
        ("424B5", "2026-12-10"),
        ("S-3", "2026-11-20"),
        ("10-Q", "2026-11-10"),
    )

    filing = dilution_filing("SER", CIK, body, TODAY)

    assert filing == DilutionFiling(
        "SER",
        "424B5",
        date(2026, 12, 10),
        "https://www.sec.gov/Archives/edgar/data/1234567/000123456726000001/doc1.htm",
    )


def test_ignores_old_or_unrelated_filings() -> None:
    assert dilution_filing("SER", CIK, _submissions(
        ("S-3", "2026-08-01")), TODAY) is None
    assert dilution_filing("SER", CIK, _submissions(
        ("10-K", "2026-12-01")), TODAY) is None
    assert dilution_filing("SER", CIK, {}, TODAY) is None


@pytest.fixture
def store(tmp_path: Path) -> FilingStore:
    db_file = tmp_path / "test.sqlite3"
    migrate(db_file)
    return FilingStore(db_file)


class FakeSec:
    def __init__(self) -> None:
        self.requests: list[str] = []

    def __call__(self, url: str) -> dict[str, Any]:
        self.requests.append(url)
        return _submissions(("S-3", "2026-12-07")) if "0000000001" in url else _submissions()


def test_checks_each_symbol_once_until_it_is_due_again(store: FilingStore) -> None:
    sec = FakeSec()
    clock = [NOW]
    watcher = FilingsWatcher(
        store, fetch=sec, pause=lambda _: None, clock=lambda: clock[0])
    ciks = {"BDRX": "0000000001", "NVDA": "0000000002"}

    assert watcher.refresh(ciks) == 2
    # both checked just now, the one with none included
    assert watcher.refresh(ciks) == 0
    clock[0] = NOW + timedelta(hours=7)
    assert watcher.refresh(ciks) == 2  # due again: a new filing could be out

    assert set(watcher.recent()) == {"BDRX"}
    assert watcher.recent()["BDRX"].form == "S-3"


def test_checks_at_most_the_limit(store: FilingStore) -> None:
    watcher = FilingsWatcher(store, fetch=FakeSec(),
                             pause=lambda _: None, clock=lambda: NOW)
    ciks = {f"T{i}": f"{i:010d}" for i in range(15)}

    assert watcher.refresh(ciks, limit=10) == 10


def _row() -> ScanRow:
    return ScanRow(
        symbol="BDRX",
        last=Decimal("2.39"),
        change_pct=Decimal("143.46"),
        volume=16_100_000,
        rvol=Decimal("212.55"),
        change_5m_pct=Decimal("6.11"),
        news_at=NOW - timedelta(minutes=20),
        fresh_news=True,
    )


FILING = DilutionFiling("BDRX", "S-3", date(2026, 12, 7),
                        "https://www.sec.gov/x")


def test_alerts_mention_a_recent_dilution_filing() -> None:
    center = AlertCenter()
    center.update(NOW - timedelta(minutes=1), [], [], {})
    news = {"BDRX": NewsItem(1, "Biodexa Provides Update", "benzinga", None,
                             NOW - timedelta(minutes=20), ("BDRX",))}

    [alert] = center.update(NOW, [_row()], [], news, dilution={"BDRX": FILING})

    assert alert.body.endswith("🔻 S-3 filed 12d ago")


def test_scanner_rows_carry_the_filing() -> None:
    scanner = SimpleNamespace(
        companies={}, headlines={}, dilution={"BDRX": FILING})

    out = _row_out(scanner, _row())  # type: ignore[arg-type]

    assert (out.dilution_form, out.dilution_filed, out.dilution_url) == (
        "S-3",
        date(2026, 12, 7),
        "https://www.sec.gov/x",
    )
