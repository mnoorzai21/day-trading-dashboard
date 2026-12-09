"""Async rate limiter: at most N calls per time window; extra callers wait their turn."""

import asyncio
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class RateLimiter:
    """Sliding-window limiter, e.g. RateLimiter(110, 60) allows 110 calls per 60 seconds.

    Each call reserves a time slot. When the window is full, the caller waits until the
    oldest call in the window is `period` seconds old. Callers are served in order.
    """

    def __init__(
        self,
        max_calls: int,
        period: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if max_calls <= 0 or period <= 0:
            raise ValueError("max_calls and period must be positive")
        self.max_calls = max_calls
        self.period = period
        self._clock = clock
        self._sleep = sleep
        # reserved call times, oldest first
        self._slots: deque[float] = deque()

    async def acquire(self) -> None:
        """Wait (if needed) until a call is allowed, then take the slot."""
        now = self._clock()
        while self._slots and self._slots[0] <= now - self.period:
            self._slots.popleft()  # outside the window: no longer counts

        if len(self._slots) < self.max_calls:
            self._slots.append(now)
            return

        start = self._slots[-self.max_calls] + self.period
        self._slots.append(start)
        wait = start - now
        logger.info("Rate limit reached; waiting %.1f seconds", wait)
        await self._sleep(wait)
