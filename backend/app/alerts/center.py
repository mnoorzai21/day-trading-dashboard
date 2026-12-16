"""Turns scanner sweeps into alerts, without noise.

- Once per stock, alert kind and trading day.
- The first sweep after startup only records what's already there, so opening the app
  doesn't fire a burst of alerts for stocks that were already moving.
- Each alert gets an increasing id; clients ask for "everything after the last id I saw".
"""

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from app.market.sessions import trade_date
from app.news.models import NewsItem
from app.scanner.engine import ScanRow

AlertKind = Literal["early_mover", "news"]


@dataclass(frozen=True)
class Alert:
    id: int
    kind: AlertKind
    symbol: str
    title: str  # e.g. "SPWH early mover +12.40%"
    body: str  # e.g. "Up 2.73% in 5 min · RVol 6.20x · Announces strategic review"
    created_at: datetime


class AlertCenter:
    """The recent alerts, and which (kind, symbol, day) already had one."""

    def __init__(self, keep: int = 200) -> None:
        self._alerts: deque[Alert] = deque(maxlen=keep)
        self._next_id = 1
        self._sent: set[tuple[AlertKind, str, date]] = set()
        self._primed = False  # becomes True after the first sweep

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
        news: Iterable[tuple[ScanRow, NewsItem]],
        headlines: Mapping[str, NewsItem],
    ) -> list[Alert]:
        """Record one sweep. Returns the alerts it created (none on the first sweep)."""
        day = trade_date(now)
        created: list[Alert] = []

        for row in early_movers:
            if not row.fresh_news:
                continue  # the alert needs today's news; older news is the quiet second tier
            article = headlines.get(row.symbol)
            parts = [
                f"Up {row.change_5m_pct}% in 5 min" if row.change_5m_pct is not None else None,
                f"RVol {row.rvol}x" if row.rvol is not None else None,
                article.headline if article else None,
            ]
            self._add(
                created, "early_mover", row.symbol, day, now,
                title=f"{row.symbol} early mover +{row.change_pct}%",
                body=" · ".join(part for part in parts if part),
            )

        for row, article in news:
            self._add(
                created, "news", row.symbol, day, now,
                title=f"{row.symbol} news (+{row.change_pct}%)",
                body=article.headline,
            )

        if not self._primed:
            self._primed = True
            return []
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
        if key in self._sent:
            return
        self._sent.add(key)
        if not self._primed:
            return  # first sweep: remember it, but don't alert
        alert = Alert(self._next_id, kind, symbol, title, body, now)
        self._next_id += 1
        self._alerts.append(alert)
        created.append(alert)
