"""Named scanner presets. Each one is data: a name, a plain-words description and criteria."""

from dataclasses import dataclass
from decimal import Decimal

from app.scanner.engine import DEFAULT_CRITERIA, Criteria


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    criteria: Criteria


FIVE_PILLARS = Preset(
    id="five-pillars",
    name="5 Pillars",
    description="$1-$20, up 20%+, RVol 5x+. Float and catalyst are added with the news source.",
    criteria=DEFAULT_CRITERIA,
)

MOVERS_10 = Preset(
    id="movers-10",
    name="10% movers",
    description="$1-$20, up 10%+. Becomes the 10%-with-news alert.",
    criteria=Criteria(min_price=Decimal(1), max_price=Decimal(
        20), min_change_pct=Decimal(10)),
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

PRESETS = (FIVE_PILLARS, MOVERS_10, GAPPERS)
