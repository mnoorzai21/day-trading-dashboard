"""Edit the live watchlist: list, add and remove symbols."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, status
from pydantic import BaseModel, Field

from app.api.deps import SettingsDep
from app.live.watchlist import UnknownSymbolError, Watchlist, WatchlistError

router = APIRouter(tags=["watchlist"])

_UNPROCESSABLE = 422


class WatchlistResponse(BaseModel):
    symbols: list[str]


class AddSymbol(BaseModel):
    symbol: str = Field(min_length=1, max_length=13)


def _watchlist(request: Request) -> Watchlist:
    return request.app.state.watchlist


@router.get("/api/watchlist", response_model=WatchlistResponse)
def get_watchlist(request: Request, settings: SettingsDep) -> WatchlistResponse:
    """The watchlist symbols, in the order they were added."""
    return WatchlistResponse(symbols=_watchlist(request).symbols(settings))


@router.post(
    "/api/watchlist",
    response_model=WatchlistResponse,
    responses={
        404: {"description": "Unknown symbol (the broker has no quote for it)"}},
)
async def add_symbol(
    body: AddSymbol, request: Request, settings: SettingsDep
) -> WatchlistResponse:
    """Add a symbol. The live feed starts streaming it right away, no restart needed."""
    try:
        symbols = await _watchlist(request).add(body.symbol, settings)
    except UnknownSymbolError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except WatchlistError as exc:
        raise HTTPException(_UNPROCESSABLE, str(exc)) from exc
    return WatchlistResponse(symbols=symbols)


@router.delete("/api/watchlist/{symbol}", response_model=WatchlistResponse)
async def remove_symbol(
    symbol: Annotated[str, Path(min_length=1, max_length=13)],
    request: Request,
    settings: SettingsDep,
) -> WatchlistResponse:
    """Remove a symbol. The live feed stops streaming it right away."""
    try:
        symbols = await _watchlist(request).remove(symbol, settings)
    except WatchlistError as exc:
        raise HTTPException(_UNPROCESSABLE, str(exc)) from exc
    return WatchlistResponse(symbols=symbols)
