from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import market


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(market.router)
    return TestClient(app)


@pytest.mark.parametrize(
    ("moment", "session"),
    [
        (datetime(2026, 12, 18, 8, 0, tzinfo=UTC), "overnight"),  # Fri 3:00 AM ET
        (datetime(2026, 12, 18, 11, 0, tzinfo=UTC), "pre_market"),  # Fri 6:00 AM ET
        (datetime(2026, 12, 18, 15, 0, tzinfo=UTC), "regular"),  # Fri 10:00 AM ET
        (datetime(2026, 12, 18, 22, 0, tzinfo=UTC), "after_hours"),  # Fri 5:00 PM ET
        (datetime(2026, 12, 18, 2, 51, tzinfo=UTC), "overnight"),  # Thu 9:51 PM ET
        # Thu 8:30 PM ET, the daily pause
        (datetime(2026, 12, 18, 1, 30, tzinfo=UTC), "closed"),
        (datetime(2026, 12, 19, 2, 51, tzinfo=UTC),
         "closed"),  # Fri 9:51 PM ET: the weekend
    ],
)
def test_reports_the_session_right_now(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, moment: datetime, session: str
) -> None:
    monkeypatch.setattr(market, "clock", lambda: moment)

    body = client.get("/api/market/clock").json()

    assert body["session"] == session


def test_reports_the_trading_day(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # 9:51 PM ET Thursday already belongs to Friday's trading day
    monkeypatch.setattr(market, "clock", lambda: datetime(
        2026, 12, 18, 2, 51, tzinfo=UTC))

    assert client.get("/api/market/clock").json()["trade_date"] == "2026-12-18"
