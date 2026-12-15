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


def _row(symbol: str, change: str) -> ScanRow:
    return ScanRow(symbol, Decimal("5.00"), Decimal(change), 6_000_000, Decimal("6.00"))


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


def _client(service: ScannerService) -> TestClient:
    app = FastAPI()
    app.state.scanner = service
    app.include_router(router)
    return TestClient(app)


@pytest.mark.asyncio
async def test_sweep_quotes_once_and_filters_every_preset(store: TickerStore) -> None:
    source = FakeQuotes({
        "AAA": _quote("AAA", "6.50", "5.00", 6_000_000),  # +30%, RVol 6
        "CCC": _quote("CCC", "5.50", "5.00", 6_000_000),  # +10%
        "EEE": _quote("EEE", "3.00", "2.00", 9_000_000),  # +50%, RVol 9
    })
    service = ScannerService(_no_broker, store=store, batch_size=2)

    results = await service.sweep(source)

    assert source.calls == [["AAA", "BBB"], ["CCC", "DDD"], ["EEE"]]
    assert [row.symbol for row in results["five-pillars"]] == ["EEE", "AAA"]
    assert [row.symbol for row in results["movers-10"]] == ["EEE", "AAA", "CCC"]
    assert service.scanned == 3
    assert service.updated_at is not None


def test_api_returns_the_chosen_presets_matches(store: TickerStore) -> None:
    service = ScannerService(_no_broker, store=store)
    service.status = "running"
    service.scanned = 5856
    service.results = {
        "five-pillars": [_row("AAA", "30.00")],
        "movers-10": [_row("AAA", "30.00"), _row("CCC", "10.00")],
    }
    client = _client(service)

    default = client.get("/api/scanner").json()
    assert default["preset"] == "five-pillars"
    assert default["scanned"] == 5856
    assert [row["symbol"] for row in default["rows"]] == ["AAA"]

    movers = client.get("/api/scanner", params={"preset": "movers-10"}).json()
    assert [row["symbol"] for row in movers["rows"]] == ["AAA", "CCC"]


def test_api_rejects_an_unknown_preset(store: TickerStore) -> None:
    response = _client(ScannerService(_no_broker, store=store)).get(
        "/api/scanner", params={"preset": "nope"}
    )
    assert response.status_code == 404


def test_api_lists_the_presets(store: TickerStore) -> None:
    presets = _client(ScannerService(_no_broker, store=store)
                      ).get("/api/scanner/presets").json()
    assert [p["id"] for p in presets] == [
        "five-pillars", "movers-10", "gappers"]
