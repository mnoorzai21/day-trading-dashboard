"""Schwab OAuth: browser login, loading saved tokens, and refresh-token expiry tracking.

Schwab issues two tokens:
- an access token (about 30 minutes), refreshed automatically by schwab-py
- a refresh token (about 7 days); after it expires, a new browser login is required
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from schwab import auth as schwab_auth

from app import keystore
from app.config import Settings, get_settings

REFRESH_TOKEN_LIFETIME = timedelta(days=7)
LOGIN_COMMAND = "python -m app.brokers.schwab.login"


def _login_hint() -> str:
    """How to log in: the app's Renew button, or the command in development."""
    return "click Renew at the top of the app" if keystore.enabled() else f"run: {LOGIN_COMMAND}"


class SchwabAuthError(Exception):
    """Raised when Schwab credentials or tokens are missing or unusable."""


@dataclass(frozen=True)
class TokenStatus:
    """When the saved login was created and when it expires."""

    created_at: datetime
    expires_at: datetime
    now: datetime

    @property
    def time_left(self) -> timedelta:
        return max(self.expires_at - self.now, timedelta(0))

    @property
    def is_expired(self) -> bool:
        return self.now >= self.expires_at

    def expires_soon(self, warning: timedelta) -> bool:
        return not self.is_expired and self.time_left <= warning


def read_token_status(token_file: Path, now: datetime | None = None) -> TokenStatus | None:
    """Return the token's age and expiry, or None if no token has been saved yet."""
    if not token_file.exists():
        return None
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SchwabAuthError(
            f"Cannot read Schwab token file: {token_file.name}") from exc

    timestamp = data.get("creation_timestamp")
    if timestamp is not None:
        created_at = datetime.fromtimestamp(float(timestamp), UTC)
    else:
        created_at = datetime.fromtimestamp(token_file.stat().st_mtime, UTC)

    return TokenStatus(
        created_at=created_at,
        expires_at=created_at + REFRESH_TOKEN_LIFETIME,
        now=now or datetime.now(UTC),
    )


def _credentials(settings: Settings) -> tuple[str, str]:
    key = settings.schwab_app_key.get_secret_value()
    secret = settings.schwab_app_secret.get_secret_value()
    if not key or not secret:
        if keystore.enabled():
            raise SchwabAuthError(
                "Enter your Schwab app key and secret in ⚙ Settings.")
        raise SchwabAuthError(
            "Set SCHWAB_APP_KEY and SCHWAB_APP_SECRET in your .env file.")
    return key, secret


def login(settings: Settings | None = None, interactive: bool = True):
    """Open the browser to log in to Schwab and save a new token file.

    interactive=False opens the browser at once instead of waiting for ENTER in a terminal:
    the app's "Renew" button has no terminal.
    """
    settings = settings or get_settings()
    key, secret = _credentials(settings)
    token_file = settings.schwab_token_file
    token_file.parent.mkdir(parents=True, exist_ok=True)
    return schwab_auth.client_from_login_flow(
        key, secret, settings.schwab_callback_url, str(token_file), interactive=interactive
    )


def load_client(settings: Settings | None = None):
    """Create an async Schwab client from the saved token, or explain how to log in."""
    settings = settings or get_settings()
    key, secret = _credentials(settings)
    status = read_token_status(settings.schwab_token_file)
    if status is None:
        raise SchwabAuthError(f"No Schwab login found: {_login_hint()}")
    if status.is_expired:
        raise SchwabAuthError(f"Your Schwab login has expired: {_login_hint()}")
    return schwab_auth.client_from_token_file(
        str(settings.schwab_token_file), key, secret, asyncio=True
    )
