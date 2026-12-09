"""FastAPI application entry point.

Run (from the backend folder):
    uvicorn app.main:app --reload
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.live import router as live_router
from app.api.routes import router
from app.brokers.schwab.broker import SchwabBroker
from app.config import get_settings
from app.live.service import LiveService


def create_app(live_service: LiveService | None = None) -> FastAPI:
    """Build the FastAPI app. Tests pass their own LiveService with a stub broker."""
    service = live_service or LiveService(broker_factory=SchwabBroker)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings = get_settings()
        if settings.live_feed_enabled:
            service.start(settings.watchlist_symbols)
        try:
            yield
        finally:
            await service.stop()

    app = FastAPI(
        title="Day Trading Dashboard API",
        version=__version__,
        description="Local API for the Day Trading Dashboard.",
        lifespan=lifespan,
    )
    app.state.live = service
    app.include_router(router)
    app.include_router(live_router)
    return app


app = create_app()
