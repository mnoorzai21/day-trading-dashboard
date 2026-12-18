"""Which stocks match a set of criteria right now. Pure functions: no network, no database."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from app.brokers.models import Quote

_CENT = Decimal("0.01")

# A 6.5-hour regular day has 78 five-minute slices: a "normal 5 minutes" is 1/78 of a day.
FIVE_MINUTE_SLICES = 78

# "today": an article since 4:00 AM ET. "3d": an article in the last 3 days (any age).
NewsRule = Literal["today", "3d"]


@dataclass(frozen=True)
class Criteria:
    """Filters; None means "don't filter on this"."""

    min_price: Decimal | None = None
    max_price: Decimal | None = None
    min_change_pct: Decimal | None = None
    min_volume: int | None = None
    min_rvol: Decimal | None = None
    max_spread_pct: Decimal | None = None  # (ask - bid) / midpoint, in percent
    # price change over the last 5 minutes
    min_change_5m_pct: Decimal | None = None
    # float must be below this; an UNKNOWN float still passes
    max_float: int | None = None
    news: NewsRule | None = None
    # shares traded in the last 5 minutes, and that compared with a normal 5 minutes
    min_volume_5m: int | None = None
    min_rvol_5m: Decimal | None = None


# The 4 pillars that come from prices: price $1-$20, up 20%+, RVol above 5x, float under 20M.
# The 5 Pillars preset adds the 5th, news (see presets.py).
DEFAULT_CRITERIA = Criteria(
    min_price=Decimal(1),
    max_price=Decimal(20),
    min_change_pct=Decimal(20),
    min_rvol=Decimal(5),
    max_float=20_000_000,
)


@dataclass(frozen=True)
class ScanRow:
    symbol: str
    last: Decimal
    change_pct: Decimal
    volume: int
    rvol: Decimal | None  # today's volume / 10-day average; None if no average
    spread_pct: Decimal | None = None  # None without a valid bid and ask
    change_5m_pct: Decimal | None = None  # None until 5 minutes of history exist
    # None when no source knows it (shown as "?")
    float_shares: int | None = None
    news_at: datetime | None = None  # newest article in the last 3 days, if any
    fresh_news: bool = False  # that article is from today (since 4:00 AM ET)
    volume_5m: int | None = None  # shares traded in the last 5 minutes
    # volume_5m / a normal 5 minutes (average daily volume / 78). Unlike the full-day RVol,
    # it jumps the moment a stock starts moving, in any session.
    rvol_5m: Decimal | None = None


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    return (part / whole * 100).quantize(_CENT)


def spread_pct(quote: Quote) -> Decimal | None:
    """The bid-ask spread as a percent of the midpoint, or None without a valid bid and ask."""
    if quote.bid is None or quote.ask is None or quote.bid <= 0 or quote.ask < quote.bid:
        return None
    midpoint = (quote.bid + quote.ask) / 2
    return _pct(quote.ask - quote.bid, midpoint)


def _volume_5m(quote: Quote, volume_5m_ago: int | None) -> int | None:
    """Shares traded since 5 minutes ago. None without history, or if the daily total reset."""
    if volume_5m_ago is None or quote.volume < volume_5m_ago:
        return None
    return quote.volume - volume_5m_ago


def _rvol_5m(volume_5m: int | None, average_volume: int | None) -> Decimal | None:
    if volume_5m is None or not average_volume:
        return None
    normal = Decimal(average_volume) / FIVE_MINUTE_SLICES
    return (Decimal(volume_5m) / normal).quantize(_CENT)


def to_row(
    quote: Quote,
    price_5m_ago: Decimal | None = None,
    float_shares: int | None = None,
    news_at: datetime | None = None,
    today_start: datetime | None = None,
    volume_5m_ago: int | None = None,
) -> ScanRow | None:
    """A scanner row, or None if the quote can't give a % change (no last or previous close)."""
    if quote.last is None or not quote.previous_close:
        return None
    rvol = None
    if quote.average_volume:
        rvol = (Decimal(quote.volume) /
                Decimal(quote.average_volume)).quantize(_CENT)
    change_5m = None
    if price_5m_ago:
        change_5m = _pct(quote.last - price_5m_ago, price_5m_ago)
    fresh = news_at is not None and today_start is not None and news_at >= today_start
    volume_5m = _volume_5m(quote, volume_5m_ago)
    return ScanRow(
        symbol=quote.symbol,
        last=quote.last,
        change_pct=_pct(quote.last - quote.previous_close,
                        quote.previous_close),
        volume=quote.volume,
        rvol=rvol,
        spread_pct=spread_pct(quote),
        change_5m_pct=change_5m,
        float_shares=float_shares,
        news_at=news_at,
        fresh_news=fresh,
        volume_5m=volume_5m,
        rvol_5m=_rvol_5m(volume_5m, quote.average_volume),
    )


