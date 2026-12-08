"""FastAPI application entry point.

Run (from the backend folder):
    uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app import __version__
from app.api.routes import router


def create_app() -> FastAPI:
    """Build the FastAPI app. Tests call this to get a fresh app each time."""
    app = FastAPI(
        title="Day Trading Dashboard API",
        version=__version__,
        description="Local API for the Day Trading Dashboard.",
    )
    app.include_router(router)
    return app


app = create_app()
