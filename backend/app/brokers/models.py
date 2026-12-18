"""Broker-independent data models shared by every adapter and the rest of the app."""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


def _to_utc(value: datetime) -> datetime:
    """Reject timestamps without a time zone and convert the rest to UTC."""
    if value.tzinfo is None:
        raise ValueError("timestamp must include a time zone")
    return value.astimezone(UTC)


# Reusable field types
Symbol = Annotated[
    str, StringConstraints(strip_whitespace=True,
                           to_upper=True, min_length=1, max_length=12)
]
Price = Annotated[Decimal, Field(ge=0)]
UtcDatetime = Annotated[datetime, AfterValidator(_to_utc)]


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"
    SELL_SHORT = "sell_short"
    BUY_TO_COVER = "buy_to_cover"


class OrderType(StrEnum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class TimeInForce(StrEnum):
    DAY = "day"
    GTC = "gtc"


class TradingSession(StrEnum):
    REGULAR = "regular"
    EXTENDED = "extended"  # pre-market, after-hours, overnight: limit orders only


class OrderStatus(StrEnum):
    PENDING = "pending"
    WORKING = "working"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    REJECTED = "rejected"


class Timeframe(StrEnum):
    MINUTE_1 = "1m"
    MINUTE_5 = "5m"
    MINUTE_15 = "15m"
    HOUR_1 = "1h"
    DAY_1 = "1d"


class BrokerModel(BaseModel):
    """Base for all models: immutable once created."""

    model_config = ConfigDict(frozen=True)


class Quote(BrokerModel):
    symbol: Symbol
    bid: Price | None = None
    ask: Price | None = None
    last: Price | None = None
    previous_close: Price | None = None
    volume: int = Field(default=0, ge=0)
    average_volume: int | None = Field(
        default=None, ge=0)  # 10-day average daily volume
    timestamp: UtcDatetime
    halted: bool = False  # trading halted (Schwab's security status)

    @property
    def spread(self) -> Decimal | None:
        if self.bid is None or self.ask is None:
            return None
        return self.ask - self.bid


class Bar(BrokerModel):
    symbol: Symbol
    timeframe: Timeframe
    start: UtcDatetime
    open: Price
    high: Price
    low: Price
    close: Price
    volume: int = Field(ge=0)

    @model_validator(mode="after")
    def _check_high_low(self) -> Self:
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close):
            raise ValueError("high and low must contain open and close")
        return self


class OrderRequest(BrokerModel):
    symbol: Symbol
    side: OrderSide
    quantity: int = Field(gt=0)
    order_type: OrderType
    limit_price: Price | None = None
    stop_price: Price | None = None
    time_in_force: TimeInForce = TimeInForce.DAY
    session: TradingSession = TradingSession.REGULAR

    @model_validator(mode="after")
    def _check_prices(self) -> Self:
        needs_limit = self.order_type in (
            OrderType.LIMIT, OrderType.STOP_LIMIT)
        needs_stop = self.order_type in (OrderType.STOP, OrderType.STOP_LIMIT)
        if needs_limit != (self.limit_price is not None):
            raise ValueError(
                "limit_price is required for limit orders and not allowed otherwise")
        if needs_stop != (self.stop_price is not None):
            raise ValueError(
                "stop_price is required for stop orders and not allowed otherwise")
        if self.session is TradingSession.EXTENDED and self.order_type is not OrderType.LIMIT:
            raise ValueError("extended-hours orders must be limit orders")
        return self


class Order(BrokerModel):
    id: str = Field(min_length=1)
    request: OrderRequest
    status: OrderStatus
    filled_quantity: int = Field(default=0, ge=0)
    average_fill_price: Price | None = None
    submitted_at: UtcDatetime

    @model_validator(mode="after")
    def _check_fill(self) -> Self:
        if self.filled_quantity > self.request.quantity:
            raise ValueError(
                "filled_quantity cannot exceed the order quantity")
        return self


class Position(BrokerModel):
    symbol: Symbol
    quantity: int  # negative = short
    average_price: Price

    @property
    def is_short(self) -> bool:
        return self.quantity < 0


class Account(BrokerModel):
    # hidden when printed or logged
    account_id: str = Field(min_length=1, repr=False)
    cash: Decimal
    buying_power: Decimal = Field(ge=0)
    equity: Decimal


class BookLevel(BrokerModel):
    """One price level of the order book: total size and who is quoting there."""

    price: Decimal
    size: int = Field(ge=0)  # shares
    # exchange or market-maker codes, e.g. ("NSDQ", "ARCX")
    venues: tuple[str, ...] = ()


class OrderBook(BrokerModel):
    """Level 2 snapshot for one symbol. Bids are best (highest) first, asks best (lowest) first."""

    symbol: str
    book: str  # which feed it came from: "NASDAQ" or "NYSE"
    time: datetime
    bids: tuple[BookLevel, ...] = ()
    asks: tuple[BookLevel, ...] = ()

    @property
    def best_bid(self) -> Decimal | None:
        return self.bids[0].price if self.bids else None

    @property
    def best_ask(self) -> Decimal | None:
        return self.asks[0].price if self.asks else None
