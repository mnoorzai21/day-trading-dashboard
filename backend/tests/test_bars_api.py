"""Tests for the GET /api/bars endpoint."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_bar_store
from app.brokers.models import Bar, Timeframe
from app.main import create_app
from app.storage.bars import BarStore
from app.storage.migrate import migrate

START = datetime(2026, 12, 9, 14, 30, tzinfo=UTC)
M1 = Timeframe.MINUTE_1


def make_bar(start: datetime, symbol: str = "AAPL", close: str = "10.25") -> Bar:
    return Bar(
        symbol=symbol,
        timeframe=M1,
        start=start,
        open=Decimal("10.00"),
        high=Decimal("10.50"),
        low=Decimal("9.95"),
        close=Decimal(close),
        volume=1_000,
    )


@pytest.fixture
def store(tmp_path: Path) -> BarStore:
    path = tmp_path / "test.sqlite3"
    migrate(db_file=path)
    return BarStore(db_file=path)


@pytest.fixture
def client(store: BarStore) -> TestClient:
    # No `with` block: the lifespan (live feed, migrations) does not run in these tests.
    app = create_app(run_migrations=False)
    app.dependency_overrides[get_bar_store] = lambda: store
    return TestClient(app)


def window(minutes: int = 10) -> dict[str, str]:
    end = START + timedelta(minutes=minutes)
    return {"start": START.isoformat(), "end": end.isoformat()}


def test_returns_bars_in_range_oldest_first(store: BarStore, client: TestClient) -> None:
    store.save([make_bar(START + timedelta(minutes=m)) for m in (2, 0, 1)])

    response = client.get("/api/bars", params={"symbol": "AAPL", **window()})

    assert response.status_code == 200
    starts = [bar["start"] for bar in response.json()]
    assert starts == sorted(starts)
    assert len(starts) == 3


def test_prices_are_exact_strings(store: BarStore, client: TestClient) -> None:
    store.save([make_bar(START, close="10.1234")])

    bar = client.get(
        "/api/bars", params={"symbol": "AAPL", **window()}).json()[0]

    assert bar["close"] == "10.1234"
    assert bar["timeframe"] == "1m"


def test_symbol_is_case_insensitive(store: BarStore, client: TestClient) -> None:
    store.save([make_bar(START)])

    response = client.get("/api/bars", params={"symbol": "aapl", **window()})

    assert len(response.json()) == 1


def test_defaults_to_a_recent_window(store: BarStore, client: TestClient) -> None:
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    store.save([make_bar(now - timedelta(days=6)),
               make_bar(now - timedelta(hours=1))])

    response = client.get("/api/bars", params={"symbol": "AAPL"})

    assert response.status_code == 200
    assert len(response.json()) == 1  # 1m default window is 5 days


@pytest.mark.parametrize(
    "params",
    [
        {},  # symbol missing
        {"symbol": "AAPL", "timeframe": "2m"},  # unknown timeframe
        {"symbol": "AAPL", "start": "2026-12-09T14:30:00",
            "end": "2026-12-09T15:00:00"},  # no tz
        {"symbol": "AAPL", "start": "2026-12-09T15:00:00Z",
            "end": "2026-12-09T14:30:00Z"},
    ],
    ids=["missing-symbol", "bad-timeframe", "naive-time", "start-after-end"],
)
def test_rejects_bad_requests(client: TestClient, params: dict[str, str]) -> None:
    assert client.get("/api/bars", params=params).status_code == 422
