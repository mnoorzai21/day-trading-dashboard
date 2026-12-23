from pathlib import Path

from fastapi.testclient import TestClient

from app.config import ROOT_DIR, Settings
from app.main import app


def test_files_stay_in_the_repo_by_default() -> None:
    settings = Settings(_env_file=None)

    assert settings.database_file == ROOT_DIR / "data" / "dashboard.sqlite3"
    assert settings.schwab_token_file == ROOT_DIR / "data" / "schwab_token.json"


def test_dashboard_home_moves_the_files(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, dashboard_home=tmp_path)

    assert settings.database_file == tmp_path / "data" / "dashboard.sqlite3"
    assert settings.schwab_token_file == tmp_path / "data" / "schwab_token.json"


def test_absolute_paths_stay_as_they_are(tmp_path: Path) -> None:
    db = tmp_path / "elsewhere.sqlite3"
    settings = Settings(_env_file=None, dashboard_home=Path(
        "/ignored"), database_path=db)

    assert settings.database_file == db


def test_the_desktop_window_may_call_the_api() -> None:
    # no `with`: the live feed and scanner don't start
    client = TestClient(app)

    response = client.options(
        "/health",
        headers={"Origin": "tauri://localhost",
                 "Access-Control-Request-Method": "GET"},
    )

    assert response.headers["access-control-allow-origin"] == "tauri://localhost"
