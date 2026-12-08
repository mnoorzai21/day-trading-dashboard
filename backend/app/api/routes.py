"""HTTP API routes."""

import sqlite3
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app import __version__
from app.api.deps import BrokerDep, SettingsDep
from app.brokers.base import BrokerError
from app.brokers.models import Quote
from app.brokers.schwab.auth import SchwabAuthError, read_token_status
from app.db import check_database

MAX_SYMBOLS = 50

router = APIRouter()


class SchwabLoginStatus(BaseModel):
    logged_in: bool
    expires_at: datetime | None = None


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    schwab: SchwabLoginStatus


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(settings: SettingsDep) -> HealthResponse:
    """Report whether the app, database, and Schwab login are working."""
    try:
        database_ok = check_database(settings.database_file)
    except sqlite3.Error:
        database_ok = False

    try:
        token = read_token_status(settings.schwab_token_file)
    except SchwabAuthError:
        token = None

    schwab = SchwabLoginStatus(
        logged_in=token is not None and not token.is_expired,
        expires_at=token.expires_at if token else None,
    )
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        version=__version__,
        database="ok" if database_ok else "error",
        schwab=schwab,
    )


@router.get("/api/quotes", response_model=list[Quote], tags=["market data"])
async def get_quotes(
    broker: BrokerDep,
    symbols: Annotated[str, Query(description="Comma-separated symbols, e.g. AAPL,MSFT")],
) -> list[Quote]:
    """Return live quotes for up to 50 symbols."""
    keys = list(dict.fromkeys(s.strip().upper()
                for s in symbols.split(",") if s.strip()))
    if not keys:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            detail="Provide at least one symbol.")
    if len(keys) > MAX_SYMBOLS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail=f"At most {MAX_SYMBOLS} symbols per request."
        )
    try:
        quotes = await broker.get_quotes(keys)
    except BrokerError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            detail=str(exc)) from exc
    return list(quotes.values())
