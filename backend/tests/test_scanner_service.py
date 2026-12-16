from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, NoReturn

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.scanner import router
from app.brokers.models import Quote
from app.news.models import NewsItem
from app.scanner.engine import ScanRow
from app.scanner.service import ScannerService
from app.storage.companies import Company, CompanyStore
from app.storage.floats import FloatRecord, FloatStore
from app.storage.migrate import migrate
from app.storage.news import NewsStore
from app.storage.tickers import TickerStore
from app.universe.symbols import Ticker

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)  # 10:00 AM in New York


def _quote(
    symbol: str,
    last: str,
    previous_close: str,
    volume: int,
    bid: str | None = None,
    ask: str | None = None,
) -> Quote:
    return Quote(
        symbol=symbol,
        bid=Decimal(bid) if bid else None,
        ask=Decimal(ask) if ask else None,
        last=Decimal(last),
        previous_close=Decimal(previous_close),
        volume=volume,
        average_volume=1_000_000,
        timestamp=NOW,
    )


def _row(symbol: str, change: str) -> ScanRow:
    return ScanRow(symbol, Decimal("5.00"), Decimal(change), 6_000_000, Decimal("6.00"))


def _news(news_id: int, symbol: str, hours_ago: float) -> NewsItem:
    return NewsItem(
        news_id, f"{symbol} news", "benzinga", None, NOW -
        timedelta(hours=hours_ago), (symbol,)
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
def db_file(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    migrate(path)
    TickerStore(path).replace_all(
        [Ticker(s, s, "Nasdaq") for s in ("AAA", "BBB", "CCC", "DDD", "EEE")]
    )
    return path


def _service(db_file: Path, **options: Any) -> ScannerService:
    """A scanner on the test database (never the real one)."""
    return ScannerService(
        _no_broker,
        store=TickerStore(db_file),
        float_store=FloatStore(db_file),
        company_store=CompanyStore(db_file),
        news_store=NewsStore(db_file),
        **options,
    )


def _client(service: ScannerService) -> TestClient:
    app = FastAPI()
    app.state.scanner = service
    app.include_router(router)
    return TestClient(app)


@pytest.mark.asyncio
async def test_sweep_quotes_once_and_filters_every_preset(db_file: Path) -> None:
    FloatStore(db_file).replace_all(
        [FloatRecord("AAA", 30_000_000)])  # too big
    NewsStore(db_file).save(
        [_news(1, "AAA", 1), _news(2, "EEE", 1)])  # both fresh
    source = FakeQuotes({
        # +30%, RVol 6, float 30M
        "AAA": _quote("AAA", "6.50", "5.00", 6_000_000),
        "CCC": _quote("CCC", "5.50", "5.00", 6_000_000),  # +10%, no news
        # +50%, RVol 9, float unknown
        "EEE": _quote("EEE", "3.00", "2.00", 9_000_000),
    })
    service = _service(db_file, batch_size=2, clock=lambda: NOW)

    results = await service.sweep(source)

    assert source.calls == [["AAA", "BBB"], ["CCC", "DDD"], ["EEE"]]
    assert [(row.symbol, row.float_shares)
            for row in results["five-pillars"]] == [("EEE", None)]
    assert results["early-movers"] == []  # no 5-minute history yet
    assert [row.symbol for row in results["gappers"]] == [
        "EEE", "AAA", "CCC"]  # no news rule
    assert service.headlines["EEE"].headline == "EEE news"
    assert "CCC" not in service.headlines
    assert service.scanned == 3
    assert service.updated_at == NOW


@pytest.mark.asyncio
async def test_five_pillars_drops_a_stock_without_todays_news(db_file: Path) -> None:
    NewsStore(db_file).save([_news(1, "EEE", 24)])  # yesterday: not fresh
    service = _service(db_file, clock=lambda: NOW)

    results = await service.sweep(FakeQuotes({"EEE": _quote("EEE", "3.00", "2.00", 9_000_000)}))

    assert results["five-pillars"] == []


@pytest.mark.asyncio
async def test_early_movers_need_a_fast_tradable_move(db_file: Path) -> None:
    NewsStore(db_file).save(
        [_news(1, "AAA", 1), _news(2, "BBB", 1), _news(3, "CCC", 1)])
    times = iter([NOW, NOW + timedelta(minutes=5)])
    service = _service(db_file, clock=lambda: next(times))
    await service.sweep(FakeQuotes({
        "AAA": _quote("AAA", "5.50", "5.00", 6_000_000, "5.49", "5.51"),
        "BBB": _quote("BBB", "5.60", "5.00", 6_000_000, "5.59", "5.61"),
        "CCC": _quote("CCC", "5.50", "5.00", 6_000_000, "5.30", "5.70"),
    }))

    results = await service.sweep(FakeQuotes({
        # +2.7% in 5 min
        "AAA": _quote("AAA", "5.65", "5.00", 7_000_000, "5.64", "5.66"),
        # only +0.4%
        "BBB": _quote("BBB", "5.62", "5.00", 7_000_000, "5.61", "5.63"),
        # fast, but 6.9% spread
        "CCC": _quote("CCC", "5.80", "5.00", 7_000_000, "5.60", "6.00"),
    }))

    assert [row.symbol for row in results["early-movers"]] == ["AAA"]
    assert results["early-movers"][0].change_5m_pct == Decimal("2.73")


def test_api_returns_the_chosen_presets_matches(db_file: Path) -> None:
    service = _service(db_file)
    service.status = "running"
    service.scanned = 5856
    service.results = {
        "five-pillars": [_row("AAA", "30.00")],
        "early-movers": [_row("AAA", "30.00"), _row("CCC", "10.00")],
    }
    client = _client(service)

    default = client.get("/api/scanner").json()
    assert default["preset"] == "five-pillars"
    assert default["scanned"] == 5856
    assert [row["symbol"] for row in default["rows"]] == ["AAA"]

    early = client.get(
        "/api/scanner", params={"preset": "early-movers"}).json()
    assert [row["symbol"] for row in early["rows"]] == ["AAA", "CCC"]


def test_api_rejects_an_unknown_preset(db_file: Path) -> None:
    response = _client(_service(db_file)).get(
        "/api/scanner", params={"preset": "nope"})
    assert response.status_code == 404


def test_api_lists_the_presets(db_file: Path) -> None:
    presets = _client(_service(db_file)).get("/api/scanner/presets").json()
    assert [p["id"] for p in presets] == [
        "five-pillars", "early-movers", "gappers"]


class FakeCountries:
    """Saves every asked symbol as Chinese, or fails like an unreachable SEC."""

    def __init__(self, store: CompanyStore, fail: bool = False) -> None:
        self.store = store
        self.fail = fail
        self.asked: list[list[str]] = []

    def resolve(self, symbols: Iterable[str], limit: int = 10) -> int:
        asked = list(symbols)
        self.asked.append(asked)
        if self.fail:
            raise RuntimeError("SEC request failed: URLError")
        for symbol in asked:
            self.store.save(Company(symbol, None, "CN", "China"))
        return len(asked)


@pytest.mark.asyncio
async def test_sweep_looks_up_the_country_of_new_matches(db_file: Path) -> None:
    lookup = FakeCountries(CompanyStore(db_file))
    service = _service(db_file, clock=lambda: NOW, country_lookup=lookup)

    await service.sweep(FakeQuotes({"EEE": _quote("EEE", "3.00", "2.00", 9_000_000)}))

    assert lookup.asked == [["EEE"]]
    assert service.companies["EEE"].country == "China"


@pytest.mark.asyncio
async def test_a_failed_country_lookup_does_not_stop_the_scan(db_file: Path) -> None:
    service = _service(
        db_file, clock=lambda: NOW, country_lookup=FakeCountries(CompanyStore(db_file), fail=True)
    )

    results = await service.sweep(FakeQuotes({"EEE": _quote("EEE", "3.00", "2.00", 9_000_000)}))

    assert [row.symbol for row in results["gappers"]] == ["EEE"]
    assert service.companies == {}


def test_api_rows_carry_the_country_and_headline(db_file: Path) -> None:
    service = _service(db_file)
    service.status = "running"
    service.results = {"five-pillars": [_row("AAA", "30.00")]}
    service.companies = {"AAA": Company("AAA", None, "CN", "China")}
    service.headlines = {"AAA": _news(1, "AAA", 1)}

    row = _client(service).get("/api/scanner").json()["rows"][0]

    assert (row["country_code"], row["country"]) == ("CN", "China")
    assert (row["headline"], row["news_source"]) == ("AAA news", "benzinga")


@pytest.mark.asyncio
async def test_five_pillars_lists_near_misses(db_file: Path) -> None:
    FloatStore(db_file).replace_all(
        [FloatRecord("AAA", 24_000_000)])  # just over 20M
    NewsStore(db_file).save([_news(1, "AAA", 1)])
    service = _service(db_file, clock=lambda: NOW)

    await service.sweep(FakeQuotes({"AAA": _quote("AAA", "6.50", "5.00", 6_000_000)}))

    assert service.results["five-pillars"] == []
    [(row, miss)] = service.near_misses["five-pillars"]
    assert (row.symbol, miss.pillar) == ("AAA", "Float")
    # gappers doesn't ask for near misses
    assert service.near_misses["gappers"] == []
    assert "AAA" in service.headlines  # near misses get headlines too


@pytest.mark.asyncio
async def test_news_arriving_for_a_3_pillar_stock_raises_an_alert(db_file: Path) -> None:
    times = iter([NOW, NOW + timedelta(minutes=1)])
    service = _service(db_file, clock=lambda: next(times))
    # +30%, RVol 3 (misses RVol): 3 pillars
    quote = _quote("AAA", "6.50", "5.00", 3_000_000)
    await service.sweep(FakeQuotes({"AAA": quote}))  # first sweep: no news yet

    # published 30 s after the first sweep
    NewsStore(db_file).save([_news(1, "AAA", -0.5)])
    await service.sweep(FakeQuotes({"AAA": quote}))

    [alert] = service.alerts.after(0)
    assert (alert.kind, alert.symbol, alert.body) == (
        "news", "AAA", "AAA news")
