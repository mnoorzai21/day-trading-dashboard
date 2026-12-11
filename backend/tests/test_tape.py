"""Tests for building Time & Sales from Level 1 quotes."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.brokers.models import Quote
from app.market.tape import TapeBuilder, classify

T0 = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


def quote(
    volume: int,
    last: str | None = "348.50",
    bid: str = "348.40",
    ask: str = "348.60",
    symbol: str = "TSLA",
    seconds: int = 0,
) -> Quote:
    return Quote(
        symbol=symbol,
        bid=Decimal(bid),
        ask=Decimal(ask),
        last=Decimal(last) if last is not None else None,
        volume=volume,
        timestamp=T0 + timedelta(seconds=seconds),
    )


def test_the_first_quote_is_only_a_baseline() -> None:
    assert TapeBuilder().update(quote(1_000)) is None


def test_a_volume_increase_is_a_trade() -> None:
    tape = TapeBuilder()
    tape.update(quote(1_000))

    trade = tape.update(quote(1_300, last="348.55", seconds=1))

    assert trade is not None
    assert trade.size == 300
    assert trade.price == Decimal("348.55")
    assert trade.time == T0 + timedelta(seconds=1)


def test_no_volume_change_means_no_trade() -> None:
    tape = TapeBuilder()
    tape.update(quote(1_000))

    assert tape.update(quote(1_000, bid="348.45")) is None


def test_a_volume_reset_on_a_new_day_is_not_a_trade() -> None:
    tape = TapeBuilder()
    tape.update(quote(5_000_000))

    assert tape.update(quote(200)) is None


def test_a_missing_last_price_is_not_a_trade() -> None:
    tape = TapeBuilder()
    tape.update(quote(1_000))

    assert tape.update(quote(1_100, last=None)) is None


def test_side_is_judged_against_the_quote_before_the_trade() -> None:
    tape = TapeBuilder()
    tape.update(quote(1_000, bid="348.40", ask="348.60"))

    # The trade lifted the old ask (348.60); the new quote already shows a higher ask.
    trade = tape.update(
        quote(1_200, last="348.60", bid="348.55", ask="348.70"))

    assert trade is not None
    assert trade.side == "buy"


def test_symbols_are_tracked_separately() -> None:
    tape = TapeBuilder()
    tape.update(quote(1_000, symbol="TSLA"))

    assert tape.update(quote(2_000, symbol="AAPL")
                       ) is None  # AAPL's own baseline
    assert tape.update(quote(1_050, symbol="TSLA")) is not None


def test_classify() -> None:
    bid, ask = Decimal("10.00"), Decimal("10.02")

    assert classify(Decimal("10.02"), bid, ask) == "buy"
    assert classify(Decimal("10.03"), bid, ask) == "buy"
    assert classify(Decimal("10.00"), bid, ask) == "sell"
    assert classify(Decimal("9.99"), bid, ask) == "sell"
    assert classify(Decimal("10.01"), bid, ask) == "mid"
    assert classify(Decimal("10.01"), None, None) == "mid"
