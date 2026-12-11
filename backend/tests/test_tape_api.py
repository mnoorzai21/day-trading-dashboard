"""Tests for the /ws/tape/{symbol} WebSocket endpoint."""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.brokers.models import Quote
from app.live.service import LiveService
from app.main import create_app

T0 = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


class StubTapeBroker:
    """Waits until someone watches the tape, then streams two TSLA quotes (one trade)."""

    def __init__(self, service: LiveService) -> None:
        self.service = service

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None

    async def get_history(self, symbol, timeframe, start, end):
        return []

    async def stream_market(self, symbols, focus=None):
        while self.service.tape.watcher_count == 0:
            await asyncio.sleep(0.01)
        for i, (last, volume) in enumerate([("348.50", 1_000), ("348.60", 1_300)]):
            yield Quote(
                symbol="TSLA",
                bid=Decimal("348.40"),
                ask=Decimal("348.60"),
                last=Decimal(last),
                volume=volume,
                timestamp=T0 + timedelta(seconds=i),
            )
        await asyncio.Event().wait()  # keep the stream open until cancelled


def test_sends_recent_trades_then_each_new_trade():
    service = LiveService(broker_factory=lambda: StubTapeBroker(service))
    app = create_app(live_service=service, run_migrations=False)

    with TestClient(app) as client, client.websocket_connect("/ws/tape/tsla") as websocket:
        snapshot = websocket.receive_json()
        update = websocket.receive_json()

    assert snapshot == {"type": "snapshot", "data": []}
    assert update["type"] == "trade"
    assert update["data"]["symbol"] == "TSLA"
    assert update["data"]["price"] == "348.60"
    assert update["data"]["size"] == 300
    assert update["data"]["side"] == "buy"
