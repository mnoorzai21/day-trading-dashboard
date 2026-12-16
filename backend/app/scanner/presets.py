"""Named scanner presets. Each one is data: a name, a plain-words description and criteria."""

from dataclasses import dataclass, replace
from decimal import Decimal

from app.scanner.engine import DEFAULT_CRITERIA, Criteria


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    criteria: Criteria
    near_misses: bool = False  # also list stocks that miss one pillar by a little


FIVE_PILLARS = Preset(
    id="five-pillars",
    name="5 Pillars",
    description="$1-$20, up 20%+, RVol 5x+, float under 20M (? = unknown), news today.",
    criteria=replace(DEFAULT_CRITERIA, news="today"),
    near_misses=True,
)

# The 5 pillars at the START of a move: up only 10%, but tradable and moving fast right now.
EARLY_MOVERS = Preset(
    id="early-movers",
    name="Early movers",
    description=(
        "$1-$20, up 10%+, RVol 5x+, float under 20M (? = unknown), 500K+ shares, "
        "spread 1% or less, up 2%+ in 5 min, news within 3 days (today's first)."
    ),
    criteria=Criteria(
        min_price=Decimal(1),
        max_price=Decimal(20),
        min_change_pct=Decimal(10),
        min_rvol=Decimal(5),
        max_float=20_000_000,
        min_volume=500_000,
        max_spread_pct=Decimal(1),
        min_change_5m_pct=Decimal(2),
        news="3d",
    ),
)

GAPPERS = Preset(
    id="gappers",
    name="Pre-market gappers",
    description="$1-$20, up 10%+, 100K+ shares. For early hours, when full-day RVol runs low.",
    criteria=Criteria(
        min_price=Decimal(1),
        max_price=Decimal(20),
        min_change_pct=Decimal(10),
        min_volume=100_000,
    ),
)

PRESETS = (FIVE_PILLARS, EARLY_MOVERS, GAPPERS)
