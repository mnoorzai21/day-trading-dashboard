from pathlib import Path

import pytest

from app import config
from app.serve import app_data_dir, bundled_frontend


def test_nothing_is_bundled_when_running_from_source() -> None:
    assert bundled_frontend() is None


def test_the_app_keeps_its_data_in_the_users_folder() -> None:
    assert app_data_dir().name == "com.mnoorzai21.daytradingdashboard"


def test_the_desktop_app_reads_keys_from_its_own_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("DASHBOARD_HOME", raising=False)
    assert config._env_files() == (config.ROOT_DIR / ".env",)

    monkeypatch.setenv("DASHBOARD_HOME", str(tmp_path))
    assert config._env_files() == (config.ROOT_DIR / ".env", tmp_path / ".env")
