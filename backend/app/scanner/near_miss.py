"""Near misses: stocks that miss exactly one pillar, and only by a little.

A miss counts as close when it is within CLOSE (25%) of the threshold. An unknown float never
counts as a miss. Missing news counts only when the stock is up NO_NEWS_MIN_GAIN (30%) or more:
a move that big without news is worth a look.
"""

from dataclasses import dataclass, replace
from decimal import Decimal

from app.scanner.engine import Criteria, ScanRow, matches

CLOSE = Decimal("0.25")
NO_NEWS_MIN_GAIN = Decimal(30)


@dataclass(frozen=True)
class Miss:
    pillar: str  # short label for the table, e.g. "Float"
    detail: str  # for the tooltip, e.g. "Float 24.1M (max 20M)"
    close: bool  # within the near-miss limit


def _shares(count: int) -> str:
    return f"{count / 1_000_000:.1f}M"


def misses(row: ScanRow, c: Criteria) -> list[Miss]:
    """Every pillar the row fails, each marked close or not."""
    found: list[Miss] = []
    if c.min_price is not None and row.last < c.min_price:
        found.append(
            Miss("Price", f"Price ${row.last} (min ${c.min_price})",
                 row.last >= c.min_price * (1 - CLOSE))
        )
    if c.max_price is not None and row.last > c.max_price:
        found.append(
            Miss("Price", f"Price ${row.last} (max ${c.max_price})",
                 row.last <= c.max_price * (1 + CLOSE))
        )
    if c.min_change_pct is not None and row.change_pct < c.min_change_pct:
        found.append(
            Miss("Gain", f"Up {row.change_pct}% (min {c.min_change_pct}%)",
                 row.change_pct >= c.min_change_pct * (1 - CLOSE))
        )
    if c.min_rvol is not None and (row.rvol is None or row.rvol < c.min_rvol):
        shown = "unknown" if row.rvol is None else f"{row.rvol}x"
        found.append(
            Miss("RVol", f"RVol {shown} (min {c.min_rvol}x)",
                 row.rvol is not None and row.rvol >= c.min_rvol * (1 - CLOSE))
        )
    if c.max_float is not None and row.float_shares is not None and row.float_shares >= c.max_float:
        found.append(
            Miss("Float", f"Float {_shares(row.float_shares)} (max {_shares(c.max_float)})",
                 row.float_shares <= c.max_float * (1 + CLOSE))
        )
    no_news = (c.news == "today" and not row.fresh_news) or (
        c.news == "3d" and not row.news_at)
    if no_news:
        wanted = "today" if c.news == "today" else "in 3 days"
        found.append(
            Miss("News", f"No news {wanted}, up {row.change_pct}%",
                 row.change_pct >= NO_NEWS_MIN_GAIN)
        )
    return found


def near_miss(row: ScanRow, criteria: Criteria) -> Miss | None:
    """The one close miss, or None (the row matches, misses more than one, or misses by a lot)."""
    if matches(row, criteria):
        return None
    found = misses(row, criteria)
    if len(found) == 1 and found[0].close:
        return found[0]
    return None


def price_pillars_passed(row: ScanRow, criteria: Criteria) -> int:
    """How many of the 4 price pillars (price, gain, RVol, float) a row passes."""
    return 4 - len(misses(row, replace(criteria, news=None)))
