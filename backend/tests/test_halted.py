from datetime import UTC, datetime
from decimal import Decimal

from app.brokers.models import Quote
from app.brokers.schwab.broker import _same_values, is_halted, merge_level_one, parse_quotes
from app.market.metrics import MetricsTracker

NOW = datetime(2026, 12, 18, 14, 37, tzinfo=UTC)  # 9:37 AM ET


def test_reads_schwab_security_status() -> None:
    assert is_halted("Halted")
    assert is_halted(" halted ")
    assert not is_halted("Normal")
    assert not is_halted("Closed")
    assert not is_halted(None)


def test_a_streamed_status_change_marks_the_quote_halted() -> None:
    state: dict[str, dict[str, object]] = {}
    merge_level_one(
        state, {"key": "BDRX", "LAST_PRICE": 2.39, "TOTAL_VOLUME": 780_900}, NOW)

    # At the halt, often only the status changes
    quote = merge_level_one(
        state, {"key": "BDRX", "SECURITY_STATUS": "Halted"}, NOW)

    assert quote is not None
    assert quote.halted
    assert quote.last == Decimal("2.39")  # the other values are kept


def test_a_status_only_change_is_not_dropped_as_a_repeat() -> None:
    trading = Quote(symbol="BDRX", last=Decimal(
        "2.39"), volume=780_900, timestamp=NOW)
    halted = trading.model_copy(update={"halted": True})

    assert not _same_values(trading, halted)
    assert _same_values(halted, halted)


def test_rest_quotes_carry_the_status() -> None:
    payload = {
        "BDRX": {"quote": {"lastPrice": 2.39, "closePrice": 0.98, "securityStatus": "Halted"}},
        "AAPL": {"quote": {"lastPrice": 337.67, "closePrice": 328.72, "securityStatus": "Normal"}},
    }

    quotes = parse_quotes(payload, NOW)

    assert quotes["BDRX"].halted
    assert not quotes["AAPL"].halted


def test_metrics_pass_the_halt_on() -> None:
    tracker = MetricsTracker("BDRX")
    quote = Quote(
        symbol="BDRX", last=Decimal("2.39"), previous_close=Decimal("0.98"),
        volume=780_900, timestamp=NOW, halted=True,
    )

    assert tracker.update(quote).halted
