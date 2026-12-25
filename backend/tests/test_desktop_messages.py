from pathlib import Path

import pytest

from app import keystore
from app.brokers.schwab.auth import SchwabAuthError, _credentials, load_client
from app.config import Settings


@pytest.fixture
def desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    """The packaged app, with an empty credential store (never the real one)."""
    monkeypatch.setenv(keystore.ENABLE_ENV, "1")
    monkeypatch.setattr(keystore, "_cache", {})


@pytest.mark.usefixtures("desktop")
def test_the_app_says_where_to_enter_the_keys() -> None:
    with pytest.raises(SchwabAuthError, match="Settings"):
        _credentials(Settings(_env_file=None))


@pytest.mark.usefixtures("desktop")
def test_the_app_says_to_click_renew(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        schwab_app_key="key",
        schwab_app_secret="secret",
        schwab_token_path=tmp_path / "no-token-yet.json",
    )

    with pytest.raises(SchwabAuthError, match="click Renew"):
        load_client(settings)
