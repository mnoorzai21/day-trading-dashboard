"""Tests for parsing Schwab Level 2 book messages."""

from datetime import UTC, datetime
from decimal import Decimal

from app.brokers.models import OrderBook
from app.brokers.schwab.book import BookFocus, BookPicker, parse_book

# Top of the AAPL NASDAQ_BOOK captured on Dec 10, 2026 (sequence numbers omitted).
AAPL = {
    "key": "AAPL",
    "BOOK_TIME": 1796935804607,
    "BIDS": [
        {
            "BID_PRICE": 341.89,
            "TOTAL_VOLUME": 401,
            "NUM_BIDS": 3,
            "BIDS": [
                {"EXCHANGE": "NSDQ", "BID_VOLUME": 281},
                {"EXCHANGE": "arcx", "BID_VOLUME": 80},
                {"EXCHANGE": "iexg", "BID_VOLUME": 40},
            ],
        },
        {
            "BID_PRICE": 341.86,
            "TOTAL_VOLUME": 40,
            "NUM_BIDS": 1,
            "BIDS": [{"EXCHANGE": "edga", "BID_VOLUME": 40}],
        },
    ],
    "ASKS": [
        {
            "ASK_PRICE": 341.93,
            "TOTAL_VOLUME": 40,
            "NUM_ASKS": 1,
            "ASKS": [{"EXCHANGE": "edgx", "ASK_VOLUME": 40}],
        },
        {
            "ASK_PRICE": 341.92,
            "TOTAL_VOLUME": 40,
            "NUM_ASKS": 1,
            "ASKS": [{"EXCHANGE": "NSDQ", "ASK_VOLUME": 40}],
        },
    ],
}


def test_parses_symbol_book_and_time() -> None:
    book = parse_book("NASDAQ_BOOK", AAPL)

    assert book.symbol == "AAPL"
    assert book.book == "NASDAQ"
    assert book.time == datetime.fromtimestamp(1796935804.607, tz=UTC)


def test_prices_are_exact_decimals() -> None:
    book = parse_book("NASDAQ_BOOK", AAPL)

    assert book.bids[0].price == Decimal("341.89")
    assert str(book.bids[0].price) == "341.89"


def test_levels_carry_size_and_uppercase_venues() -> None:
    top = parse_book("NASDAQ_BOOK", AAPL).bids[0]

    assert top.size == 401
    assert top.venues == ("NSDQ", "ARCX", "IEXG")


def test_best_prices_come_first_on_both_sides() -> None:
    # the asks above are deliberately out of order
    book = parse_book("NASDAQ_BOOK", AAPL)

    assert [level.price for level in book.bids] == [
        Decimal("341.89"), Decimal("341.86")]
    assert [level.price for level in book.asks] == [
        Decimal("341.92"), Decimal("341.93")]
    assert book.best_bid == Decimal("341.89")
    assert book.best_ask == Decimal("341.92")


def test_a_missing_side_is_empty() -> None:
    book = parse_book("NYSE_BOOK", {"key": "SPY", "BOOK_TIME": 1796935805639})

    assert book.book == "NYSE"
    assert book.bids == ()
    assert book.asks == ()
    assert book.best_bid is None
    assert book.best_ask is None


def _book(service: str, symbol: str, *, empty: bool = False) -> OrderBook:
    entry = {"key": symbol, "BOOK_TIME": 1796935804607}
    if not empty:
        entry["BIDS"] = AAPL["BIDS"]
    return parse_book(service, entry)


def test_focus_normalizes_and_clears() -> None:
    focus = BookFocus()
    assert focus.symbol is None

    focus.set(" tsla ")
    assert focus.symbol == "TSLA"

    focus.set(None)
    assert focus.symbol is None


def test_picker_uses_nasdaq_for_nasdaq_listed_symbols() -> None:
    picker = BookPicker()

    assert picker.accept(_book("NASDAQ_BOOK", "AAPL"))
    assert picker.accept(_book("NASDAQ_BOOK", "AAPL"))  # NYSE never sends AAPL


def test_picker_switches_to_nyse_once_it_has_data() -> None:
    picker = BookPicker()

    assert picker.accept(_book("NASDAQ_BOOK", "SPY")
                         )  # shown until NYSE speaks
    assert picker.accept(_book("NYSE_BOOK", "SPY"))
    assert not picker.accept(_book("NASDAQ_BOOK", "SPY")
                             )  # NYSE wins from now on


def test_picker_ignores_an_empty_nyse_book() -> None:
    picker = BookPicker()

    assert not picker.accept(_book("NYSE_BOOK", "AAPL", empty=True))
    assert picker.accept(_book("NASDAQ_BOOK", "AAPL"))


def test_picker_remembers_each_symbol_separately() -> None:
    picker = BookPicker()
    picker.accept(_book("NYSE_BOOK", "SPY"))

    assert picker.accept(_book("NASDAQ_BOOK", "TSLA"))
    assert not picker.accept(_book("NASDAQ_BOOK", "SPY"))
