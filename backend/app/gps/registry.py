from __future__ import annotations

from app.gps.base import GpsProvider
from app.gps.providers import HttpDeviceProvider, SimulatorProvider

_PROVIDERS: dict[str, GpsProvider] = {
    HttpDeviceProvider.name: HttpDeviceProvider(),
    SimulatorProvider.name: SimulatorProvider(),
}


def get_provider(name: str) -> GpsProvider | None:
    return _PROVIDERS.get(name)


def register_provider(provider: GpsProvider) -> None:
    _PROVIDERS[provider.name] = provider


def list_providers() -> list[str]:
    return sorted(_PROVIDERS)
