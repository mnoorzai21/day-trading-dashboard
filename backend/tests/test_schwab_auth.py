import json
import os
from datetime import UTC, datetime, timedelta

import pytest

from app.brokers.schwab import auth
from app.brokers.schwab.auth import SchwabAuthError, load_client, read_token_status
from app.config import Settings

CREATED = datetime(2026, 12, 8, 18, 0, tzinfo=UTC)


def write_token(path, created=CREATED):
    data = {"creation_timestamp": created.timestamp(), "token": {}}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def make_settings(tmp_path, key="test-key", secret="test-secret"):
    return Settings(
        _env_file=None,
        schwab_app_key=key,
        schwab_app_secret=secret,
        schwab_token_path=tmp_path / "token.json",
    )


# Token status
def test_no_token_file_means_not_logged_in(tmp_path):
    assert read_token_status(tmp_path / "missing.json") is None


def test_token_expires_seven_days_after_creation(tmp_path):
    token = write_token(tmp_path / "token.json")
    status = read_token_status(token, now=CREATED + timedelta(days=1))
    assert status.expires_at == CREATED + timedelta(days=7)
    assert status.time_left == timedelta(days=6)
    assert not status.is_expired


def test_token_expires_soon_inside_warning_window(tmp_path):
    token = write_token(tmp_path / "token.json")
    status = read_token_status(
        token, now=CREATED + timedelta(days=6, hours=12))
    assert status.expires_soon(timedelta(hours=24))
    assert not status.is_expired


def test_token_is_expired_after_seven_days(tmp_path):
    token = write_token(tmp_path / "token.json")
    status = read_token_status(token, now=CREATED + timedelta(days=8))
    assert status.is_expired
    assert status.time_left == timedelta(0)
    assert not status.expires_soon(timedelta(hours=24))


def test_uses_file_time_when_timestamp_is_missing(tmp_path):
    token = tmp_path / "token.json"
    token.write_text(json.dumps({"token": {}}), encoding="utf-8")
    os.utime(token, (CREATED.timestamp(), CREATED.timestamp()))
    assert read_token_status(token).created_at == CREATED


def test_unreadable_token_file_raises_clear_error(tmp_path):
    token = tmp_path / "token.json"
    token.write_text("not json", encoding="utf-8")
    with pytest.raises(SchwabAuthError, match="Cannot read"):
        read_token_status(token)


# Loading the client
def test_load_client_requires_credentials(tmp_path):
    with pytest.raises(SchwabAuthError, match="SCHWAB_APP_KEY"):
        load_client(make_settings(tmp_path, key=""))


def test_load_client_requires_a_saved_login(tmp_path):
    with pytest.raises(SchwabAuthError, match="No Schwab login"):
        load_client(make_settings(tmp_path))


def test_load_client_rejects_an_expired_login(tmp_path):
    settings = make_settings(tmp_path)
    write_token(settings.schwab_token_file,
                created=datetime.now(UTC) - timedelta(days=8))
    with pytest.raises(SchwabAuthError, match="expired"):
        load_client(settings)


def test_load_client_uses_saved_token_with_async_client(tmp_path, monkeypatch):
    settings = make_settings(tmp_path)
    write_token(settings.schwab_token_file, created=datetime.now(UTC))
    calls = {}

    def fake_client_from_token_file(token_path, api_key, app_secret, asyncio=False):
        calls.update(token_path=token_path, api_key=api_key, asyncio=asyncio)
        return "fake-client"

    monkeypatch.setattr(
        auth.schwab_auth, "client_from_token_file", fake_client_from_token_file)

    assert load_client(settings) == "fake-client"
    assert calls == {
        "token_path": str(settings.schwab_token_file),
        "api_key": "test-key",
        "asyncio": True,
    }
