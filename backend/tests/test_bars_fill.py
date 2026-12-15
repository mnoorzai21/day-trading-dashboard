from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Self

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.bars import router
from app.api.deps import get_bar_store, get_broker_factory
from app.brokers.base import BrokerError
from app.brokers.models import Bar, Timeframe
from app.storage.bars import BarStore
from app.storage.migrate import migrate


def _bar(start: datetime) -> Bar:
    price = Decimal("5.00")
    return Bar(
        symbol="PPCB",
        timeframe=Timeframe.MINUTE_1,
        start=start,
        open=price,
        high=price,
        low=price,
        close=price,
        volume=1000,
    )


class FakeBroker:
    """Returns canned history and records every request."""

    def __init__(self, bars: list[Bar], fail: bool = False) -> None:
        self.bars = bars
        self.fail = fail
        self.calls: list[tuple[str, Timeframe, datetime]] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def get_history(
        self, symbol: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Bar]:
        self.calls.append((symbol, timeframe, start))
        if self.fail:
            raise BrokerError("schwab: down")
        return self.bars


@pytest.fixture
def store(tmp_path: Path) -> BarStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    return BarStore(db_file)


def _client(store: BarStore, broker: FakeBroker) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_bar_store] = lambda: store
    app.dependency_overrides[get_broker_factory] = lambda: lambda: broker
    return TestClient(app)


def test_fill_fetches_a_symbol_that_was_never_stored(store: BarStore) -> None:
    recent = datetime.now(UTC).replace(
        second=0, microsecond=0) - timedelta(minutes=1)
    broker = FakeBroker([_bar(recent - timedelta(minutes=1)), _bar(recent)])
    client = _client(store, broker)

    first = client.get(
        "/api/bars", params={"symbol": "PPCB", "fill": "true"}).json()
    second = client.get(
        "/api/bars", params={"symbol": "PPCB", "fill": "true"}).json()

    assert len(first) == 2
    assert len(second) == 2
    # the second request found fresh bars: no broker call
    assert len(broker.calls) == 1


def test_without_fill_only_the_database_is_read(store: BarStore) -> None:
    broker = FakeBroker([_bar(datetime.now(UTC) - timedelta(minutes=1))])

    bars = _client(store, broker).get(
        "/api/bars", params={"symbol": "PPCB"}).json()

    assert bars == []
    assert broker.calls == []


def test_a_broker_failure_still_returns_the_stored_bars(store: BarStore) -> None:
    old = datetime.now(UTC).replace(
        second=0, microsecond=0) - timedelta(hours=1)
    store.save([_bar(old)])
    broker = FakeBroker([], fail=True)

    response = _client(store, broker).get(
        "/api/bars", params={"symbol": "PPCB", "fill": "true"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    # it only asked for what was missing: from the newest bar
    assert broker.calls[0][2] == old
