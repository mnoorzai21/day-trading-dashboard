"""When "today's news" starts: 4:00 AM New York time, when pre-market trading opens."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
DAY_STARTS_AT = time(4, 0)


def news_day_start(now: datetime) -> datetime:
    """The latest 4:00 AM New York time at or before `now`, in UTC."""
    local = now.astimezone(NEW_YORK)
    start = datetime.combine(local.date(), DAY_STARTS_AT, tzinfo=NEW_YORK)
    if local < start:  # between midnight and 4 AM: still the previous trading day's news
        start -= timedelta(days=1)
    return start.astimezone(UTC)