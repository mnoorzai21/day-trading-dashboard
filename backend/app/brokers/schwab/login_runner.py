"""Runs the Schwab browser login from the app (the "Renew" button), one at a time.

The login blocks until you finish on Schwab's page (or it times out), so it runs in a thread.
After a successful login, `on_success` runs: the app uses it to restart the live feed, which
stops for good when its old login expires.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Literal

from app.brokers.schwab.auth import login

logger = logging.getLogger(__name__)

LoginState = Literal["idle", "waiting", "done", "error"]


def _login_without_terminal() -> object:
    return login(interactive=False)


class LoginRunner:
    """Starts a browser login and remembers how the last one went."""

    def __init__(
        self,
        login_fn: Callable[[], object] = _login_without_terminal,
        on_success: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._login = login_fn
        self._on_success = on_success
        self._task: asyncio.Task[None] | None = None
        self.state: LoginState = "idle"
        self.error: str | None = None

    def start(self) -> bool:
        """Start a login unless one is already waiting. Returns False if one is."""
        if self._task is not None and not self._task.done():
            return False
        self.state, self.error = "waiting", None
        self._task = asyncio.create_task(self._run(), name="schwab-login")
        return True

    async def finished(self) -> None:
        """Wait for the current login, if any (used by tests)."""
        if self._task is not None:
            await self._task

    async def _run(self) -> None:
        try:
            await asyncio.to_thread(self._login)
        except Exception as exc:
            logger.warning("Schwab login from the app failed", exc_info=True)
            self.state, self.error = "error", str(exc) or type(exc).__name__
            return
        self.state = "done"
        if self._on_success is not None:
            try:
                await self._on_success()
            except Exception:
                logger.exception(
                    "Restarting the live feed after the Schwab login failed")
