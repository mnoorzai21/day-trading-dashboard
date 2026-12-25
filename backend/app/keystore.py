"""Keys in the system's credential store: the Windows Credential Manager or the macOS Keychain.

The packaged desktop app keeps its API keys here instead of a .env file (it sets
DASHBOARD_USE_KEYRING=1). The API reports whether a key is set, never its value.

Reading can wait on the system: macOS may ask the user to allow Keychain access. So the keys
are read once per run, in a thread, with a time limit; the server never waits forever.
"""

import logging
import os
import threading
from collections.abc import Mapping

import keyring
from keyring.errors import PasswordDeleteError

logger = logging.getLogger(__name__)

SERVICE = "com.mnoorzai21.daytradingdashboard"  # the app's identifier
ENABLE_ENV = "DASHBOARD_USE_KEYRING"
READ_TIMEOUT_SECONDS = 60.0  # time to answer a Keychain prompt

# Settings fields stored here: the secrets, plus the SEC contact the app has no .env for
KEYS = (
    "schwab_app_key",
    "schwab_app_secret",
    "alpaca_api_key",
    "alpaca_api_secret",
    "massive_api_key",
    "sec_user_agent",
)

# the values read this run (None = not read yet)
_cache: dict[str, str] | None = None
_lock = threading.Lock()


def enabled() -> bool:
    """True in the packaged desktop app; development keeps using .env."""
    return os.environ.get(ENABLE_ENV) == "1"


def _read_store() -> dict[str, str]:
    values: dict[str, str] = {}
    for name in KEYS:
        value = keyring.get_password(SERVICE, name)
        if value:
            values[name] = value
    return values


def read_all() -> dict[str, str]:
    """Every stored value by settings field (unset ones left out).

    Read once per run. If the store fails or doesn't answer in time (e.g. a Keychain prompt
    nobody has answered), this returns nothing and the app falls back to .env files.
    """
    global _cache
    with _lock:
        if _cache is not None:
            return dict(_cache)
        outcome: dict[str, dict[str, str]] = {}

        def read() -> None:
            try:
                outcome["values"] = _read_store()
            except Exception:
                logger.warning(
                    "Could not read the credential store", exc_info=True)

        worker = threading.Thread(
            target=read, name="keystore-read", daemon=True)
        worker.start()
        worker.join(READ_TIMEOUT_SECONDS)
        if worker.is_alive():
            logger.warning(
                "The credential store didn't answer in %.0f s (is a Keychain prompt waiting?)",
                READ_TIMEOUT_SECONDS,
            )
            return {}
        if "values" not in outcome:
            return {}  # failed: try again on the next read
        _cache = outcome["values"]
        return dict(_cache)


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
        with _lock:
            if _cache is not None:
                if value:
                    _cache[name] = value
                else:
                    _cache.pop(name, None)
