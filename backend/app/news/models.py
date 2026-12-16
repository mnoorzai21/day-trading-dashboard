"""A news article, parsed from Alpaca's news messages (stream and REST share one shape)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class NewsItem:
    # Alpaca's article id: the same article can arrive twice (stream and catch-up)
    id: int
    headline: str
    source: str  # e.g. "benzinga"
    url: str | None
    created_at: datetime  # UTC
    # the stocks it's about, upper case, in Alpaca's order
    symbols: tuple[str, ...]


def parse_news(message: Mapping[str, Any]) -> NewsItem | None:
    """One Alpaca news object -> NewsItem, or None if it lacks an id, headline or time."""
    try:
        news_id = int(message["id"])
        headline = str(message["headline"]).strip()
        created_at = datetime.fromisoformat(str(message["created_at"]))
    except (KeyError, TypeError, ValueError):
        return None
    if not headline:
        return None
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    symbols = tuple(
        dict.fromkeys(s.strip().upper()
                      for s in message.get("symbols") or [] if s and s.strip())
    )
    return NewsItem(
        id=news_id,
        headline=headline,
        source=str(message.get("source") or ""),
        url=message.get("url") or None,
        created_at=created_at.astimezone(UTC),
        symbols=symbols,
    )
