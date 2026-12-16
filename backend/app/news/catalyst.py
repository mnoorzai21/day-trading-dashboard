"""Catalyst type and tone from a headline, by keywords.

Small-cap press releases use very predictable wording ("Announces Pricing of $5 Million
Offering", "Receives FDA Clearance"), so keyword rules are fast, free, transparent and testable.
NEGATIVE rules are checked first: "Offering to Fund FDA Trial" is an offering, not FDA news.
"""

import re
from dataclasses import dataclass
from functools import cache
from typing import Literal

Tone = Literal["positive", "neutral", "negative"]

# (catalyst type, phrases). Matched as whole words, case-insensitive.
NEGATIVE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Offering", (
        "public offering", "registered direct", "pricing of", "priced offering",
        "at-the-market", "private placement", "proposed offering", "underwritten offering",
    )),
    ("Dilution", ("dilution", "warrant exercise",
     "warrant inducement", "exercise of warrants")),
    ("Reverse split", ("reverse stock split", "reverse split")),
    ("Delisting", (
        "delisting", "delisted", "delist", "minimum bid price", "deficiency notice",
        "notice of non-compliance", "noncompliance",
    )),
    ("Bankruptcy", ("bankruptcy", "chapter 11", "going concern", "insolvency")),
    ("Lawsuit", ("class action", "securities fraud",
     "shareholder alert", "investigation of")),
    ("Resignation", ("resigns", "resignation", "steps down")),
    ("Guidance cut", ("lowers guidance", "cuts guidance",
     "below expectations", "misses estimates")),
)

POSITIVE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("FDA", (
        "fda approval", "fda clearance", "fda approves", "fda clears", "fda grants",
        "fast track", "breakthrough therapy", "orphan drug",
    )),
    ("Trial results", ("positive results", "positive topline",
     "positive data", "primary endpoint")),
    ("Acquisition", (
        "to acquire", "to be acquired", "acquisition of", "merger agreement",
        "definitive agreement", "buyout",
    )),
    ("Contract", ("awarded", "contract", "purchase order", "order from")),
    ("Partnership", ("partnership", "collaboration",
     "strategic alliance", "agreement with")),
    ("Earnings", ("record revenue", "beats estimates",
     "raises guidance", "record quarter")),
    ("Patent", ("patent",)),
    ("Buyback", ("buyback", "share repurchase")),
    ("Launch", ("launches", "unveils")),
)


@dataclass(frozen=True)
class Catalyst:
    kind: str  # e.g. "FDA", "Offering", "Other"
    tone: Tone


OTHER = Catalyst("Other", "neutral")


@cache
def _pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)


def _first_match(headline: str, rules: tuple[tuple[str, tuple[str, ...]], ...]) -> str | None:
    for kind, phrases in rules:
        if any(_pattern(phrase).search(headline) for phrase in phrases):
            return kind
    return None


def classify(headline: str) -> Catalyst:
    """The headline's catalyst. Negative wins over positive; nothing matched is neutral."""
    negative = _first_match(headline, NEGATIVE)
    if negative:
        return Catalyst(negative, "negative")
    positive = _first_match(headline, POSITIVE)
    if positive:
        return Catalyst(positive, "positive")
    return OTHER
