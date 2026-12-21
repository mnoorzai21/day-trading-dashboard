"""Turns scanner sweeps into alerts, without noise.

Three alerts:
- early_mover: a stock enters Early movers, with today's news (not negative).
- five_pillars: a stock passes all 5 pillars, with news at most FRESH_NEWS old (not negative).
- momentum: a stock enters Momentum spikes. No news needed: the body says how old the newest
  news is, or that there's none, because a no-news move can reverse just as fast.

- Each stock alerts once per kind per move. A second (third...) move alerts again when the
  stock comes back into the list after leaving it, at least REALERT_AFTER after its last
  alert of that kind. The title says which move it is.
- The first sweep after startup makes its alerts quiet: they're listed, so a stock that was
  already running when the app started isn't missed, but they don't chime or pop up, so
  opening the app is calm.
- Each alert gets an increasing id; clients ask for "everything after the last id I saw".
"""

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from app.market.sessions import trade_date
from app.news.catalyst import classify
from app.news.models import NewsItem
from app.scanner.engine import ScanRow
from app.storage.filings import DilutionFiling

AlertKind = Literal["early_mover", "five_pillars", "momentum"]

# the 5 Pillars alert needs news at most this old
FRESH_NEWS = timedelta(hours=1)

# A stock that left the list can alert again once this long has passed since its last alert
REALERT_AFTER = timedelta(hours=2)

STARTUP_NOTE = "Already passing when the app started"
NO_NEWS = "no news in 3 days"


@dataclass(frozen=True)
class Alert:
    id: int
    kind: AlertKind
    symbol: str
    title: str  # e.g. "⭐ SKIL 5 Pillars +99.44%"
    body: str  # e.g. "Float 4.8M · RVol 314x · news 6m ago · [FDA] ..."
    created_at: datetime
    # listed, but no sound or notification (found on the first sweep)
    quiet: bool = False


@dataclass
class _Seen:
    """One stock's alerts of one kind today."""

    last_at: datetime  # its latest alert
    moves: int  # how many alerts (moves) so far today
    # in the list on the latest sweep (so a return can be told apart)
    present: bool


def _not_negative(article: NewsItem | None) -> bool:
    """There is an article, and it isn't negative news (offering, reverse split...)."""
    return article is not None and classify(article.headline).tone != "negative"


def _age(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes}m"
    if minutes < 24 * 60:
        return f"{minutes // 60}h"
    return f"{minutes // (24 * 60)}d"


