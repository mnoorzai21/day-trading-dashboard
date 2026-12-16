"""Keeps the news table current: catches up on missed articles, then streams new ones live.

Source: Alpaca's news (Benzinga and others), free with an Alpaca account. Keys come from .env
(ALPACA_API_KEY / ALPACA_API_SECRET) and are sent only in headers or the auth message,
never in a URL or a log line.

Alpaca allows ONE news stream per account. If another program holds it (error 406), this
service polls the REST endpoint instead and tries the stream again every few minutes.
"""

import asyncio
import json
import logging
import urllib.request
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, suppress
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from urllib.parse import urlencode

from websockets.asyncio.client import connect as websocket_connect

from app.config import get_settings
from app.news.models import parse_news
from app.storage.news import NewsStore

logger = logging.getLogger(__name__)

NEWS_STREAM_URL = "wss://stream.data.alpaca.markets/v1beta1/news"
NEWS_REST_URL = "https://data.alpaca.markets/v1beta1/news"
# the oldest news any scanner rule looks at
CATCH_UP_WINDOW = timedelta(days=3)
PAGE_LIMIT = 50  # Alpaca's largest page
RECONNECT_DELAYS = (1, 2, 5, 10, 30, 60)  # seconds
POLL_SECONDS = 30  # how often to poll REST while another program holds the stream
POLL_ROUNDS = 10  # then try the stream again (10 x 30 s = 5 minutes)

NewsStatus = Literal["idle", "catching_up", "streaming", "polling", "error"]

Fetch = Callable[[str, dict[str, str]], dict[str, Any]]
Connect = Callable[[str], AbstractAsyncContextManager[Any]]


class NewsError(Exception):
    """Alpaca refused a request or the stream sent an error."""


class ConnectionLimitError(NewsError):
    """Another program holds the account's one news stream (Alpaca error 406)."""


def _stream_error(message: dict[str, Any]) -> NewsError:
    text = f"Alpaca news: {message.get('msg')} (code {message.get('code')})"
    return ConnectionLimitError(text) if message.get("code") == 406 else NewsError(text)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def fetch_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
    """GET a JSON object. The keys travel in the headers, so the URL in errors is safe."""
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body: dict[str, Any] = json.loads(response.read())
            return body
    except OSError as exc:
        code = getattr(exc, "code", None)
        detail = f"HTTP {code}" if code else type(exc).__name__
        raise NewsError(f"Alpaca news request failed: {detail}") from exc


class NewsService:
    """Owns the news store and the background task that fills it."""

    def __init__(
        self,
        store: NewsStore | None = None,
        key: str | None = None,
        secret: str | None = None,
        fetch: Fetch = fetch_json,
        connect: Connect = websocket_connect,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.store = store or NewsStore()
        self._key = key  # None: read from .env when the service starts
        self._secret = secret
        self._fetch = fetch
        self._connect = connect
        self._sleep = sleep
        self._clock = clock
        self._task: asyncio.Task[None] | None = None
        self._authenticated = False

        self.status: NewsStatus = "idle"
        self.error: str | None = None
        self.received = 0  # articles received live since the service started

    def _headers(self) -> dict[str, str]:
        return {"APCA-API-KEY-ID": self._key or "", "APCA-API-SECRET-KEY": self._secret or ""}

    async def catch_up(self) -> int:
        """Save the articles published since the newest stored one (at most CATCH_UP_WINDOW)."""
        oldest = self._clock() - CATCH_UP_WINDOW
        latest = self.store.latest_time()
        start = max(latest, oldest) if latest else oldest
        params = {
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "limit": str(PAGE_LIMIT),
            "sort": "asc",
        }
        saved = 0
        while True:
            url = f"{NEWS_REST_URL}?{urlencode(params)}"
            body = await asyncio.to_thread(self._fetch, url, self._headers())
            items = [item for item in map(
                parse_news, body.get("news") or []) if item]
            saved += self.store.save(items)
            token = body.get("next_page_token")
            if not token:
                return saved
            params["page_token"] = token

    async def stream(self) -> None:
        """Log in, subscribe to every symbol, and save articles until the connection closes."""
        async with self._connect(NEWS_STREAM_URL) as ws:
            await self._expect(ws, "connected")
            await ws.send(json.dumps({"action": "auth", "key": self._key, "secret": self._secret}))
            await self._expect(ws, "authenticated")
            await ws.send(json.dumps({"action": "subscribe", "news": ["*"]}))
            self._authenticated = True
            self.status = "streaming"
            self.error = None
            async for raw in ws:
                self._handle(raw)

    @staticmethod
    async def _expect(ws: Any, wanted: str) -> None:
        """Read one message and require Alpaca's {"T": "success", "msg": wanted}."""
        for message in json.loads(await ws.recv()):
            if message.get("T") == "error":
                raise _stream_error(message)
            if message.get("T") == "success" and message.get("msg") == wanted:
                return
        raise NewsError(f"Alpaca news: expected '{wanted}'")

    def _handle(self, raw: str) -> None:
        for message in json.loads(raw):
            kind = message.get("T")
            if kind == "n":
                item = parse_news(message)
                if item is not None:
                    self.store.save([item])
                    self.received += 1
            elif kind == "error":
                raise _stream_error(message)

    async def poll(self, rounds: int = POLL_ROUNDS) -> None:
        """Catch up over REST every POLL_SECONDS, for `rounds` rounds (no stream needed)."""
        self.status = "polling"
        for _ in range(rounds):
            try:
                await self.catch_up()
            except NewsError as exc:
                logger.warning("News poll failed: %s", exc)
            await self._sleep(POLL_SECONDS)

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="news")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self.status = "idle"

    async def _run(self) -> None:
        settings = get_settings()
        self._key = self._key or settings.alpaca_api_key.get_secret_value()
        self._secret = self._secret or settings.alpaca_api_secret.get_secret_value()
        if not self._key or not self._secret:
            self.status = "error"
            self.error = "ALPACA_API_KEY and ALPACA_API_SECRET are not set in .env"
            logger.warning(self.error)
            return

        failures = 0
        while True:
            self._authenticated = False
            try:
                self.status = "catching_up"
                saved = await self.catch_up()
                logger.info("News: caught up on %d articles", saved)
                await self.stream()  # returns when Alpaca closes the connection
            except ConnectionLimitError as exc:
                self.error = f"{exc}; polling every {POLL_SECONDS} s instead"
                logger.warning("News: %s", self.error)
                await self.poll()
                continue  # then try the stream again
            except NewsError as exc:
                self.status = "error"
                self.error = str(exc)
                logger.warning("News stopped: %s", exc)
            except Exception as exc:
                self.status = "error"
                self.error = f"unexpected error: {exc!r}"
                logger.exception("News stream crashed")
            failures = 0 if self._authenticated else failures + 1
            delay = RECONNECT_DELAYS[min(failures, len(RECONNECT_DELAYS) - 1)]
            await self._sleep(delay)
