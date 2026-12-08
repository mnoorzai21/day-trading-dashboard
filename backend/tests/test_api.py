import json
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.api.deps import get_broker
from app.brokers import BrokerError, Quote
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.config import Settings, get_settings
from app.main import create_app

NOW = datetime(2026, 12, 8, 19, 38, tzinfo=UTC)


class StubBroker:
    """Minimal stand-in for a broker: returns canned quotes and records requests."""

    def __init__(self, error=None):
        self.error = error
        self.requested = []

    async def get_quotes(self, symbols):
        self.requested.append(list(symbols))
        if self.error:
            raise self.error
        return {s: Quote(symbol=s, bid="10.00", ask="10.02", last="10.01", timestamp=NOW)
                for s in symbols}


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        database_path=tmp_path / "test.sqlite3",
        schwab_token_path=tmp_path / "token.json",
    )


@pytest.fixture
def make_client(settings):
    def _make(broker=None):
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        if broker is not None:
            app.dependency_overrides[get_broker] = lambda: broker
        return TestClient(app)

    return _make


# /health
def test_health_reports_ok_and_logged_in(make_client, settings):
    token = {"creation_timestamp": datetime.now(UTC).timestamp(), "token": {}}
    settings.schwab_token_file.write_text(json.dumps(token), encoding="utf-8")

    response = make_client().get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["schwab"]["logged_in"] is True
    assert body["schwab"]["expires_at"] is not None


def test_health_reports_not_logged_in_without_token(make_client):
    body = make_client().get("/health").json()
    assert body["schwab"] == {"logged_in": False, "expires_at": None}


# /api/quotes
def test_quotes_returns_live_quotes_with_exact_prices(make_client):
    broker = StubBroker()
    response = make_client(broker).get(
        "/api/quotes", params={"symbols": " aapl, msft,AAPL "})

    assert response.status_code == 200
    # trimmed, uppercased, de-duplicated
    assert broker.requested == [["AAPL", "MSFT"]]
    data = response.json()
    assert [q["symbol"] for q in data] == ["AAPL", "MSFT"]
    assert data[0]["last"] == "10.01"  # Decimal sent as an exact string


def test_quotes_without_symbols_returns_400(make_client):
    response = make_client(StubBroker()).get(
        "/api/quotes", params={"symbols": " , "})
    assert response.status_code == 400


def test_quotes_with_too_many_symbols_returns_400(make_client):
    symbols = ",".join(f"S{i}" for i in range(51))
    response = make_client(StubBroker()).get(
        "/api/quotes", params={"symbols": symbols})
    assert response.status_code == 400


def test_broker_failure_returns_502(make_client):
    broker = StubBroker(error=BrokerError(
        "schwab: quotes request failed with HTTP 500"))
    response = make_client(broker).get(
        "/api/quotes", params={"symbols": "AAPL"})
    assert response.status_code == 502
    assert "HTTP 500" in response.json()["detail"]


def test_quotes_without_schwab_login_returns_503(make_client, monkeypatch):
    def not_logged_in():
        raise SchwabAuthError("No Schwab login found.")

    monkeypatch.setattr(deps, "SchwabBroker", lambda: SchwabBroker(
        client_factory=not_logged_in))

    response = make_client().get("/api/quotes", params={"symbols": "AAPL"})
    assert response.status_code == 503
    assert "No Schwab login" in response.json()["detail"]
