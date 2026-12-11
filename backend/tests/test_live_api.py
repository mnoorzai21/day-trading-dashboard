import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.brokers.models import Quote
from app.brokers.schwab.auth import SchwabAuthError
from app.live.service import LiveService
from app.main import create_app
from app.market.metrics import MetricsTracker

NOW = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)  # Tue 10:00 AM ET


def metrics(symbol, last):
    return MetricsTracker(symbol).update(
        Quote(symbol=symbol, last=last, volume=100, timestamp=NOW)
    )


class StubBroker:
    """Streams the given quotes once someone is listening, then stays connected."""

    def __init__(self, state, quotes=()):
        self.state = state
        self.quotes = list(quotes)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None

    async def get_history(self, symbol, timeframe, start, end):
        return []

    async def stream_quotes(self, symbols):
        while self.state.subscriber_count == 0:
            await asyncio.sleep(0.01)
        for quote in self.quotes:
            yield quote
        await asyncio.Event().wait()  # keep the stream open until cancelled

    async def stream_market(self, symbols, focus=None):
        async for quote in self.stream_quotes(symbols):
            yield quote


class FailingBroker:
    """Acts like Schwab when there is no saved login."""

    async def __aenter__(self):
        raise SchwabAuthError("No Schwab login found.")

    async def __aexit__(self, *exc_info):
        return None


def idle_service():
    return LiveService(broker_factory=FailingBroker)


# WebSocket
def test_websocket_sends_snapshot_of_latest_metrics():
    service = idle_service()
    service.state.publish(metrics("AAPL", "350"))
    client = TestClient(create_app(live_service=service))

    with client.websocket_connect("/ws/live") as ws:
        message = ws.receive_json()

    assert message["type"] == "snapshot"
    assert message["data"][0]["symbol"] == "AAPL"
    assert message["data"][0]["last"] == "350"


def test_websocket_streams_live_updates_from_the_feed():
    quotes = [Quote(symbol="AAPL", last="351", volume=100, timestamp=NOW)]
    service = LiveService(broker_factory=lambda: broker)
    broker = StubBroker(service.state, quotes)

    with (
        TestClient(create_app(live_service=service, run_migrations=False)) as client,
        client.websocket_connect("/ws/live") as ws,
    ):
        assert ws.receive_json()["type"] == "snapshot"
        update = ws.receive_json()

    assert update["type"] == "update"
    assert update["data"]["symbol"] == "AAPL"
    assert update["data"]["last"] == "351"


def test_websocket_rejects_unknown_origins():
    client = TestClient(create_app(live_service=idle_service()))
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/ws/live", headers={"origin": "https://evil.example"}),
    ):
        pass
    assert exc_info.value.code == 1008


def test_websocket_accepts_the_dashboard_origin():
    client = TestClient(create_app(live_service=idle_service()))
    with client.websocket_connect("/ws/live", headers={"origin": "http://localhost:5173"}) as ws:
        assert ws.receive_json() == {"type": "snapshot", "data": []}


# REST endpoints
def test_status_and_snapshot_endpoints():
    service = idle_service()
    service.state.publish(metrics("TSLA", "362"))
    client = TestClient(create_app(live_service=service))

    status = client.get("/api/live/status").json()
    assert status == {"status": "stopped",
                      "error": None, "symbols": [], "subscribers": 0}
    snapshot = client.get("/api/live/snapshot").json()
    assert [m["symbol"] for m in snapshot] == ["TSLA"]


# Live service
@pytest.mark.asyncio
async def test_feed_error_is_reported_not_raised():
    service = idle_service()
    service.start(["AAPL"])
    await service.join()
    assert service.status == "error"
    assert "No Schwab login" in service.error


@pytest.mark.asyncio
async def test_stop_cancels_a_running_feed():
    service = LiveService(broker_factory=lambda: broker)
    broker = StubBroker(service.state)
    service.start(["aapl"])
    assert service.symbols == ["AAPL"]

    for _ in range(100):  # wait up to 1 second for the feed to start streaming
        if service.status == "streaming":
            break
        await asyncio.sleep(0.01)
    assert service.status == "streaming"

    await service.stop()
    assert service.status == "stopped"
    assert not service.running


def test_config_endpoint_lists_watchlist_and_market_context():
    from app.config import Settings, get_settings

    app = create_app(live_service=idle_service())
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, watchlist="aapl, tsla", market_context="SPY,$VIX"
    )
    body = TestClient(app).get("/api/live/config").json()
    assert body == {"watchlist": ["AAPL", "TSLA"],
                    "market_context": ["SPY", "$VIX"]}
