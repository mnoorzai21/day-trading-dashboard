from datetime import UTC, datetime

from app.brokers.schwab.broker import parse_quotes

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)


def test_parse_quotes_reads_the_ten_day_average_volume() -> None:
    payload = {
        "ABCD": {
            "quote": {"lastPrice": 6.5, "closePrice": 5.0, "totalVolume": 6_000_000},
            "fundamental": {"avg10DaysVolume": 1_000_000.0},
        },
        "NOAV": {"quote": {"lastPrice": 3.0, "closePrice": 2.0, "totalVolume": 10}},
    }

    quotes = parse_quotes(payload, now=NOW)

    assert quotes["ABCD"].average_volume == 1_000_000
    assert quotes["NOAV"].average_volume is None