def _at_least(value: Decimal | int | None, minimum: Decimal | int | None) -> bool:
    return minimum is None or (value is not None and value >= minimum)


def _at_most(value: Decimal | int | None, maximum: Decimal | int | None) -> bool:
    return maximum is None or (value is not None and value <= maximum)


def _float_ok(float_shares: int | None, max_float: int | None) -> bool:
    """Below the limit passes. Unknown passes too: many foreign small caps have no float data,
    and they are often the day's biggest movers, so they stay visible (flagged "?")."""
    return max_float is None or float_shares is None or float_shares < max_float


def _news_ok(row: ScanRow, rule: NewsRule | None) -> bool:
    if rule is None:
        return True
    if rule == "today":
        return row.fresh_news
    return row.news_at is not None


def matches(row: ScanRow, criteria: Criteria) -> bool:
    c = criteria
    checks = (
        _at_least(row.last, c.min_price),
        _at_most(row.last, c.max_price),
        _at_least(row.change_pct, c.min_change_pct),
        _at_least(row.volume, c.min_volume),
        _at_least(row.rvol, c.min_rvol),
        _at_most(row.spread_pct, c.max_spread_pct),
        _at_least(row.change_5m_pct, c.min_change_5m_pct),
        _float_ok(row.float_shares, c.max_float),
        _news_ok(row, c.news),
        _at_least(row.volume_5m, c.min_volume_5m),
        _at_least(row.rvol_5m, c.min_rvol_5m),
    )
    return all(checks)


def build_rows(
    quotes: Iterable[Quote],
    prices_5m_ago: Mapping[str, Decimal] | None = None,
    floats: Mapping[str, int] | None = None,
    news_times: Mapping[str, datetime] | None = None,
    today_start: datetime | None = None,
    volumes_5m_ago: Mapping[str, int] | None = None,
) -> list[ScanRow]:
    """A row for every quote that can give a % change, before any filtering.

    By symbol: `prices_5m_ago` -> earlier last price, `floats` -> float shares,
    `news_times` -> newest article time (last 3 days), `volumes_5m_ago` -> earlier daily
    volume. `today_start` is 4:00 AM ET today.
    """
    past = prices_5m_ago or {}
    known_floats = floats or {}
    news = news_times or {}
    past_volumes = volumes_5m_ago or {}
    rows = (
        to_row(
            quote,
            past.get(quote.symbol),
            known_floats.get(quote.symbol),
            news.get(quote.symbol),
            today_start,
            past_volumes.get(quote.symbol),
        )
        for quote in quotes
    )
    return [row for row in rows if row is not None]


def scan(
    quotes: Iterable[Quote],
    criteria: Criteria,
    prices_5m_ago: Mapping[str, Decimal] | None = None,
    floats: Mapping[str, int] | None = None,
    news_times: Mapping[str, datetime] | None = None,
    today_start: datetime | None = None,
    volumes_5m_ago: Mapping[str, int] | None = None,
) -> list[ScanRow]:
    """Rows that match, biggest gainers first (see build_rows for the inputs)."""
    rows = build_rows(
        quotes, prices_5m_ago, floats, news_times, today_start, volumes_5m_ago
    )
    return by_gain([row for row in rows if matches(row, criteria)])


def by_gain(rows: Iterable[ScanRow]) -> list[ScanRow]:
    """Biggest gainers first."""
    return sorted(rows, key=lambda row: row.change_pct, reverse=True)
