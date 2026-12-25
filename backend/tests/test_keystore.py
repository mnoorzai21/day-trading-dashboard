from collections.abc import Iterator

import keyring
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError

from app import keystore
from app.api.settings import router
from app.config import Settings, get_settings


class MemoryKeyring(KeyringBackend):
    """A credential store in memory, so tests never touch the real one."""

    priority = 1  # type: ignore[assignment]

    def __init__(self) -> None:
        super().__init__()
        self.store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if (service, username) not in self.store:
            raise PasswordDeleteError("not set")
        del self.store[(service, username)]


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> Iterator[MemoryKeyring]:
    previous = keyring.get_keyring()
    memory = MemoryKeyring()
    keyring.set_keyring(memory)
    monkeypatch.setenv(keystore.ENABLE_ENV, "1")
    monkeypatch.setattr(keystore, "_cache", None)
    get_settings.cache_clear()
    yield memory
    keyring.set_keyring(previous)
    get_settings.cache_clear()


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_the_desktop_app_reads_keys_from_the_store(store: MemoryKeyring) -> None:
    store.set_password(keystore.SERVICE, "schwab_app_key", "from-the-vault")

    assert Settings(
        _env_file=None).schwab_app_key.get_secret_value() == "from-the-vault"


def test_development_ignores_the_store(
    store: MemoryKeyring, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.set_password(keystore.SERVICE, "schwab_app_key", "from-the-vault")
    monkeypatch.delenv(keystore.ENABLE_ENV)

    assert Settings(_env_file=None).schwab_app_key.get_secret_value() == ""


def test_saving_a_key_reports_it_set_but_never_returns_it(store: MemoryKeyring) -> None:
    response = _client().put("/api/settings/keys",
                             json={"values": {"alpaca_api_key": "k1"}})

    assert response.status_code == 200
    assert response.json()["stored_in"] == "credential_store"
    assert response.json()["keys"]["alpaca_api_key"] is True
    assert "k1" not in response.text
    assert store.get_password(keystore.SERVICE, "alpaca_api_key") == "k1"


def test_unknown_keys_are_refused(store: MemoryKeyring) -> None:
    response = _client().put("/api/settings/keys",
                             json={"values": {"password": "x"}})

    assert response.status_code == 422


def test_development_saves_nothing(
    store: MemoryKeyring, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(keystore.ENABLE_ENV)

    response = _client().put("/api/settings/keys",
                             json={"values": {"alpaca_api_key": "k1"}})

    assert response.status_code == 409
    assert store.store == {}


def test_a_store_that_never_answers_does_not_hang_the_app(
    store: MemoryKeyring, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    blocked = threading.Event()

    def wait_forever(service: str, username: str) -> str | None:
        blocked.wait(5)  # like an unanswered Keychain prompt
        return None

    monkeypatch.setattr(store, "get_password", wait_forever)
    monkeypatch.setattr(keystore, "READ_TIMEOUT_SECONDS", 0.1)

    assert keystore.read_all() == {}
    blocked.set()
