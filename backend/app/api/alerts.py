"""Alerts for the dashboard: everything newer than the last alert the client saw."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from app.alerts.center import AlertKind
from app.scanner.service import ScannerService

router = APIRouter(tags=["alerts"])


class AlertOut(BaseModel):
    id: int
    kind: AlertKind
    symbol: str
    title: str
    body: str
    created_at: datetime
    quiet: bool = False  # already passing when the app started: list it, but don't chime


class AlertsResponse(BaseModel):
    latest_id: int  # the newest alert's id; clients ask for alerts after the last one they saw
    alerts: list[AlertOut]


@router.get("/api/alerts", response_model=AlertsResponse)
def get_alerts(
    request: Request, after: Annotated[int, Query(ge=0)] = 0
) -> AlertsResponse:
    """Alerts with an id above `after`, oldest first."""
    scanner: ScannerService = request.app.state.scanner
    center = scanner.alerts
    return AlertsResponse(
        latest_id=center.latest_id,
        alerts=[
            AlertOut(
                id=a.id,
                kind=a.kind,
                symbol=a.symbol,
                title=a.title,
                body=a.body,
                created_at=a.created_at,
                quiet=a.quiet,
            )
            for a in center.after(after)
        ],
    )
