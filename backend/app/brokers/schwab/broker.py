"""Schwab implementation of the BrokerAdapter interface: quotes, history, and streaming."""

import asyncio
import logging
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import aclosing, suppress
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

from schwab.streaming import StreamClient
from websockets.exceptions import ConnectionClosed

from app.brokers.base import BrokerAdapter, BrokerError
from app.brokers.models import (
    Account,
    Bar,
    Order,
    OrderBook,
    OrderRequest,
    Position,
    Quote,
    Timeframe,
)
from app.brokers.rate_limit import RateLimiter
from app.brokers.schwab.auth import load_client
from app.brokers.schwab.book import BookFocus, BookPicker, parse_book
from app.brokers.symbols import StreamSymbols
from app.config import get_settings

logger = logging.getLogger(__name__)

# schwab-py method for each timeframe we support
_HISTORY_METHODS = {
    Timeframe.MINUTE_1: "get_price_history_every_minute",
    Timeframe.MINUTE_5: "get_price_history_every_five_minutes",
    Timeframe.MINUTE_15: "get_price_history_every_fifteen_minutes",
    Timeframe.DAY_1: "get_price_history_every_day",
}

# Only the streaming fields we use (less data over the connection)
_Fields = StreamClient.LevelOneEquityFields
STREAM_FIELDS = [
    _Fields.SYMBOL,
    _Fields.BID_PRICE,
    _Fields.ASK_PRICE,
    _Fields.LAST_PRICE,
    _Fields.CLOSE_PRICE,
    _Fields.TOTAL_VOLUME,
    _Fields.QUOTE_TIME_MILLIS,
    _Fields.TRADE_TIME_MILLIS,
    _Fields.SECURITY_STATUS,  # "Normal", "Halted" or "Closed"
]

# Seconds to wait between reconnect attempts; give up after the last one
RECONNECT_DELAYS = (1, 2, 5, 10, 30)

# Schwab sends something (quotes or heartbeats) every few seconds. Nothing at all for this
# long means the connection is open but dead, so it's treated like a dropped one.
STALL_SECONDS = 60.0


class StreamStalled(ConnectionError):
    """The stream stayed open but sent nothing for STALL_SECONDS."""


# OSError covers StreamStalled
_CONNECTION_ERRORS = (OSError, ConnectionClosed)


def _decimal(value: Any) -> Decimal | None:
    """Convert a JSON number to Decimal without float rounding errors."""
    return None if value is None else Decimal(str(value))


def _from_millis(value: Any) -> datetime:
    """Schwab sends times as milliseconds since 1970 (UTC)."""
    return datetime.fromtimestamp(value / 1000, UTC)


def is_halted(status: Any) -> bool:
    """Schwab's security status is "Normal", "Halted" or "Closed"; only "Halted" is a halt."""
    return isinstance(status, str) and status.strip().lower() == "halted"


def parse_quotes(payload: dict[str, Any], now: datetime) -> dict[str, Quote]:
    """Turn Schwab's quotes JSON into our Quote models, keyed by symbol."""
    quotes: dict[str, Quote] = {}
    for symbol, entry in payload.items():
        data = entry.get("quote") if isinstance(entry, dict) else None
        if not data:
            continue  # skips the "errors" entry and symbols without quote data
        quote_time = data.get("quoteTime")
        fundamental = entry.get("fundamental") or {}
        average = fundamental.get("avg10DaysVolume")
        quote = Quote(
            symbol=symbol,
            bid=_decimal(data.get("bidPrice")),
            ask=_decimal(data.get("askPrice")),
            last=_decimal(data.get("lastPrice")),
            previous_close=_decimal(data.get("closePrice")),
            volume=int(data.get("totalVolume") or 0),
            average_volume=int(average) if average else None,
            timestamp=_from_millis(quote_time) if quote_time else now,
            halted=is_halted(data.get("securityStatus")),
        )
        quotes[quote.symbol] = quote
    return quotes


NEW_YORK = ZoneInfo("America/New_York")


def _daily_start(moment: datetime) -> datetime:
    """Pin a daily bar to midnight New York on its trading date.

    Schwab stamps a day that is still in progress at midnight New York time and a finished day at
    midnight Chicago time (one hour later). Without this, the finished bar would be stored as a
    second row next to the partial one instead of replacing it.
    """
    trading_date = moment.astimezone(NEW_YORK).date()
    return datetime.combine(trading_date, datetime.min.time(), tzinfo=NEW_YORK).astimezone(UTC)


def parse_candles(symbol: str, timeframe: Timeframe, payload: dict[str, Any]) -> list[Bar]:
    """Turn Schwab's price history JSON into our Bar models, oldest first."""
    bars = []
    for candle in payload.get("candles", []):
        start = _from_millis(candle["datetime"])
        if timeframe is Timeframe.DAY_1:
            start = _daily_start(start)
        bars.append(
            Bar(
                symbol=symbol,
                timeframe=timeframe,
                start=start,
                open=_decimal(candle["open"]),
                high=_decimal(candle["high"]),
                low=_decimal(candle["low"]),
                close=_decimal(candle["close"]),
                volume=int(candle.get("volume") or 0),
            )
        )
    return bars


