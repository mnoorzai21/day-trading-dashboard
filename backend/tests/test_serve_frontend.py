from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


def _built_frontend(folder: Path) -> Path:
    (folder / "index.html").write_text("<h1>Day Trading Dashboard</h1>", encoding="utf-8")
    (folder / "assets").mkdir()
    (folder / "assets" / "app.js").write_text("console.log('hi')", encoding="utf-8")
    return folder


def test_serves_the_built_frontend_next_to_the_api(tmp_path: Path) -> None:
    app = create_app(run_migrations=False,
                     frontend_dist=_built_frontend(tmp_path))
    # no `with`: the live feed and scanner don't start
    client = TestClient(app)

    page = client.get("/")
    script = client.get("/assets/app.js")
    health = client.get("/health")

    assert page.status_code == 200
    assert "Day Trading Dashboard" in page.text
    assert script.status_code == 200
    # API still first
    assert health.headers["content-type"].startswith("application/json")


def test_serves_nothing_at_the_root_without_a_build(monkeypatch: pytest.MonkeyPatch) -> None:
    # whatever this terminal has set
    monkeypatch.delenv("FRONTEND_DIST", raising=False)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(run_migrations=False))
        assert client.get("/").status_code == 404
    finally:
        get_settings.cache_clear()  # the next test reads the settings fresh


def test_the_served_app_may_open_websockets() -> None:
    from app.config import Settings

    origins = Settings(_env_file=None).allowed_origin_list

    assert "http://127.0.0.1:8000" in origins
    assert "http://localhost:8000" in origins
