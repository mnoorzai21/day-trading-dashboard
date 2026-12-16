"""Connects a broker's live stream to the metrics engine, the live state and the book hub."""

import logging
from collections.abc import Sequence
from contextlib import aclosing
from datetime import UTC, datetime, timedelta

from app.brokers.base import BrokerAdapter, BrokerError
from app.brokers.models import OrderBook, Timeframe
from app.live.books import BookHub
from app.live.state import LiveState
from app.live.tape import TapeHub
from app.market.metrics import MetricsEngine
from app.market.rvol import VolumeProfile
from app.market.sessions import trade_date
from app.market.tape import TapeBuilder

logger = logging.getLogger(__name__)

LOOKBACK_DAYS = 14  # calendar days of 1-minute bars (about 10 trading days)


async def prepare_metrics(
    broker: BrokerAdapter,
    engine: MetricsEngine,
    symbols: Sequence[str],
    now: datetime | None = None,
) -> None:
    """Build each symbol's volume profile from past days and seed today's metrics."""
    now = now or datetime.now(UTC)
    today = trade_date(now)
    for symbol in symbols:
        try:
            bars = await broker.get_history(
                symbol, Timeframe.MINUTE_1, now -
                timedelta(days=LOOKBACK_DAYS), now
            )
        except BrokerError as exc:
            logger.warning("Could not load history for %s: %s", symbol, exc)
            continue
        tracker = engine.tracker(symbol)
        tracker.volume_profile = VolumeProfile.from_bars(
            bar for bar in bars if trade_date(bar.start) < today
        )
        # Replay the previous trading day too, so its VWAP and range can carry over
        # (they're shown overnight and in pre-market, until today's regular session trades).
        past_days = sorted({trade_date(bar.start) for bar in bars} - {today})
        first_day = past_days[-1] if past_days else today
        tracker.seed_from_bars(
            bar for bar in bars if trade_date(bar.start) >= first_day)


async def run_feed(
    broker: BrokerAdapter,
    engine: MetricsEngine,
    state: LiveState,
    symbols: Sequence[str],
    books: BookHub | None = None,
    tape: TapeHub | None = None,
) -> None:
    """Stream live quotes (and Level 2 books, if a hub is given) and publish them until cancelled.

    Quotes become metrics for the watchlist and, if a tape hub is given, inferred trades for
    Time & Sales; books go to whoever watches that symbol.
    """
    focus = books.focus if books is not None else None
    builder = TapeBuilder()
    async with aclosing(broker.stream_market(symbols, focus)) as events:
        async for event in events:
            if isinstance(event, OrderBook):
                if books is not None:
                    books.publish(event)
                continue
            state.publish(engine.update(event))
            if tape is not None:
                trade = builder.update(event)
                if trade is not None:
                    tape.publish(trade)
