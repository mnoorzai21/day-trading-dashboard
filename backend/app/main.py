"""FastAPI application entry point.

Run (from the backend folder):
    uvicorn app.main:app --reload
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.alerts import router as alerts_router
from app.api.bars import router as bars_router
from app.api.live import router as live_router
from app.api.market import router as market_router
from app.api.news import router as news_router
from app.api.routes import router
from app.api.scanner import router as scanner_router
from app.api.schwab import router as schwab_router
from app.api.settings import router as settings_router
from app.api.watchlist import router as watchlist_router
from app.brokers.schwab.broker import SchwabBroker
from app.brokers.schwab.login_runner import LoginRunner
from app.config import get_settings
from app.live.service import LiveService
from app.live.watchlist import Watchlist, stream_symbols
from app.news.service import NewsService
from app.scanner.service import ScannerService
from app.storage.migrate import migrate
from app.storage.watchlist import WatchlistStore
from app.universe.countries import CountryResolver
from app.universe.filings import FilingsWatcher


def create_app(
    live_service: LiveService | None = None,
    run_migrations: bool = True,
    scanner: ScannerService | None = None,
    news: NewsService | None = None,
    watchlist_store: WatchlistStore | None = None,
    schwab_login: LoginRunner | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    """Build the FastAPI app. Tests pass their own services with stub brokers."""
    service = live_service or LiveService(broker_factory=SchwabBroker)
    scanner_service = scanner or ScannerService(
        broker_factory=SchwabBroker,
        country_lookup=CountryResolver(),
        filings=FilingsWatcher(),
    )
    news_service = news or NewsService()
    # Until the database is ready, the watchlist reads the WATCHLIST setting and saves nothing.
    watchlist = Watchlist(watchlist_store, service)

    async def restart_live_feed() -> None:
        """After a new Schwab login: start the live feed again, so it uses the new token."""
        settings = get_settings()
        if not settings.live_feed_enabled:
            return
        await service.stop()
        service.start(
            stream_symbols(watchlist.symbols(settings),
                           settings.market_context_symbols)
        )

    login_runner = schwab_login or LoginRunner(on_success=restart_live_feed)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        settings = get_settings()
        if run_migrations:
            migrate()
            if watchlist_store is None:
                # Only now does the watchlist table exist, so only now may it be used
                watchlist.attach(WatchlistStore())
        if settings.live_feed_enabled:
            service.start(
                stream_symbols(watchlist.symbols(settings),
                               settings.market_context_symbols)
            )
            scanner_service.start()
            news_service.start()
        try:
            yield
        finally:
            await news_service.stop()
            await scanner_service.stop()
            await service.stop()

    app = FastAPI(
        title="Day Trading Dashboard API",
        version=__version__,
        description="Local API for the Day Trading Dashboard.",
        lifespan=lifespan,
    )

    # The desktop window (tauri://localhost) and the dev server call the API from other origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().allowed_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.state.live = service
    app.state.scanner = scanner_service
    app.state.news = news_service
    app.state.watchlist = watchlist
    app.state.schwab_login = login_runner
    app.include_router(router)
    app.include_router(live_router)
    app.include_router(bars_router)
    app.include_router(scanner_router)
    app.include_router(news_router)
    app.include_router(alerts_router)
    app.include_router(watchlist_router)
    app.include_router(market_router)
    app.include_router(schwab_router)
    app.include_router(settings_router)

    # The desktop app opens the built frontend from here, on the same address as the API, so
    # its relative /api and /ws URLs just work. Mounted last: the API's routes come first.
    dist = frontend_dist or get_settings().frontend_dist_dir
    if dist is not None and (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app


app = create_app()
