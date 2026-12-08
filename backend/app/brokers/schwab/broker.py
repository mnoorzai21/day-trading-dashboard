"""Schwab implementation of the BrokerAdapter interface (market data for now)."""

from collections.abc import AsyncIterator, Callable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.brokers.base import BrokerAdapter, BrokerError
from app.brokers.models import Account, Bar, Order, OrderRequest, Position, Quote, Timeframe
from app.brokers.schwab.auth import load_client

# schwab-py method for each timeframe we support
_HISTORY_METHODS = {
    Timeframe.MINUTE_1: "get_price_history_every_minute",
    Timeframe.MINUTE_5: "get_price_history_every_five_minutes",
    Timeframe.MINUTE_15: "get_price_history_every_fifteen_minutes",
    Timeframe.DAY_1: "get_price_history_every_day",
}


def _decimal(value: Any) -> Decimal | None:
    """Convert a JSON number to Decimal without float rounding errors."""
    return None if value is None else Decimal(str(value))


def _from_millis(value: Any) -> datetime:
    """Schwab sends times as milliseconds since 1970 (UTC)."""
    return datetime.fromtimestamp(value / 1000, UTC)


def parse_quotes(payload: dict[str, Any], now: datetime) -> dict[str, Quote]:
    """Turn Schwab's quotes JSON into our Quote models, keyed by symbol."""
    quotes: dict[str, Quote] = {}
    for symbol, entry in payload.items():
        data = entry.get("quote") if isinstance(entry, dict) else None
        if not data:
            continue  # skips the "errors" entry and symbols without quote data
        quote_time = data.get("quoteTime")
        quote = Quote(
            symbol=symbol,
            bid=_decimal(data.get("bidPrice")),
            ask=_decimal(data.get("askPrice")),
            last=_decimal(data.get("lastPrice")),
            volume=int(data.get("totalVolume") or 0),
            timestamp=_from_millis(quote_time) if quote_time else now,
        )
        quotes[quote.symbol] = quote
    return quotes


def parse_candles(symbol: str, timeframe: Timeframe, payload: dict[str, Any]) -> list[Bar]:
    """Turn Schwab's price history JSON into our Bar models, oldest first."""
    return [
        Bar(
            symbol=symbol,
            timeframe=timeframe,
            start=_from_millis(candle["datetime"]),
            open=_decimal(candle["open"]),
            high=_decimal(candle["high"]),
            low=_decimal(candle["low"]),
            close=_decimal(candle["close"]),
            volume=int(candle.get("volume") or 0),
        )
        for candle in payload.get("candles", [])
    ]


class SchwabBroker(BrokerAdapter):
    """Market data from the Schwab Trader API. Streaming and orders come in later PRs."""

    name = "schwab"

    def __init__(self, client_factory: Callable[[], Any] = load_client) -> None:
        self._client_factory = client_factory
        self._client: Any = None

    @property
    def client(self) -> Any:
        if self._client is None:
            raise BrokerError("schwab: not connected; call connect() first")
        return self._client

    async def connect(self) -> None:
        if self._client is None:
            self._client = self._client_factory()

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close_async_session()
            self._client = None

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]:
        keys = [symbol.strip().upper() for symbol in symbols]
        response = await self.client.get_quotes(keys)
        payload = self._json(response, "quotes")
        return parse_quotes(payload, now=datetime.now(UTC))

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        method_name = _HISTORY_METHODS.get(timeframe)
        if method_name is None:
            raise BrokerError(f"schwab: {timeframe} history is not supported")
        key = symbol.strip().upper()
        fetch = getattr(self.client, method_name)
        response = await fetch(
            key, start_datetime=start, end_datetime=end, need_extended_hours_data=True
        )
        payload = self._json(response, f"history for {key}")
        return parse_candles(key, timeframe, payload)

    @staticmethod
    def _json(response: Any, what: str) -> dict[str, Any]:
        if response.status_code != 200:
            raise BrokerError(
                f"schwab: {what} request failed with HTTP {response.status_code}")
        return response.json()

    # Coming in later PRs
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        raise NotImplementedError("Schwab streaming arrives in PR 9")

    async def place_order(self, request: OrderRequest) -> Order:
        raise NotImplementedError("Schwab orders arrive in Phase 6")

    async def cancel_order(self, order_id: str) -> None:
        raise NotImplementedError("Schwab orders arrive in Phase 6")

    async def get_positions(self) -> list[Position]:
        raise NotImplementedError("Schwab account data arrives in Phase 6")

    async def get_account(self) -> Account:
        raise NotImplementedError("Schwab account data arrives in Phase 6")
