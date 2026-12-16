import pytest

from app.news.catalyst import Catalyst, classify


@pytest.mark.parametrize(
    ("headline", "expected"),
    [
        ("Propanc Receives FDA Clearance for PRP Trial", Catalyst("FDA", "positive")),
        ("ABCD Reports Positive Topline Results From Phase 2 Study",
         Catalyst("Trial results", "positive")),
        ("XYZ Awarded $12 Million Contract by U.S. Army",
         Catalyst("Contract", "positive")),
        ("Acme Enters Definitive Agreement to Be Acquired by MegaCorp",
         Catalyst("Acquisition", "positive")),
        ("SKIL Announces Strategic Partnership With Global Retailer",
         Catalyst("Partnership", "positive")),
        ("ABCD Announces Pricing of $5 Million Public Offering",
         Catalyst("Offering", "negative")),
        ("XYZ Announces 1-for-20 Reverse Stock Split",
         Catalyst("Reverse split", "negative")),
        ("ABCD Receives Nasdaq Minimum Bid Price Deficiency Notice",
         Catalyst("Delisting", "negative")),
        ("XYZ Announces $8 Million Registered Direct Offering",
         Catalyst("Offering", "negative")),
        ("ABCD Files for Chapter 11 Bankruptcy Protection",
         Catalyst("Bankruptcy", "negative")),
        ("XYZ to Present at the Annual Investor Conference",
         Catalyst("Other", "neutral")),
    ],
)
def test_classify(headline: str, expected: Catalyst) -> None:
    assert classify(headline) == expected


def test_negative_wins_when_a_headline_has_both() -> None:
    headline = "ABCD Announces $10 Million Public Offering to Fund FDA Approval Path"
    assert classify(headline).tone == "negative"


def test_whole_words_only() -> None:
    assert classify("ABCD Expands Its Subcontractor Network").kind == "Other"
