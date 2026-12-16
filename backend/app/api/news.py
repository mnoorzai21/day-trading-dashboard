"""News for the dashboard: one symbol's recent articles, or the latest for any symbol."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from app.news.catalyst import Tone, classify
from app.news.service import NewsService, NewsStatus

router = APIRouter(tags=["news"])


class NewsItemOut(BaseModel):
    id: int
    headline: str
    source: str
    url: str | None
    created_at: datetime
    symbols: list[str]
    catalyst: str
    catalyst_tone: Tone


class NewsResponse(BaseModel):
    status: NewsStatus
    error: str | None
    items: list[NewsItemOut]


@router.get("/api/news", response_model=NewsResponse)
def get_news(
    request: Request,
    symbol: Annotated[str | None, Query(max_length=12)] = None,
    hours: Annotated[int, Query(ge=1, le=24 * 7)] = 72,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> NewsResponse:
    """A symbol's articles from the last `hours`, or the newest articles for any symbol."""
    news: NewsService = request.app.state.news
    if symbol:
        since = datetime.now(UTC) - timedelta(hours=hours)
        items = news.store.for_symbol(symbol, since, limit)
    else:
        items = news.store.recent(limit)
    return NewsResponse(
        status=news.status,
        error=news.error,
        items=[
            NewsItemOut(
                id=item.id,
                headline=item.headline,
                source=item.source,
                url=item.url,
                created_at=item.created_at,
                symbols=list(item.symbols),
                catalyst=classify(item.headline).kind,
                catalyst_tone=classify(item.headline).tone,
            )
            for item in items
        ],
    )
