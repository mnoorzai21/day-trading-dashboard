from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime

import pytest

from app.brokers import (
    Account,
    Bar,
    BrokerAdapter,
    BrokerError,
    Order,
    OrderRequest,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Quote,
    Timeframe,
)

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 12, 8, 14, 30, tzinfo=UTC)


class FakeBroker(BrokerAdapter):
    """In-memory broker used to test the interface contract."""

    name = "fake"

    def __init__(self) -> None:
        self.connected = False
        self.orders: dict[str, Order] = {}

    async def connect(self) -> None:
        self.connected = True

    async def close(self) -> None:
        self.connected = False

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]:
        known = {
            "AAPL": Quote(symbol="AAPL", bid="10.00", ask="10.02", last="10.01", timestamp=NOW)
        }
        return {s: known[s] for s in symbols if s in known}

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        return []

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        for i, symbol in enumerate(symbols):
            yield Quote(symbol=symbol, last=str(10 + i), timestamp=NOW)

    async def place_order(self, request: OrderRequest) -> Order:
        order = Order(
            id=str(len(self.orders) + 1),
            request=request,
            status=OrderStatus.WORKING,
            submitted_at=NOW,
        )
        self.orders[order.id] = order
        return order

    async def cancel_order(self, order_id: str) -> None:
        if order_id not in self.orders:
            raise BrokerError(f"unknown order {order_id}")
        self.orders[order_id] = self.orders[order_id].model_copy(
            update={"status": OrderStatus.CANCELED}
        )

    async def get_positions(self) -> list[Position]:
        return []

    async def get_account(self) -> Account:
        return Account(account_id="TEST123", cash="1000", buying_power="4000", equity="1000")


async def test_adapter_missing_methods_cannot_be_created():
    class Incomplete(BrokerAdapter):
        name = "incomplete"

    with pytest.raises(TypeError):
        Incomplete()


async def test_context_manager_connects_and_closes():
    broker = FakeBroker()
    async with broker:
        assert broker.connected
    assert not broker.connected


async def test_get_quote_normalizes_symbol():
    quote = await FakeBroker().get_quote(" aapl ")
    assert quote.symbol == "AAPL"


async def test_get_quote_raises_broker_error_for_unknown_symbol():
    with pytest.raises(BrokerError, match="ZZZZ"):
        await FakeBroker().get_quote("zzzz")


async def test_stream_quotes_yields_live_quotes():
    quotes = [q async for q in FakeBroker().stream_quotes(["AAPL", "MSFT"])]
    assert [q.symbol for q in quotes] == ["AAPL", "MSFT"]


async def test_place_and_cancel_order():
    broker = FakeBroker()
    request = OrderRequest(
        symbol="AAPL",
        side=OrderSide.BUY,
        quantity=10,
        order_type=OrderType.LIMIT,
        limit_price="10.00",
    )
    order = await broker.place_order(request)
    assert order.status is OrderStatus.WORKING

    await broker.cancel_order(order.id)
    assert broker.orders[order.id].status is OrderStatus.CANCELED


async def test_cancel_unknown_order_raises_broker_error():
    with pytest.raises(BrokerError):
        await FakeBroker().cancel_order("999")
