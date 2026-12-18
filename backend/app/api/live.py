"""Live data endpoints: WebSocket updates, Level 2 books, snapshot, and feed status."""

import asyncio
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Path, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel

from app.api.deps import SettingsDep
from app.brokers.models import OrderBook
from app.config import Settings
from app.live.service import LiveService
from app.live.state import Subscription
from app.market.metrics import SymbolMetrics
from app.market.tape import Trade

router = APIRouter()


class LiveStatus(BaseModel):
    status: str
    error: str | None
    symbols: list[str]
    subscribers: int


class LiveConfig(BaseModel):
    watchlist: list[str]
    market_context: list[str]


def _service(app_owner: Request | WebSocket) -> LiveService:
    return app_owner.app.state.live


async def _reject_foreign_origin(websocket: WebSocket, settings: Settings) -> bool:
    """Close connections from pages we don't trust (cross-site WebSocket hijacking).

    Returns True if the connection was rejected.
    """
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in settings.allowed_origin_list:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return True
    return False


async def _wait_for_disconnect(websocket: WebSocket, sender: asyncio.Task[None]) -> None:
    """Keep the socket open until the client leaves, then stop the sender task."""
    try:
        while True:
            # client messages are ignored; this detects disconnects
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
        with suppress(asyncio.CancelledError):
            await sender


@router.get("/api/live/status", response_model=LiveStatus, tags=["live"])
def live_status(request: Request) -> LiveStatus:
    """Whether the live feed is streaming, and why not if it isn't."""
    live = _service(request)
    return LiveStatus(
        status=live.status,
        error=live.error,
        symbols=live.symbols,
        subscribers=live.state.subscriber_count,
    )


@router.get("/api/live/snapshot", response_model=list[SymbolMetrics], tags=["live"])
def live_snapshot(request: Request) -> list[SymbolMetrics]:
    """The latest metrics for every watchlist symbol."""
    return _service(request).state.snapshot()


@router.get("/api/live/config", response_model=LiveConfig, tags=["live"])
def live_config(request: Request, settings: SettingsDep) -> LiveConfig:
    """Which symbols belong to the watchlist (editable, see /api/watchlist) and which to the
    market context bar."""
    return LiveConfig(
        watchlist=request.app.state.watchlist.symbols(settings),
        market_context=settings.market_context_symbols,
    )


async def _send_updates(websocket: WebSocket, updates: Subscription[SymbolMetrics]) -> None:
    async for metrics in updates:
        await websocket.send_json({"type": "update", "data": metrics.model_dump(mode="json")})


@router.websocket("/ws/live")
async def live_updates(websocket: WebSocket, settings: SettingsDep) -> None:
    """Send a snapshot, then every metrics update, until the client disconnects."""
    if await _reject_foreign_origin(websocket, settings):
        return

    await websocket.accept()
    live = _service(websocket)
    async with live.state.subscribe() as updates:
        snapshot = [m.model_dump(mode="json") for m in live.state.snapshot()]
        await websocket.send_json({"type": "snapshot", "data": snapshot})
        sender = asyncio.create_task(_send_updates(websocket, updates))
        await _wait_for_disconnect(websocket, sender)


async def _send_books(websocket: WebSocket, books: Subscription[OrderBook]) -> None:
    async for book in books:
        await websocket.send_json({"type": "book", "data": book.model_dump(mode="json")})


@router.websocket("/ws/book/{symbol}")
async def book_updates(
    websocket: WebSocket,
    symbol: Annotated[str, Path(min_length=1, max_length=12)],
    settings: SettingsDep,
) -> None:
    """Stream Level 2 books for one symbol until the client disconnects.

    Watching moves the shared stream's book subscription to this symbol; leaving hands it back.
    """
    if await _reject_foreign_origin(websocket, settings):
        return

    live = _service(websocket)
    # Start watching before accepting, so the focus is already set when the client is told "open".
    async with live.books.watch(symbol) as books:
        await websocket.accept()
        sender = asyncio.create_task(_send_books(websocket, books))
        await _wait_for_disconnect(websocket, sender)


async def _send_trades(websocket: WebSocket, trades: Subscription[Trade]) -> None:
    async for trade in trades:
        await websocket.send_json({"type": "trade", "data": trade.model_dump(mode="json")})


@router.websocket("/ws/tape/{symbol}")
async def tape_updates(
    websocket: WebSocket,
    symbol: Annotated[str, Path(min_length=1, max_length=12)],
    settings: SettingsDep,
) -> None:
    """Send the symbol's recent trades, then each new trade, until the client disconnects."""
    if await _reject_foreign_origin(websocket, settings):
        return

    await websocket.accept()
    live = _service(websocket)
    async with live.tape.watch(symbol) as trades:
        # Start listening before reading the history, so no trade can fall between the two.
        recent = [trade.model_dump(mode="json")
                  for trade in live.tape.recent(symbol)]
        await websocket.send_json({"type": "snapshot", "data": recent})
        sender = asyncio.create_task(_send_trades(websocket, trades))
        await _wait_for_disconnect(websocket, sender)
