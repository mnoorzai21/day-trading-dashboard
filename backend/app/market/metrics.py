"""Running intraday metrics per symbol: VWAP, high/low, % change, spread, and RVol."""

from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.brokers.models import Bar, Quote
from app.market.rvol import VolumeProfile
from app.market.sessions import Session, current_session, trade_date

_PCT = Decimal("0.01")
_PRICE = Decimal("0.0001")


def _pct(part: Decimal, whole: Decimal | None) -> Decimal | None:
    """part as a percent of whole, rounded to 2 decimals."""
    if not whole:
        return None
    return (part / whole * 100).quantize(_PCT)


class SymbolMetrics(BaseModel):
    """A snapshot of one symbol's metrics after the latest quote."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    trade_date: date
    session: Session
    last: Decimal | None
    bid: Decimal | None
    ask: Decimal | None
    volume: int
    session_volume: int
    rvol: Decimal | None
    previous_close: Decimal | None
    change: Decimal | None
    change_pct: Decimal | None
    spread: Decimal | None
    spread_pct: Decimal | None
    vwap: Decimal | None
    vwap_distance_pct: Decimal | None
    high: Decimal | None  # regular session (high of day)
    low: Decimal | None  # regular session (low of day)
    pre_market_high: Decimal | None
    pre_market_low: Decimal | None
    updated_at: datetime


class MetricsTracker:
    """Keeps running metrics for one symbol during the current trading day.

    VWAP and high/low of day use the regular session only (9:30 AM - 4:00 PM ET), the
    way most traders and charting tools show them. Pre-market high/low are kept separately.
    RVol compares volume in the current session with a recent-days volume profile.
    """

    def __init__(self, symbol: str, volume_profile: VolumeProfile | None = None) -> None:
        self.symbol = symbol
        self.volume_profile = volume_profile
        self._reset(None)

    def _reset(self, day: date | None) -> None:
        self._day = day
        self._highs: dict[Session, Decimal] = {}
        self._lows: dict[Session, Decimal] = {}
        self._session_volume: dict[Session, int] = {}
        self._price_volume = Decimal(0)
        self._vwap_volume = 0
        self._last_volume: int | None = None

    def _record_price(self, session: Session, price: Decimal) -> None:
        if session is Session.CLOSED:
            return
        if session not in self._highs or price > self._highs[session]:
            self._highs[session] = price
        if session not in self._lows or price < self._lows[session]:
            self._lows[session] = price

    def _add_volume(self, session: Session, volume: int, price: Decimal | None) -> None:
        if session is Session.CLOSED or volume <= 0:
            return
        self._session_volume[session] = self._session_volume.get(
            session, 0) + volume
        if session is Session.REGULAR and price is not None:
            self._price_volume += price * volume
            self._vwap_volume += volume

    def seed_from_bars(self, bars: Iterable[Bar]) -> None:
        """Rebuild today's metrics from 1-minute bars, e.g. after starting mid-day."""
        for bar in sorted(bars, key=lambda b: b.start):
            day = trade_date(bar.start)
            if day != self._day:
                self._reset(day)
            session = current_session(bar.start)
            self._record_price(session, bar.high)
            self._record_price(session, bar.low)
            typical_price = (bar.high + bar.low + bar.close) / 3
            self._add_volume(session, bar.volume, typical_price)

    def update(self, quote: Quote) -> SymbolMetrics:
        """Add one live quote and return the updated metrics."""
        day = trade_date(quote.timestamp)
        if day != self._day:
            self._reset(day)  # a new trading day starts fresh
        session = current_session(quote.timestamp)

        if self._last_volume is not None:
            self._add_volume(session, quote.volume -
                             self._last_volume, quote.last)
        if quote.volume:
            self._last_volume = quote.volume
        if quote.last is not None:
            self._record_price(session, quote.last)

        return self._snapshot(quote, day, session)

    def _snapshot(self, quote: Quote, day: date, session: Session) -> SymbolMetrics:
        last = quote.last
        previous_close = quote.previous_close
        session_volume = self._session_volume.get(session, 0)
        vwap = (
            (self._price_volume / self._vwap_volume).quantize(_PRICE)
            if self._vwap_volume
            else None
        )
        change = (
            last - previous_close if last is not None and previous_close is not None else None
        )
        mid = (
            (quote.bid + quote.ask) / 2
            if quote.bid is not None and quote.ask is not None
            else None
        )
        rvol = (
            self.volume_profile.rvol(session, quote.timestamp, session_volume)
            if self.volume_profile is not None
            else None
        )
        return SymbolMetrics(
            symbol=self.symbol,
            trade_date=day,
            session=session,
            last=last,
            bid=quote.bid,
            ask=quote.ask,
            volume=quote.volume,
            session_volume=session_volume,
            rvol=rvol,
            previous_close=previous_close,
            change=change,
            change_pct=_pct(
                change, previous_close) if change is not None else None,
            spread=quote.spread,
            spread_pct=_pct(
                quote.spread, mid) if quote.spread is not None else None,
            vwap=vwap,
            vwap_distance_pct=_pct(
                last - vwap, vwap) if last is not None and vwap else None,
            high=self._highs.get(Session.REGULAR),
            low=self._lows.get(Session.REGULAR),
            pre_market_high=self._highs.get(Session.PRE_MARKET),
            pre_market_low=self._lows.get(Session.PRE_MARKET),
            updated_at=quote.timestamp,
        )


class MetricsEngine:
    """Tracks metrics for many symbols, one tracker each."""

    def __init__(self) -> None:
        self._trackers: dict[str, MetricsTracker] = {}

    def tracker(self, symbol: str) -> MetricsTracker:
        key = symbol.strip().upper()
        if key not in self._trackers:
            self._trackers[key] = MetricsTracker(key)
        return self._trackers[key]

    def update(self, quote: Quote) -> SymbolMetrics:
        return self.tracker(quote.symbol).update(quote)
