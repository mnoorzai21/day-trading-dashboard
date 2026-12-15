from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from string import ascii_uppercase

import pytest

from app.storage.migrate import migrate
from app.storage.tickers import TickerStore
from app.universe.refresh import MIN_TICKERS, NASDAQ_LISTED_URL, refresh
from app.universe.symbols import (
    Ticker,
    build_universe,
    parse_nasdaq_listed,
    parse_other_listed,
)

NASDAQ_HEADER = (
    "Symbol|Security Name|Market Category|Test Issue|Financial Status|Round Lot Size|ETF|NextShares"
)
OTHER_HEADER = (
    "ACT Symbol|Security Name|Exchange|CQS Symbol|ETF|Round Lot Size|Test Issue|NASDAQ Symbol"
)
FOOTER = "File Creation Time: 1215202600:01|||||||"

NASDAQ = f"""{NASDAQ_HEADER}
AAPL|Apple Inc. - Common Stock|Q|N|N|100|N|N
QQQ|Invesco QQQ Trust, Series 1|G|N|N|100|Y|N
ZXZZT|NASDAQ TEST STOCK|G|Y|N|100|N|N
ABCDW|ABCD Corp - Warrants|S|N|N|100|N|N
ABCDU|ABCD Corp - Units|S|N|N|100|N|N
{FOOTER}
"""

OTHER = f"""{OTHER_HEADER}
F|Ford Motor Company Common Stock|N|F|N|100|N|F
IMO|Imperial Oil Limited Common Stock|A|IMO|N|100|N|IMO
BRK.A|Berkshire Hathaway Inc. Class A|N|BRK.A|N|1|N|BRK=A
SPY|SPDR S&P 500 ETF Trust|P|SPY|Y|100|N|SPY
XYZ$A|XYZ Corp 5% Preferred Stock|N|XYZpA|N|100|N|XYZ-A
{FOOTER}
"""


def test_nasdaq_file_keeps_only_common_stock() -> None:
    # Drops the ETF, the test issue, the warrant and the unit
    assert parse_nasdaq_listed(NASDAQ) == [Ticker("AAPL", "Apple Inc. - Common Stock", "Nasdaq")]


def test_other_file_keeps_only_common_stock_and_names_the_exchange() -> None:
    # Drops the class share, the ETF and the preferred
    assert parse_other_listed(OTHER) == [
        Ticker("F", "Ford Motor Company Common Stock", "NYSE"),
        Ticker("IMO", "Imperial Oil Limited Common Stock", "NYSE American"),
    ]


def test_universe_merges_both_files_sorted() -> None:
    assert [t.symbol for t in build_universe(NASDAQ, OTHER)] == ["AAPL", "F", "IMO"]


@pytest.fixture
def store(tmp_path: Path) -> TickerStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return TickerStore(db_file)


def test_store_replaces_the_whole_list(store: TickerStore) -> None:
    assert store.count() == 0
    assert store.updated_at() is None

    store.replace_all([Ticker("OLD", "Old Co", "NYSE"), Ticker("AAPL", "Apple", "Nasdaq")])
    when = datetime(2026, 12, 15, 14, 0, tzinfo=UTC)
    store.replace_all([Ticker("F", "Ford", "NYSE"), Ticker("AAPL", "Apple", "Nasdaq")], now=when)

    assert store.symbols() == ["AAPL", "F"]
    assert store.count() == 2
    assert store.updated_at() == when


def _big_nasdaq_file(size: int) -> str:
    symbols = ["".join(letters) for letters in product(ascii_uppercase, repeat=3)][:size]
    rows = [f"{symbol}|{symbol} Inc. - Common Stock|S|N|N|100|N|N" for symbol in symbols]
    return "\n".join([NASDAQ_HEADER, *rows, FOOTER])


def test_refresh_saves_a_full_download(store: TickerStore) -> None:
    big = _big_nasdaq_file(MIN_TICKERS)

    count = refresh(store, fetch=lambda url: big if url == NASDAQ_LISTED_URL else OTHER)

    assert count == MIN_TICKERS + 2  # plus F and IMO from the other file
    assert store.count() == count


def test_refresh_keeps_the_old_list_when_the_download_looks_broken(store: TickerStore) -> None:
    store.replace_all([Ticker("AAPL", "Apple", "Nasdaq")])

    with pytest.raises(RuntimeError, match="kept the old list"):
        refresh(store, fetch=lambda url: NASDAQ if url == NASDAQ_LISTED_URL else OTHER)

    assert store.symbols() == ["AAPL"]
