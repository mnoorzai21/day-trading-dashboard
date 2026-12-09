from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import ROOT_DIR, Settings


def test_defaults():
    settings = Settings(_env_file=None)
    assert settings.market_timezone == "America/New_York"
    assert settings.display_timezone == ""
    assert settings.risk_per_trade_pct == 0.5
    assert settings.max_daily_loss_r == 3


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("RISK_PER_TRADE_PCT", "1.0")
    monkeypatch.setenv("SCHWAB_APP_KEY", "abc123")
    settings = Settings(_env_file=None)
    assert settings.risk_per_trade_pct == 1.0
    assert settings.schwab_app_key.get_secret_value() == "abc123"


def test_secrets_are_hidden_when_printed(monkeypatch):
    monkeypatch.setenv("SCHWAB_APP_SECRET", "super-secret")
    settings = Settings(_env_file=None)
    assert "super-secret" not in repr(settings)


def test_relative_database_path_resolves_from_repo_root():
    settings = Settings(
        _env_file=None, database_path=Path("data/test.sqlite3"))
    assert settings.database_file == ROOT_DIR / "data" / "test.sqlite3"


@pytest.mark.parametrize("bad_value", ["0", "-1", "50"])
def test_invalid_risk_is_rejected(monkeypatch, bad_value):
    monkeypatch.setenv("RISK_PER_TRADE_PCT", bad_value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_live_symbols_combine_lists_without_duplicates():
    settings = Settings(_env_file=None, watchlist="SPY,AAPL",
                        market_context="SPY,QQQ,$VIX")
    assert settings.live_symbols == ["SPY", "AAPL", "QQQ", "$VIX"]
