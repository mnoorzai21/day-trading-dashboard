"""The editable watchlist: which symbols it holds, and keeping the live feed in step."""

import asyncio
import re
from collections.abc import Sequence
from typing import Protocol

from app.config import Settings
from app.storage.watchlist import WatchlistStore

MAX_SYMBOLS = 50
# Stocks and ETFs ("AAPL", "BRK.B"), and indexes with a leading "$" ("$VIX")
_SYMBOL = re.compile(r"^\$?[A-Z][A-Z0-9./-]{0,11}$")


class WatchlistError(ValueError):
    """A change that can't be made, with a message for the user."""


class UnknownSymbolError(WatchlistError):
    """The broker has no quote for this symbol."""


class LiveControl(Protocol):
    """The part of the live service the watchlist needs."""

    async def quote_exists(self, symbol: str) -> bool | None: ...

    async def set_symbols(self, symbols: Sequence[str]) -> None: ...


def normalize(raw: str) -> str:
    """Uppercase a symbol and check it looks like one."""
    symbol = raw.strip().upper()
    if not _SYMBOL.match(symbol):
        raise WatchlistError(f"Not a valid symbol: {raw.strip()!r}")
    return symbol


def stream_symbols(watchlist: Sequence[str], market_context: Sequence[str]) -> list[str]:
    """What the live feed streams: the watchlist, then the market context, without duplicates."""
    return list(dict.fromkeys([*watchlist, *market_context]))


class Watchlist:
    """Adds and removes symbols, saves them, and tells the live feed what to stream.

    Without a store (tests that skip the database) it reads the WATCHLIST setting and can't be
    edited, which is how the app worked before the watchlist was editable.
    """

    def __init__(self, store: WatchlistStore | None, live: LiveControl) -> None:
        self._store = store
        self._live = live
        self._lock = asyncio.Lock()  # one change at a time

    def attach(self, store: WatchlistStore) -> None:
        """Start saving to this store. Call it only after migrations created its tables."""
        self._store = store

    def symbols(self, settings: Settings) -> list[str]:
        """The watchlist in order, filled from the WATCHLIST setting the first time."""
        if self._store is None:
            return settings.watchlist_symbols
        return self._store.load(settings.watchlist_symbols)

    async def add(self, raw: str, settings: Settings) -> list[str]:
        """Add a symbol at the end and start streaming it. Adding one that's there is a no-op."""
        symbol = normalize(raw)
        store = self._require_store()
        async with self._lock:
            current = self.symbols(settings)
            if symbol in current:
                return current
            if len(current) >= MAX_SYMBOLS:
                raise WatchlistError(
                    f"The watchlist is full ({MAX_SYMBOLS} symbols)")
            # None = the feed isn't running to ask, so the symbol is trusted for now
            if await self._live.quote_exists(symbol) is False:
                raise UnknownSymbolError(f"Unknown symbol: {symbol}")
            store.add(symbol)
            return await self._sync(settings)

    async def remove(self, raw: str, settings: Settings) -> list[str]:
        """Remove a symbol and stop streaming it (unless it's in the market context bar)."""
        symbol = normalize(raw)
        store = self._require_store()
        async with self._lock:
            # fills the table first, if this is the very first change
            self.symbols(settings)
            store.remove(symbol)
            return await self._sync(settings)

    async def _sync(self, settings: Settings) -> list[str]:
        symbols = self.symbols(settings)
        await self._live.set_symbols(stream_symbols(symbols, settings.market_context_symbols))
        return symbols

    def _require_store(self) -> WatchlistStore:
        if self._store is None:
            raise WatchlistError(
                "The watchlist can't be edited without a database")
        return self._store
