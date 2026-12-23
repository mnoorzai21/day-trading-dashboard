"""Keys in the system's credential store: the Windows Credential Manager or the macOS Keychain.

The packaged desktop app keeps its API keys here instead of a .env file (it sets
DASHBOARD_USE_KEYRING=1). The API reports whether a key is set, never its value.
"""

import logging
import os
from collections.abc import Mapping

import keyring
from keyring.errors import PasswordDeleteError

logger = logging.getLogger(__name__)

SERVICE = "com.mnoorzai21.daytradingdashboard"  # the app's identifier
ENABLE_ENV = "DASHBOARD_USE_KEYRING"

# Settings fields stored here: the secrets, plus the SEC contact the app has no .env for
KEYS = (
    "schwab_app_key",
    "schwab_app_secret",
    "alpaca_api_key",
    "alpaca_api_secret",
    "massive_api_key",
    "sec_user_agent",
)


def enabled() -> bool:
    """True in the packaged desktop app; development keeps using .env."""
    return os.environ.get(ENABLE_ENV) == "1"


def read_all() -> dict[str, str]:
    """Every stored value by settings field (unset ones left out); nothing if the store fails."""
    values: dict[str, str] = {}
    for name in KEYS:
        try:
            value = keyring.get_password(SERVICE, name)
        except Exception:
            logger.warning(
                "Could not read the credential store", exc_info=True)
            return {}
        if value:
            values[name] = value
    return values


def save(values: Mapping[str, str]) -> None:
    """Store each value; an empty value removes that key."""
    for name, value in values.items():
        if name not in KEYS:
            raise ValueError(f"Unknown key: {name}")
        if value:
            keyring.set_password(SERVICE, name, value)
        else:
            try:
                keyring.delete_password(SERVICE, name)
            except PasswordDeleteError:
                pass  # wasn't set
