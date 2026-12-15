from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import NoReturn

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.scanner import router
from app.brokers.models import Quote
from app.scanner.engine import ScanRow
from app.scanner.service import ScannerService
from app.storage.migrate import migrate
from app.storage.tickers import TickerStore
from app.universe.symbols import Ticker

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)


def _quote(symbol: str, last: str, previous_close: str, volume: int) -> Quote:
    return Quote(
        symbol=symbol,
        last=Decimal(last),
        previous_close=Decimal(previous_close),
        volume=volume,
        average_volume=1_000_000,
        timestamp=NOW,
    )


class FakeQuotes:
    """Returns canned quotes and records each batch it was asked for."""

    def __init__(self, quotes: dict[str, Quote]) -> None:
        self.quotes = quotes
        self.calls: list[list[str]] = []

    async def get_quotes(self, symbols: Sequence[str]) -> dict[str, Quote]:
        self.calls.append(list(symbols))
        return {s: self.quotes[s] for s in symbols if s in self.quotes}


def _no_broker() -> NoReturn:
    raise AssertionError("these tests call sweep() directly")


@pytest.fixture
def store(tmp_path: Path) -> TickerStore:
    db_file = tmp_path / "test.db"
    migrate(db_file)
    tickers = TickerStore(db_file)
    tickers.replace_all([Ticker(s, s, "Nasdaq")
                        for s in ("AAA", "BBB", "CCC", "DDD", "EEE")])
    return tickers


@pytest.mark.asyncio
async def test_sweep_quotes_in_batches_and_keeps_matches(store: TickerStore) -> None:
    source = FakeQuotes({
        "AAA": _quote("AAA", "6.50", "5.00", 6_000_000),  # +30%, RVol 6
        "CCC": _quote("CCC", "5.50", "5.00", 6_000_000),  # only +10%
        "EEE": _quote("EEE", "3.00", "2.00", 9_000_000),  # +50%, RVol 9
    })
    service = ScannerService(_no_broker, store=store, batch_size=2)

    rows = await service.sweep(source)

    assert source.calls == [["AAA", "BBB"], ["CCC", "DDD"], ["EEE"]]
    assert [row.symbol for row in rows] == ["EEE", "AAA"]
    assert service.scanned == 3
    assert service.updated_at is not None


def test_api_returns_the_latest_matches(store: TickerStore) -> None:
    service = ScannerService(_no_broker, store=store)
    service.status = "running"
    service.scanned = 5856
    service.rows = [ScanRow("AAA", Decimal("6.50"), Decimal(
        "30.00"), 6_000_000, Decimal("6.00"))]
    app = FastAPI()
    app.state.scanner = service
    app.include_router(router)

    body = TestClient(app).get("/api/scanner").json()

    assert body["status"] == "running"
    assert body["scanned"] == 5856
    assert [row["symbol"] for row in body["rows"]] == ["AAA"]