def _news_line(article: NewsItem, now: datetime) -> str:
    minutes = max(0, int((now - article.created_at).total_seconds() // 60))
    catalyst = classify(article.headline)
    tag = f"[{catalyst.kind}] " if catalyst.kind != "Other" else ""
    return f"news {_age(minutes)} ago · {tag}{article.headline}"


def _shares(count: int | None) -> str:
    return "?" if count is None else f"{count / 1_000_000:.1f}M"


def _volume(count: int) -> str:
    """Shares, short: "450K" or "1.2M"."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    return f"{count / 1_000:.0f}K"


def _rvol(value: Decimal) -> str:
    """RVol as the scanner shows it: "32.8x" under 100, "6,028x" from 100 up."""
    if value >= 100:
        return f"{value:,.0f}x"
    return f"{value:.1f}x"


def _dilution_line(filing: DilutionFiling | None, now: datetime) -> str | None:
    """"🔻 S-3 filed 12d ago": the company recently registered or priced new shares."""
    if filing is None:
        return None
    days = (now.date() - filing.filed_on).days
    return f"🔻 {filing.form} filed {'today' if days <= 0 else f'{days}d ago'}"


def ordinal(number: int) -> str:
    """1st, 2nd, 3rd, 4th ... 11th, 12th, 13th ... 21st."""
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


class AlertCenter:
    """The recent alerts, and which stocks already alerted today (per kind and move)."""

    def __init__(self, keep: int = 200) -> None:
        self._alerts: deque[Alert] = deque(maxlen=keep)
        self._next_id = 1
        self._seen: dict[tuple[AlertKind, str, date], _Seen] = {}
        self._primed = False  # becomes True after the first sweep
        self._day: date | None = None

    @property
    def latest_id(self) -> int:
        return self._next_id - 1

    def after(self, alert_id: int) -> list[Alert]:
        """Alerts newer than `alert_id`, oldest first."""
        return [alert for alert in self._alerts if alert.id > alert_id]

    def update(
        self,
        now: datetime,
        early_movers: Iterable[ScanRow],
        five_pillars: Iterable[ScanRow],
        headlines: Mapping[str, NewsItem],
        momentum: Iterable[ScanRow] = (),
        dilution: Mapping[str, DilutionFiling] | None = None,
    ) -> list[Alert]:
        """Record one sweep. Returns the alerts it created (quiet ones on the first sweep)."""
        day = trade_date(now)
        filings = dilution or {}
        if day != self._day:  # a new trading day starts fresh
            self._seen = {key: seen for key,
                          seen in self._seen.items() if key[2] == day}
            self._day = day
        lists: dict[AlertKind, list[ScanRow]] = {
            "early_mover": list(early_movers),
            "five_pillars": list(five_pillars),
            "momentum": list(momentum),
        }
        created: list[Alert] = []

        for row in lists["early_mover"]:
            article = headlines.get(row.symbol)
            if not row.fresh_news or article is None or not _not_negative(article):
                continue
            parts = [
                f"Up {row.change_5m_pct}% in 5 min" if row.change_5m_pct is not None else None,
                f"RVol {_rvol(row.rvol)}" if row.rvol is not None else None,
                _news_line(article, now),
                _dilution_line(filings.get(row.symbol), now),
            ]
            self._add(
                created, "early_mover", row.symbol, day, now,
                title=f"🟢 {row.symbol} early mover +{row.change_pct}%",
                body=" · ".join(part for part in parts if part),
            )

        for row in lists["five_pillars"]:
            article = headlines.get(row.symbol)
            if article is None or not _not_negative(article):
                continue
            if now - article.created_at > FRESH_NEWS:
                continue  # not recorded: fresh news later today can still alert
            parts = [
                f"Float {_shares(row.float_shares)}",
                f"RVol {_rvol(row.rvol)}" if row.rvol is not None else None,
                _news_line(article, now),
                _dilution_line(filings.get(row.symbol), now),
            ]
            self._add(
                created, "five_pillars", row.symbol, day, now,
                title=f"⭐ {row.symbol} 5 Pillars +{row.change_pct}%",
                body=" · ".join(part for part in parts if part),
            )

        for row in lists["momentum"]:
            article = headlines.get(row.symbol)
            parts = [
                f"5-min RVol {_rvol(row.rvol_5m)}" if row.rvol_5m is not None else None,
                f"{_volume(row.volume_5m)} shares in 5 min" if row.volume_5m is not None else None,
                f"up {row.change_pct}% today",
                _news_line(article, now) if article is not None else NO_NEWS,
                _dilution_line(filings.get(row.symbol), now),
            ]
            self._add(
                created, "momentum", row.symbol, day, now,
                title=f"🚀 {row.symbol} momentum +{row.change_5m_pct}% in 5 min",
                body=" · ".join(part for part in parts if part),
            )

        # Remember who is in each list now, so a later return counts as a new move
        for (kind, symbol, seen_day), seen in self._seen.items():
            if seen_day == day:
                seen.present = any(row.symbol == symbol for row in lists[kind])

        self._primed = True
        return created

    def _add(
        self,
        created: list[Alert],
        kind: AlertKind,
        symbol: str,
        day: date,
        now: datetime,
        title: str,
        body: str,
    ) -> None:
        key = (kind, symbol, day)
        seen = self._seen.get(key)
        if seen is not None:
            # Still the same move, or a return too soon after the last alert
            if seen.present or now - seen.last_at < REALERT_AFTER:
                return
            moves = seen.moves + 1
            title = f"{title} · {ordinal(moves)} move"
        else:
            moves = 1
        self._seen[key] = _Seen(last_at=now, moves=moves, present=True)
        quiet = not self._primed  # the first sweep: it was already passing at startup
        if quiet:
            body = f"{STARTUP_NOTE} · {body}"
        alert = Alert(self._next_id, kind, symbol,
                      title, body, now, quiet=quiet)
        self._next_id += 1
        self._alerts.append(alert)
        created.append(alert)
