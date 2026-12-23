"""The app's keys: which are set, and saving new ones to the credential store.

Values go in, never out: the API answers only whether each key is set.
"""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from app import keystore
from app.config import Settings, get_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


class KeysStatus(BaseModel):
    # where saving goes / keys come from
    stored_in: Literal["credential_store", "env_file"]
    keys: dict[str, bool]  # e.g. {"schwab_app_key": true}


class KeysUpdate(BaseModel):
    values: dict[str, str]  # only the keys to change; "" removes one


def _is_set(settings: Settings, name: str) -> bool:
    value = getattr(settings, name)
    text = value.get_secret_value() if isinstance(value, SecretStr) else str(value)
    return bool(text.strip())


@router.get("/keys", response_model=KeysStatus)
def keys_status() -> KeysStatus:
    settings = get_settings()
    return KeysStatus(
        stored_in="credential_store" if keystore.enabled() else "env_file",
        keys={name: _is_set(settings, name) for name in keystore.KEYS},
    )


@router.put("/keys", response_model=KeysStatus)
def update_keys(update: KeysUpdate) -> KeysStatus:
    if not keystore.enabled():
        raise HTTPException(
            409, "In development, keys come from the .env file")
    unknown = sorted(set(update.values) - set(keystore.KEYS))
    if unknown:
        raise HTTPException(422, f"Unknown keys: {', '.join(unknown)}")
    keystore.save({name: value.strip()
                  for name, value in update.values.items()})
    get_settings.cache_clear()  # the next read sees the new keys
    return keys_status()
