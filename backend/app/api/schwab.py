"""Start a Schwab login from the app, and check how it's going."""

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.brokers.schwab.login_runner import LoginRunner, LoginState

router = APIRouter(prefix="/api/schwab", tags=["schwab"])


class LoginOut(BaseModel):
    state: LoginState  # idle, waiting (browser open), done, error
    error: str | None = None


def _runner(request: Request) -> LoginRunner:
    runner: LoginRunner = request.app.state.schwab_login
    return runner


@router.get("/login", response_model=LoginOut)
def login_status(request: Request) -> LoginOut:
    runner = _runner(request)
    return LoginOut(state=runner.state, error=runner.error)


@router.post("/login", response_model=LoginOut, status_code=202)
async def start_login(request: Request) -> LoginOut:
    """Opens Schwab's login page in the browser; a click while one is waiting does nothing."""
    runner = _runner(request)
    runner.start()
    return LoginOut(state=runner.state, error=runner.error)
