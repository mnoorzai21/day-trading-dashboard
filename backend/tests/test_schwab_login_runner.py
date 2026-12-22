import asyncio
import threading

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.schwab import router
from app.brokers.schwab.login_runner import LoginRunner


@pytest.mark.asyncio
async def test_a_login_restarts_the_feed() -> None:
    restarts: list[str] = []

    async def restart() -> None:
        restarts.append("feed")

    runner = LoginRunner(login_fn=lambda: None, on_success=restart)

    assert runner.start() is True
    assert runner.state == "waiting"
    await runner.finished()

    assert runner.state == "done"
    assert restarts == ["feed"]


@pytest.mark.asyncio
async def test_a_failed_login_says_why_and_restarts_nothing() -> None:
    restarts: list[str] = []

    async def restart() -> None:
        restarts.append("feed")

    def fail() -> None:
        raise TimeoutError("Timed out waiting for the Schwab login")

    runner = LoginRunner(login_fn=fail, on_success=restart)
    runner.start()
    await runner.finished()

    assert runner.state == "error"
    assert runner.error == "Timed out waiting for the Schwab login"
    assert restarts == []


@pytest.mark.asyncio
async def test_only_one_login_at_a_time() -> None:
    release = threading.Event()
    runner = LoginRunner(login_fn=lambda: release.wait(5))

    assert runner.start() is True
    await asyncio.sleep(0)
    assert runner.start() is False  # a second click while the browser is open
    release.set()
    await runner.finished()
    assert runner.state == "done"


def test_the_api_starts_a_login_and_reports_it() -> None:
    app = FastAPI()
    app.include_router(router)
    app.state.schwab_login = LoginRunner(login_fn=lambda: None)

    with TestClient(app) as client:
        assert client.get(
            "/api/schwab/login").json() == {"state": "idle", "error": None}
        started = client.post("/api/schwab/login")

    assert started.status_code == 202
    assert started.json()["state"] in ("waiting", "done")
