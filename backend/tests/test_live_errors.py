"""A bad Schwab response must never silently kill the live feed."""

import pytest

from app.brokers.base import BrokerError
from app.brokers.schwab.broker import SchwabBroker
from app.live.service import LiveService


class EmptyBodyResponse:
    """What Schwab sometimes sends: HTTP 200 with a body that isn't JSON."""

    status_code = 200

    def json(self):
        raise ValueError("Expecting value: line 1 column 1 (char 0)")


def test_a_non_json_response_is_a_broker_error() -> None:
    with pytest.raises(BrokerError, match="invalid"):
        SchwabBroker._json(EmptyBodyResponse(), "history for SPY")


class CrashingBroker:
    """Fails during startup with an error nobody planned for."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None

    async def get_history(self, symbol, timeframe, start, end):
        raise RuntimeError("something unexpected")


@pytest.mark.asyncio
async def test_an_unexpected_error_sets_the_status_instead_of_hanging() -> None:
    service = LiveService(broker_factory=CrashingBroker,
                          restart_delays=())  # no restarts

    service.start(["SPY"])
    await service.join()

    assert service.status == "error"
    assert "something unexpected" in (service.error or "")
