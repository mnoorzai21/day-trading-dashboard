"""The interface every broker adapter implements."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from types import TracebackType
from typing import Self

from app.brokers.models import Account, Bar, Order, OrderRequest, Position, Quote, Timeframe


class BrokerError(Exception):
    """Raised when a broker call fails or returns unexpected data."""


class BrokerAdapter(ABC):
    """Common interface for Schwab, Alpaca, Interactive Brokers, and Webull.

    The rest of the app talks only to this interface, never to a broker SDK directly,
    so brokers can be swapped without changing the scanner, charts, or risk engine.
    """

    name: str

    # Connection
    @abstractmethod
    async def connect(self) -> None:
        """Authenticate and open any connections."""

    @abstractmethod
    async def close(self) -> None:
        """Close connections and release resources."""

    # Market data
    @abstractmethod
    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]:
        """Return the latest quote for each symbol, keyed by uppercase symbol."""

    @abstractmethod
    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        """Return historical bars between start and end, oldest first."""

    @abstractmethod
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        """Yield live quotes for the given symbols until cancelled."""

    # Trading
    @abstractmethod
    async def place_order(self, request: OrderRequest) -> Order:
        """Submit an order and return it as the broker accepted it."""

    @abstractmethod
    async def cancel_order(self, order_id: str) -> None:
        """Cancel a working order."""

    @abstractmethod
    async def get_positions(self) -> list[Position]:
        """Return all open positions."""

    @abstractmethod
    async def get_account(self) -> Account:
        """Return account balances."""

    # Shared helpers
    async def get_quote(self, symbol: str) -> Quote:
        """Return the latest quote for one symbol."""
        key = symbol.strip().upper()
        quotes = await self.get_quotes([key])
        try:
            return quotes[key]
        except KeyError:
            raise BrokerError(
                f"{self.name}: no quote returned for {key}") from None

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()
