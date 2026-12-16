from decimal import Decimal

import pytest

from app.scanner.engine import ScanRow
from app.scanner.near_miss import misses, near_miss
from app.scanner.presets import FIVE_PILLARS

PILLARS = FIVE_PILLARS.criteria


def _row(**changes: object) -> ScanRow:
    """A stock that passes all 5 pillars, with `changes` applied."""
    base: dict[str, object] = {
        "symbol": "ABCD",
        "last": Decimal("6.50"),
        "change_pct": Decimal("30.00"),
        "volume": 6_000_000,
        "rvol": Decimal("6.00"),
        "float_shares": 8_000_000,
        "fresh_news": True,
    }
    base.update(changes)
    return ScanRow(**base)  # type: ignore[arg-type]


def test_a_full_match_is_not_a_near_miss() -> None:
    assert near_miss(_row(), PILLARS) is None


@pytest.mark.parametrize(
    ("changes", "pillar"),
    [
        ({"float_shares": 24_100_000}, "Float"),  # within 25M
        ({"rvol": Decimal("4.20")}, "RVol"),  # at least 3.75x
        ({"change_pct": Decimal("16.00")}, "Gain"),  # at least 15%
        ({"last": Decimal("22.00")}, "Price"),  # up to $25
        ({"last": Decimal("0.80")}, "Price"),  # down to $0.75
        ({"fresh_news": False, "change_pct": Decimal(
            "45.00")}, "News"),  # no news, up 30%+
    ],
)
def test_one_close_miss_is_a_near_miss(changes: dict[str, object], pillar: str) -> None:
    miss = near_miss(_row(**changes), PILLARS)
    assert miss is not None
    assert miss.pillar == pillar


@pytest.mark.parametrize(
    "changes",
    [
        {"float_shares": 37_200_000},  # far over 20M
        {"rvol": Decimal("2.00")},  # far under 5x
        {"fresh_news": False, "change_pct": Decimal(
            "22.00")},  # no news and only up 22%
        {"float_shares": 24_000_000, "rvol": Decimal("4.50")},  # two misses
    ],
)
def test_far_or_double_misses_are_not_near_misses(changes: dict[str, object]) -> None:
    assert near_miss(_row(**changes), PILLARS) is None


def test_an_unknown_float_never_counts_as_a_miss() -> None:
    assert misses(_row(float_shares=None), PILLARS) == []


def test_the_detail_explains_the_miss() -> None:
    miss = near_miss(_row(float_shares=24_100_000), PILLARS)
    assert miss is not None
    assert miss.detail == "Float 24.1M (max 20.0M)"
    