def merge_level_one(
    state: dict[str, dict[str, Any]], entry: dict[str, Any], now: datetime
) -> Quote | None:
    """Merge one streaming update into the latest known values and return the full quote.

    Schwab only sends the fields that changed, so we remember the last value of each field.
    """
    symbol = entry.get("key") or entry.get("SYMBOL")
    if not symbol:
        return None
    latest = state.setdefault(symbol, {})
    latest.update(
        {field: value for field, value in entry.items() if value is not None})
    quote_time = latest.get(
        "QUOTE_TIME_MILLIS") or latest.get("TRADE_TIME_MILLIS")
    return Quote(
        symbol=symbol,
        bid=_decimal(latest.get("BID_PRICE")),
        ask=_decimal(latest.get("ASK_PRICE")),
        last=_decimal(latest.get("LAST_PRICE")),
        previous_close=_decimal(latest.get("CLOSE_PRICE")),
        volume=int(latest.get("TOTAL_VOLUME") or 0),
        timestamp=_from_millis(quote_time) if quote_time else now,
        halted=is_halted(latest.get("SECURITY_STATUS")),
    )


def _same_values(previous: Quote | None, current: Quote) -> bool:
    """True if nothing we display (bid, ask, last, volume, halted) changed.

    The halt flag counts: when a stock halts, often only its status changes.
    """
    return previous is not None and (
        (previous.bid, previous.ask, previous.last, previous.volume, previous.halted)
        == (current.bid, current.ask, current.last, current.volume, current.halted)
    )


@lru_cache
def shared_rate_limiter() -> RateLimiter:
    """One limiter for every Schwab REST call in this app (Schwab allows ~120 per minute)."""
    return RateLimiter(get_settings().schwab_requests_per_minute, period=60)


