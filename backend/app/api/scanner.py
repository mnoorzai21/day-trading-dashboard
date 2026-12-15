"""Scanner results and presets for the dashboard."""

from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel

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
    float_shares: int | None = None
    country_code: str | None = None  # e.g. "CN"
    country: str | None = None  # e.g. "China"; None until looked up


class ScannerResponse(BaseModel):
    status: ScannerStatus
    preset: str
    updated_at: datetime | None
    scanned: int
    rows: list[ScannerRowOut]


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
    """One preset's matches from the latest sweep, biggest gainers first, with countries."""
    scanner = _scanner(request)
    if not scanner.has_preset(preset):
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            detail=f"Unknown preset: {preset}")
    rows = []
    for row in scanner.results.get(preset, []):
        company = scanner.companies.get(row.symbol)
        rows.append(
            ScannerRowOut(
                **asdict(row),
                country_code=company.country_code if company else None,
                country=company.country if company else None,
            )
        )
    return ScannerResponse(
        status=scanner.status,
        preset=preset,
        updated_at=scanner.updated_at,
        scanned=scanner.scanned,
        rows=rows,
    )
