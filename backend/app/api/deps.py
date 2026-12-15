"""Shared FastAPI dependencies."""

from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.brokers.base import BrokerAdapter
from app.brokers.schwab.auth import SchwabAuthError
from app.brokers.schwab.broker import SchwabBroker
from app.config import Settings, get_settings
from app.storage.bars import BarStore

SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_broker() -> AsyncIterator[BrokerAdapter]:
    """Provide a connected broker for one request, and always close it afterward."""
    broker = SchwabBroker()
    try:
        await broker.connect()
    except SchwabAuthError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    try:
        yield broker
    finally:
        await broker.close()


BrokerDep = Annotated[BrokerAdapter, Depends(get_broker)]


def get_bar_store() -> BarStore:
    """The bar store for the configured database. Tests override this with a temp database."""
    return BarStore()


BarStoreDep = Annotated[BarStore, Depends(get_bar_store)]


def get_broker_factory() -> Callable[[], BrokerAdapter]:
    """How to make a broker when a request may need one. Tests override this with a fake."""
    return SchwabBroker


BrokerFactoryDep = Annotated[Callable[[],
                                      BrokerAdapter], Depends(get_broker_factory)]
