"""Tests for the /ws/book/{symbol} WebSocket endpoint."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from fastapi.websockets import WebSocketDisconnect

from app.brokers.models import BookLevel, OrderBook
from app.live.service import LiveService
from app.main import create_app


class StubBookBroker:
    """Waits until someone watches a book, sends one book for that symbol, then stays open."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None

    async def get_history(self, symbol, timeframe, start, end):
        return []

    async def stream_market(self, symbols, focus=None):
        while focus is None or focus.symbol is None:
            await asyncio.sleep(0.01)
        yield OrderBook(
            symbol=focus.symbol,
            book="NASDAQ",
            time=datetime.now(UTC),
            bids=(BookLevel(price=Decimal("349.20"), size=32, venues=("NSDQ",)),),
        )
        await asyncio.Event().wait()  # keep the stream open until cancelled


def test_streams_books_for_the_watched_symbol():
    service = LiveService(broker_factory=StubBookBroker)
    app = create_app(live_service=service, run_migrations=False)

    with TestClient(app) as client, client.websocket_connect("/ws/book/tsla") as websocket:
        message = websocket.receive_json()

    assert message["type"] == "book"
    assert message["data"]["symbol"] == "TSLA"
    assert message["data"]["bids"][0] == {
        "price": "349.20", "size": 32, "venues": ["NSDQ"]}


def test_rejects_connections_from_other_sites():
    service = LiveService(broker_factory=StubBookBroker)
    client = TestClient(create_app(live_service=service, run_migrations=False))

    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/ws/book/TSLA", headers={"origin": "https://evil.example"}),
    ):
        pass

    assert exc_info.value.code == 1008
