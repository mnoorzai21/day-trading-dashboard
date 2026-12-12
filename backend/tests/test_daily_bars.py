"""Daily bars get one normalized start time per trading date."""

from datetime import UTC, datetime

from app.brokers.models import Timeframe
from app.brokers.schwab.broker import parse_candles


def candle(iso: str) -> dict:
    millis = int(datetime.fromisoformat(iso).timestamp() * 1000)
    return {"datetime": millis, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 100}


def test_unfinished_and_finished_days_get_the_same_start() -> None:
    # Real stamps from Dec 10, 2026: 05:00Z (in progress) and 06:00Z (finished).
    payload = {"candles": [
        candle("2026-12-10T05:00:00Z"), candle("2026-12-10T06:00:00Z")]}

    unfinished, finished = parse_candles("SPY", Timeframe.DAY_1, payload)

    assert unfinished.start == finished.start == datetime(
        2026, 12, 10, 5, tzinfo=UTC)


def test_summer_days_use_daylight_time() -> None:
    # In July, midnight Chicago is 05:00Z and midnight New York is 04:00Z.
    [bar] = parse_candles("SPY", Timeframe.DAY_1, {
                          "candles": [candle("2026-07-08T05:00:00Z")]})

    assert bar.start == datetime(2026, 7, 8, 4, tzinfo=UTC)


def test_intraday_bars_keep_their_exact_time() -> None:
    [bar] = parse_candles("SPY", Timeframe.MINUTE_1, {
                          "candles": [candle("2026-12-10T14:31:00Z")]})

    assert bar.start == datetime(2026, 12, 10, 14, 31, tzinfo=UTC)
