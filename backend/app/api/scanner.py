"""Scanner results and presets for the dashboard."""

from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel

from app.news.catalyst import Tone, classify
from app.scanner.engine import ScanRow
from app.scanner.near_miss import Miss
from app.scanner.presets import FIVE_PILLARS
from app.scanner.service import ScannerService, ScannerStatus

router = APIRouter(tags=["scanner"])


class ScannerRowOut(BaseModel):
    symbol: str
    last: Decimal
    change_pct: Decimal
    volume: int
    rvol: Decimal | None
    spread_pct: Decimal | None = None
    change_5m_pct: Decimal | None = None
    volume_5m: int | None = None  # shares traded in the last 5 minutes
    rvol_5m: Decimal | None = None  # those 5 minutes vs. a normal 5 minutes
    float_shares: int | None = None
    news_at: datetime | None = None  # newest article in the last 3 days
    fresh_news: bool = False  # that article is from today (since 4:00 AM ET)
    headline: str | None = None
    news_source: str | None = None  # e.g. "benzinga": judge ticker mix-ups at a glance
    catalyst: str | None = None  # e.g. "FDA", "Offering"
    catalyst_tone: Tone | None = None  # positive, neutral or negative
    country_code: str | None = None  # e.g. "CN"
    country: str | None = None  # e.g. "China"; None until looked up
    miss: str | None = None  # near misses only: the missed pillar, e.g. "Float"
    miss_detail: str | None = None  # e.g. "Float 24.1M (max 20M)"
    dilution_form: str | None = None  # newest dilution filing in 90 days, e.g. "S-3"
    dilution_filed: date | None = None
    dilution_url: str | None = None  # the filing on sec.gov


class ScannerResponse(BaseModel):
    status: ScannerStatus
    preset: str
    updated_at: datetime | None
    scanned: int
    rows: list[ScannerRowOut]
    near_misses: list[ScannerRowOut] = []


class PresetOut(BaseModel):
    id: str
    name: str
    description: str


def _scanner(request: Request) -> ScannerService:
    scanner: ScannerService = request.app.state.scanner
    return scanner


@router.get("/api/scanner/presets", response_model=list[PresetOut])
def get_presets(request: Request) -> list[PresetOut]:
    """The presets the scanner runs, in display order."""
    return [
        PresetOut(id=p.id, name=p.name, description=p.description)
        for p in _scanner(request).presets
    ]


@router.get("/api/scanner", response_model=ScannerResponse)
def get_scanner(
    request: Request,
    preset: Annotated[str, Query(
        description="Preset id, e.g. five-pillars")] = FIVE_PILLARS.id,
) -> ScannerResponse:
    """One preset's matches and near misses from the latest sweep, with countries and news."""
    scanner = _scanner(request)
    if not scanner.has_preset(preset):
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            detail=f"Unknown preset: {preset}")
    return ScannerResponse(
        status=scanner.status,
        preset=preset,
        updated_at=scanner.updated_at,
        scanned=scanner.scanned,
        rows=[_row_out(scanner, row)
              for row in scanner.results.get(preset, [])],
        near_misses=[
            _row_out(scanner, row, miss) for row, miss in scanner.near_misses.get(preset, [])
        ],
    )


def _row_out(scanner: ScannerService, row: ScanRow, miss: Miss | None = None) -> ScannerRowOut:
    """A scanner row with its country, newest headline and (for near misses) the miss."""
    company = scanner.companies.get(row.symbol)
    article = scanner.headlines.get(row.symbol)
    filing = scanner.dilution.get(row.symbol)
    return ScannerRowOut(
        **asdict(row),
        headline=article.headline if article else None,
        news_source=article.source if article else None,
        catalyst=classify(article.headline).kind if article else None,
        catalyst_tone=classify(article.headline).tone if article else None,
        country_code=company.country_code if company else None,
        country=company.country if company else None,
        miss=miss.pillar if miss else None,
        miss_detail=miss.detail if miss else None,
        dilution_form=filing.form if filing else None,
        dilution_filed=filing.filed_on if filing else None,
        dilution_url=filing.url if filing else None,
    )
