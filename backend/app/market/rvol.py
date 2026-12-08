"""Time-of-day relative volume (RVol).

RVol compares today's volume so far in the current session with the average volume
traded by the same minute of that session over recent days:
    RVol = today's session volume / average session volume by this minute
"""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, time
from decimal import Decimal
from itertools import accumulate
from typing import Self

from app.brokers.models import Bar
from app.market.sessions import Session, current_session, to_market_time, trade_date

# Sessions with a fixed start time (overnight crosses midnight, so it is not profiled)
SESSION_STARTS = {
    Session.PRE_MARKET: time(4, 0),
    Session.REGULAR: time(9, 30),
    Session.AFTER_HOURS: time(16, 0),
}
SESSION_MINUTES = {
    Session.PRE_MARKET: 330,  # 4:00 - 9:30 AM ET
    Session.REGULAR: 390,  # 9:30 AM - 4:00 PM ET
    Session.AFTER_HOURS: 240,  # 4:00 - 8:00 PM ET
}


def session_minute(session: Session, moment: datetime) -> int | None:
    """Minutes since the session started (0 = first minute), or None outside it."""
    start = SESSION_STARTS.get(session)
    if start is None:
        return None
    local = to_market_time(moment)
    session_start = local.replace(
        hour=start.hour, minute=start.minute, second=0, microsecond=0)
    minute = int((local - session_start).total_seconds() // 60)
    return minute if 0 <= minute < SESSION_MINUTES[session] else None


class VolumeProfile:
    """Average cumulative volume by minute of each session, built from past days' 1-minute bars."""

    def __init__(self, averages: dict[Session, list[float]], days: dict[Session, int]) -> None:
        self._averages = averages
        self._days = days

    @classmethod
    def from_bars(cls, bars: Iterable[Bar]) -> Self:
        # (trading day, session) -> {minute: volume traded in that minute}
        per_day: dict[tuple[date, Session], dict[int, int]] = defaultdict(dict)
        for bar in bars:
            session = current_session(bar.start)
            minute = session_minute(session, bar.start)
            if minute is None:
                continue
            minutes = per_day[(trade_date(bar.start), session)]
            minutes[minute] = minutes.get(minute, 0) + bar.volume

        totals: dict[Session, list[int]] = {}
        days: dict[Session, int] = defaultdict(int)
        for (_, session), minutes in per_day.items():
            length = SESSION_MINUTES[session]
            cumulative = list(accumulate(minutes.get(m, 0)
                              for m in range(length)))
            previous = totals.get(session, [0] * length)
            totals[session] = [a + b for a,
                               b in zip(previous, cumulative, strict=True)]
            days[session] += 1

        averages = {s: [total / days[s]
                        for total in totals[s]] for s in totals}
        return cls(averages, dict(days))

    def days(self, session: Session) -> int:
        """How many past days the profile for this session is based on."""
        return self._days.get(session, 0)

    def expected_volume(self, session: Session, minute: int | None) -> float | None:
        """Average cumulative volume by the end of this minute of the session."""
        averages = self._averages.get(session)
        if averages is None or minute is None:
            return None
        return averages[minute]

    def rvol(self, session: Session, moment: datetime, volume: int) -> Decimal | None:
        """Today's session volume relative to normal for this time of day."""
        expected = self.expected_volume(
            session, session_minute(session, moment))
        if not expected:
            return None
        return Decimal(str(round(volume / expected, 2)))
