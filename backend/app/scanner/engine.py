"""Which stocks match a set of criteria right now. Pure functions: no network, no database."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.brokers.models import Quote

_CENT = Decimal("0.01")


@dataclass(frozen=True)
class Criteria:
    """Filters; None means "don't filter on this"."""

    min_price: Decimal | None = None
    max_price: Decimal | None = None
    min_change_pct: Decimal | None = None
    min_volume: int | None = None
    min_rvol: Decimal | None = None


# Small-cap momentum: price $1-$20, up 20%+, RVol above 5x.
# Float and catalyst are checked in Phase 5.
DEFAULT_CRITERIA = Criteria(
    min_price=Decimal(1),
    max_price=Decimal(20),
    min_change_pct=Decimal(20),
    min_rvol=Decimal(5),
)


@dataclass(frozen=True)
class ScanRow:
    symbol: str
    last: Decimal
    change_pct: Decimal
    volume: int
    rvol: Decimal | None  # today's volume / 10-day average; None if no average


def to_row(quote: Quote) -> ScanRow | None:
    """A scanner row, or None if the quote can't give a % change (no last or previous close)."""
    if quote.last is None or not quote.previous_close:
        return None
    change = (quote.last - quote.previous_close) / quote.previous_close * 100
    rvol = None
    if quote.average_volume:
        rvol = (Decimal(quote.volume) /
                Decimal(quote.average_volume)).quantize(_CENT)
    return ScanRow(quote.symbol, quote.last, change.quantize(_CENT), quote.volume, rvol)


def matches(row: ScanRow, criteria: Criteria) -> bool:
    c = criteria
    checks = (
        c.min_price is None or row.last >= c.min_price,
        c.max_price is None or row.last <= c.max_price,
        c.min_change_pct is None or row.change_pct >= c.min_change_pct,
        c.min_volume is None or row.volume >= c.min_volume,
        c.min_rvol is None or (
            row.rvol is not None and row.rvol >= c.min_rvol),
    )
    return all(checks)


def scan(quotes: Iterable[Quote], criteria: Criteria) -> list[ScanRow]:
    """Rows that match, biggest gainers first."""
    rows = (to_row(quote) for quote in quotes)
    hits = [row for row in rows if row is not None and matches(row, criteria)]
    return sorted(hits, key=lambda row: row.change_pct, reverse=True)