class SchwabBroker(BrokerAdapter):
    """Market data from the Schwab Trader API. Orders and account data come in later PRs."""

    name = "schwab"

    def __init__(
        self,
        client_factory: Callable[[], Any] = load_client,
        stream_factory: Callable[[Any], Any] = StreamClient,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rate_limiter: RateLimiter | None = None,
        stall_seconds: float = STALL_SECONDS,
    ) -> None:
        self._client_factory = client_factory
        self._stream_factory = stream_factory
        self._sleep = sleep
        self._limiter = rate_limiter or shared_rate_limiter()
        self._stall_seconds = stall_seconds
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
        await self._limiter.acquire()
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
        await self._limiter.acquire()
        response = await fetch(
            key, start_datetime=start, end_datetime=end, need_extended_hours_data=True
        )
        payload = self._json(response, f"history for {key}")
        return parse_candles(key, timeframe, payload)

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        """Yield live quotes as Schwab pushes them, reconnecting if the connection drops."""
        async with aclosing(self.stream_market(symbols)) as events:
            async for event in events:
                if isinstance(event, Quote):
                    yield event

    async def _next_message(self, stream: Any) -> None:
        """Wait for the next message, but not forever: silence means a dead connection."""
        try:
            await asyncio.wait_for(stream.handle_message(), timeout=self._stall_seconds)
        except TimeoutError as exc:
            raise StreamStalled(
                f"no data for {self._stall_seconds:.0f}s") from exc

    async def stream_market(
        self, symbols: Sequence[str], focus: BookFocus | None = None
    ) -> AsyncIterator[Quote | OrderBook]:
        """Yield live quotes, plus Level 2 books for `focus.symbol`, over ONE connection.

        Schwab allows a single streaming connection per account, so books share it with quotes.
        Only this loop changes subscriptions (between messages), so no two tasks ever use the
        connection at once. After a reconnect, quotes and the focused book are subscribed again.
        Pass a StreamSymbols to change the symbols while streaming (e.g. watchlist edits).
        A connection that goes silent for STALL_SECONDS is reconnected like a dropped one.
        """
        wanted = symbols if isinstance(
            symbols, StreamSymbols) else StreamSymbols(symbols)
        client = self.client  # fails fast if not connected
        state: dict[str, dict[str, Any]] = {}
        pending: deque[Quote | OrderBook] = deque()
        last_sent: dict[str, Quote] = {}
        picker = BookPicker()

        def on_level_one(message: dict[str, Any]) -> None:
            for entry in message.get("content", []):
                quote = merge_level_one(state, entry, datetime.now(UTC))
                if quote is not None and not _same_values(last_sent.get(quote.symbol), quote):
                    last_sent[quote.symbol] = quote
                    pending.append(quote)

        def on_book(message: dict[str, Any]) -> None:
            current = focus.symbol if focus is not None else None
            for entry in message.get("content", []):
                if entry.get("key") != current:
                    continue  # e.g. a late book for the symbol we just switched away from
                book = parse_book(message.get("service", ""), entry)
                if picker.accept(book):
                    pending.append(book)

        failures = 0
        while True:
            stream = self._stream_factory(client)
            stream.add_level_one_equity_handler(
                on_level_one)  # before subscribing
            if focus is not None:
                stream.add_nasdaq_book_handler(on_book)
                stream.add_nyse_book_handler(on_book)
            book_symbol: str | None = None  # what THIS connection is subscribed to
            extra_symbol: str | None = None  # a focused symbol that isn't on the watchlist
            # the symbols THIS connection streams (besides the extra)
            keys = list(wanted)
            applied = wanted.version
            try:
                await stream.login()
                await stream.level_one_equity_subs(keys, fields=STREAM_FIELDS)
                while True:
                    if wanted.version != applied:
                        new_keys, applied = list(wanted), wanted.version
                        extra_symbol = await self._switch_watchlist(
                            stream,
                            keys,
                            new_keys,
                            extra_symbol,
                            focus.symbol if focus is not None else None,
                        )
                        keys = new_keys
                    if focus is not None and focus.symbol != book_symbol:
                        book_symbol = await self._switch_book(stream, book_symbol, focus.symbol)
                        extra_symbol = await self._switch_extra(
                            stream, extra_symbol, focus.symbol, keys
                        )
                    await self._next_message(stream)
                    failures = 0  # data is flowing, so the connection is healthy
                    while pending:
                        yield pending.popleft()
            except _CONNECTION_ERRORS as exc:
                if failures >= len(RECONNECT_DELAYS):
                    raise BrokerError(
                        f"schwab: stream lost and reconnect failed ({exc})") from exc
                delay = RECONNECT_DELAYS[failures]
                failures += 1
                logger.warning(
                    "Schwab stream disconnected (%s); reconnecting in %ss", exc, delay)
                await self._sleep(delay)
            finally:
                    # ValueError: schwab-py's "Socket not open" when the connection never opened
                    # (e.g. it failed before login); there's nothing to log out of then
                with suppress(*_CONNECTION_ERRORS, ValueError):
                    await stream.logout()

    @staticmethod
    async def _switch_watchlist(
        stream: Any,
        old: Sequence[str],
        new: Sequence[str],
        extra: str | None,
        focused: str | None,
    ) -> str | None:
        """Move this connection's Level 1 from `old` to `new` with ADD and UNSUBS.

        SUBS would replace every subscription, dropping the focused symbol too. A focused symbol
        that leaves the watchlist stays subscribed as the extra; one that joins it stops being
        the extra (so switching charts later won't unsubscribe it). Returns the new extra.
        """
        subscribed = {*old, *([extra] if extra is not None else [])}
        removed = [
            symbol for symbol in old if symbol not in new and symbol != focused]
        added = [symbol for symbol in new if symbol not in subscribed]
        if removed:
            await stream.level_one_equity_unsubs(removed)
        if added:
            await stream.level_one_equity_add(added, fields=STREAM_FIELDS)
        if extra is not None and extra in new:
            return None
        if focused is not None and focused in old and focused not in new:
            return focused
        return extra

    @staticmethod
    async def _switch_extra(
        stream: Any, old: str | None, new: str | None, keys: Sequence[str]
    ) -> str | None:
        """Stream Level 1 for a focused symbol that isn't on the watchlist; drop the previous one.

        Watchlist symbols are always subscribed, so they are never added or removed here.
        """
        wanted = new if new is not None and new not in keys else None
        if wanted == old:
            return old
        if old is not None:
            await stream.level_one_equity_unsubs([old])
        if wanted is not None:
            await stream.level_one_equity_add([wanted], fields=STREAM_FIELDS)
        return wanted

    @staticmethod
    async def _switch_book(stream: Any, old: str | None, new: str | None) -> str | None:
        """Point this connection's Level 2 subscriptions at `new` (None = no book)."""
        if new is None:
            if old is not None:
                await stream.nasdaq_book_unsubs([old])
                await stream.nyse_book_unsubs([old])
        else:
            # SUBS replaces the service's previous subscription, so switching needs no UNSUBS.
            await stream.nasdaq_book_subs([new])
            await stream.nyse_book_subs([new])
        return new

    @staticmethod
    def _json(response: Any, what: str) -> dict[str, Any]:
        if response.status_code != 200:
            raise BrokerError(
                f"schwab: {what} request failed with HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:  # json.JSONDecodeError is a ValueError
            # Schwab sometimes answers 200 with an empty body; treat it as a failed request.
            raise BrokerError(
                f"schwab: {what} returned an invalid (non-JSON) response") from exc

    # Coming in later PRs
    async def place_order(self, request: OrderRequest) -> Order:
        raise NotImplementedError("Schwab orders arrive in Phase 6")

    async def cancel_order(self, order_id: str) -> None:
        raise NotImplementedError("Schwab orders arrive in Phase 6")

    async def get_positions(self) -> list[Position]:
        raise NotImplementedError("Schwab account data arrives in Phase 6")

    async def get_account(self) -> Account:
        raise NotImplementedError("Schwab account data arrives in Phase 6")
