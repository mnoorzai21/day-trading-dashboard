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

# A fast move happening RIGHT NOW, in any session, news or not. It compares the last 5 minutes
# with a normal 5 minutes, because full-day RVol stays low when a move starts after hours or in
# pre-market. The spread limit is 2%: spreads widen when a small cap explodes outside 9:30-4:00.
MOMENTUM_SPIKES = Preset(
    id="momentum-spikes",
    name="Momentum spikes",
    description=(
        "$1-$20, up 5%+ in 5 min, 5-min RVol 5x+, 100K+ shares in 5 min, spread 2% or less. "
        "No news needed: check the news age."
    ),
    criteria=Criteria(
        min_price=Decimal(1),
        max_price=Decimal(20),
        min_change_5m_pct=Decimal(5),
        min_volume_5m=100_000,
        min_rvol_5m=Decimal(5),
        max_spread_pct=Decimal(2),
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

PRESETS = (FIVE_PILLARS, EARLY_MOVERS, MOMENTUM_SPIKES, GAPPERS)
