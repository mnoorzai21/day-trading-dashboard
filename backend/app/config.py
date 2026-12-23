"""Application settings loaded from environment variables and the .env file."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from app import keystore

# backend/app/config.py -> repo root is two folders up
ROOT_DIR = Path(__file__).resolve().parents[2]

def _env_files() -> tuple[Path, ...]:
    """.env files to read: the repo's (development), then DASHBOARD_HOME's (the desktop app).

    A later file wins. Until the keys move to the system's credential store, the packaged
    app reads its keys from a .env in its own data folder.
    """
    files = [ROOT_DIR / ".env"]
    home = os.environ.get("DASHBOARD_HOME")
    if home:
        files.append(Path(home) / ".env")
    return tuple(files)


class KeystoreSettingsSource(PydanticBaseSettingsSource):
    """Settings from the system's credential store (only in the packaged desktop app)."""

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False  # unused: __call__ returns all values at once

    def __call__(self) -> dict[str, Any]:
        return keystore.read_all() if keystore.enabled() else {}


class Settings(BaseSettings):
    """All app settings. Values come from environment variables or .env (repo root)."""

    model_config = SettingsConfigDict(
        env_file=_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Order = priority: arguments, environment, the credential store, then .env files
        return (
            init_settings,
            env_settings,
            KeystoreSettingsSource(settings_cls),
            dotenv_settings,
            file_secret_settings,
        )

    # Schwab Trader API
    schwab_app_key: SecretStr = SecretStr("")
    schwab_app_secret: SecretStr = SecretStr("")
    schwab_callback_url: str = "https://127.0.0.1:8182"
    schwab_token_path: Path = Path("data/schwab_token.json")
    schwab_login_warning_hours: float = Field(default=24, gt=0)
    schwab_requests_per_minute: int = Field(default=110, gt=0, le=120)

    # Alpaca paper trading
    alpaca_api_key: SecretStr = SecretStr("")
    alpaca_api_secret: SecretStr = SecretStr("")

    # Massive (formerly Polygon.io): float data
    massive_api_key: SecretStr = SecretStr("")

    # App
    # Market sessions are always defined in New York time. Timestamps are stored in UTC.
    market_timezone: str = "America/New_York"
    # Empty = show times in this computer's local time zone (follows the device).
    display_timezone: str = ""
    database_path: Path = Path("data/dashboard.sqlite3")
    # Where relative paths (database, Schwab token) live. Empty = the repo root (development);
    # the desktop app sets it to the user's app-data folder.
    dashboard_home: Path | None = None
    # The built frontend (frontend/dist) to serve at "/". Empty = don't serve it (development
    # uses Vite). The desktop app sets it; relative paths resolve from the repo root.
    frontend_dist: Path | None = None

    # Risk defaults
    risk_per_trade_pct: float = Field(default=0.5, gt=0, le=5)
    max_daily_loss_r: float = Field(default=3, gt=0)

    # Live feed and dashboard
    watchlist: str = "SPY,QQQ,AAPL,TSLA"
    market_context: str = "SPY,QQQ,IWM,$VIX"
    live_feed_enabled: bool = True
    allowed_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"  # Vite in development
        # the backend serving the built app
        "http://localhost:8000,http://127.0.0.1:8000,"
        "tauri://localhost,http://tauri.localhost"  # the desktop window
    )

    # SEC EDGAR
    sec_user_agent: str = "Day Trading Dashboard contact@example.com"

    @property
    def home(self) -> Path:
        """The folder relative paths resolve from: DASHBOARD_HOME, or the repo root."""
        return self.dashboard_home or ROOT_DIR

    @property
    def database_file(self) -> Path:
        """Absolute path to the SQLite file. Relative paths resolve from `home`."""
        path = self.database_path
        return path if path.is_absolute() else self.home / path

    @property
    def schwab_token_file(self) -> Path:
        """Absolute path to the Schwab token file. Relative paths resolve from `home`."""
        path = self.schwab_token_path
        return path if path.is_absolute() else self.home / path

    @property
    def frontend_dist_dir(self) -> Path | None:
        """Absolute path to the built frontend, or None when it isn't served."""
        path = self.frontend_dist
        if path is None:
            return None
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def watchlist_symbols(self) -> list[str]:
        """Watchlist as uppercase symbols, e.g. ["SPY", "QQQ"]."""
        return [s.strip().upper() for s in self.watchlist.split(",") if s.strip()]

    @property
    def market_context_symbols(self) -> list[str]:
        """Index and ETF symbols for the market context bar."""
        return [s.strip().upper() for s in self.market_context.split(",") if s.strip()]

    @property
    def live_symbols(self) -> list[str]:
        """Everything the live feed streams: watchlist plus market context, without duplicates."""
        return list(dict.fromkeys(self.watchlist_symbols + self.market_context_symbols))

    @property
    def allowed_origin_list(self) -> list[str]:
        """Web origins allowed to call the API and connect to the live WebSocket."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return one shared Settings instance."""
    return Settings()
