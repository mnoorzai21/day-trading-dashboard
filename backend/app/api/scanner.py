"""Scanner results for the dashboard."""

from dataclasses import asdict
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.scanner.service import ScannerService, ScannerStatus

router = APIRouter(tags=["scanner"])


class ScannerRowOut(BaseModel):
    symbol: str
    last: Decimal
    change_pct: Decimal
    volume: int
    rvol: Decimal | None


class ScannerResponse(BaseModel):
    status: ScannerStatus
    updated_at: datetime | None
    scanned: int
    rows: list[ScannerRowOut]


@router.get("/api/scanner", response_model=ScannerResponse)
def get_scanner(request: Request) -> ScannerResponse:
    """The latest sweep's matches, biggest gainers first."""
    scanner: ScannerService = request.app.state.scanner
    return ScannerResponse(
        status=scanner.status,
        updated_at=scanner.updated_at,
        scanned=scanner.scanned,
        rows=[ScannerRowOut(**asdict(row)) for row in scanner.rows],
    )
