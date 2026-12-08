from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.brokers import (
    Account,
    Bar,
    Order,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Quote,
    Timeframe,
    TradingSession,
)

NOW = datetime(2026, 12, 8, 14, 30, tzinfo=UTC)


# Quotes and timestamps
def test_quote_normalizes_symbol_and_computes_spread():
    quote = Quote(symbol=" aapl ", bid="10.00", ask="10.05", timestamp=NOW)
    assert quote.symbol == "AAPL"
    assert quote.spread == Decimal("0.05")


def test_quote_spread_is_none_without_bid_and_ask():
    assert Quote(symbol="AAPL", last="10", timestamp=NOW).spread is None


def test_timestamps_are_converted_to_utc():
    eastern = timezone(timedelta(hours=-5))
    quote = Quote(symbol="AAPL", timestamp=datetime(
        2026, 12, 8, 9, 30, tzinfo=eastern))
    assert quote.timestamp == NOW
    assert quote.timestamp.tzinfo == UTC


def test_timestamps_without_time_zone_are_rejected():
    with pytest.raises(ValidationError):
        Quote(symbol="AAPL", timestamp=datetime(2026, 12, 8, 9, 30))


def test_negative_prices_are_rejected():
    with pytest.raises(ValidationError):
        Quote(symbol="AAPL", bid="-1", timestamp=NOW)


def test_models_are_immutable():
    quote = Quote(symbol="AAPL", last="10", timestamp=NOW)
    with pytest.raises(ValidationError):
        quote.last = Decimal(11)


# Bars
def test_bar_rejects_impossible_high_low():
    with pytest.raises(ValidationError):
        Bar(
            symbol="AAPL",
            timeframe=Timeframe.MINUTE_1,
            start=NOW,
            open="10",
            high="9",
            low="8",
            close="9.5",
            volume=100,
        )


# Orders
def test_limit_order_requires_limit_price():
    with pytest.raises(ValidationError):
        OrderRequest(symbol="AAPL", side=OrderSide.BUY,
                     quantity=10, order_type=OrderType.LIMIT)


def test_market_order_cannot_have_limit_price():
    with pytest.raises(ValidationError):
        OrderRequest(
            symbol="AAPL",
            side=OrderSide.BUY,
            quantity=10,
            order_type=OrderType.MARKET,
            limit_price="10",
        )


def test_stop_limit_order_with_both_prices_is_valid():
    order = OrderRequest(
        symbol="AAPL",
        side=OrderSide.SELL,
        quantity=10,
        order_type=OrderType.STOP_LIMIT,
        stop_price="9.80",
        limit_price="9.75",
    )
    assert order.stop_price == Decimal("9.80")


def test_extended_hours_orders_must_be_limit_orders():
    with pytest.raises(ValidationError):
        OrderRequest(
            symbol="AAPL",
            side=OrderSide.BUY,
            quantity=10,
            order_type=OrderType.MARKET,
            session=TradingSession.EXTENDED,
        )

    order = OrderRequest(
        symbol="AAPL",
        side=OrderSide.BUY,
        quantity=10,
        order_type=OrderType.LIMIT,
        limit_price="10.50",
        session=TradingSession.EXTENDED,
    )
    assert order.session is TradingSession.EXTENDED


@pytest.mark.parametrize("quantity", [0, -5])
def test_order_quantity_must_be_positive(quantity):
    with pytest.raises(ValidationError):
        OrderRequest(
            symbol="AAPL", side=OrderSide.BUY, quantity=quantity, order_type=OrderType.MARKET
        )


def test_order_fill_cannot_exceed_quantity():
    request = OrderRequest(
        symbol="AAPL", side=OrderSide.BUY, quantity=10, order_type=OrderType.MARKET
    )
    with pytest.raises(ValidationError):
        Order(
            id="1",
            request=request,
            status=OrderStatus.FILLED,
            filled_quantity=11,
            submitted_at=NOW,
        )


# Positions and account
def test_negative_quantity_is_a_short_position():
    assert Position(symbol="AAPL", quantity=-100, average_price="10").is_short


def test_account_id_is_hidden_when_printed():
    account = Account(account_id="12345678", cash="1000",
                      buying_power="4000", equity="1000")
    assert "12345678" not in repr(account)
