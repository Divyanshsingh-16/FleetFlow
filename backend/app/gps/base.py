from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class NormalizedLocation:
    """Provider-independent GPS point."""

    latitude: float
    longitude: float
    recorded_at: datetime
    speed_kmh: float | None = None
    heading: float | None = None
    accuracy_m: float | None = None
    ignition: bool | None = None
    external_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class GpsProvider(ABC):
    """Interface every telematics provider adapter implements.

    A provider is responsible for authenticating a webhook/ingestion request and
    normalizing its payload into GPS points. FleetFlow's internal HTTP device
    protocol is one provider; commercial telematics adapters can be added without
    touching the tracking domain.
    """

    name: str

    @abstractmethod
    def verify_request(self, headers: dict[str, str], body: bytes) -> bool:
        """Return True when the request is authentic for this provider."""

    @abstractmethod
    def parse(self, payload: dict) -> list[NormalizedLocation]:
        """Normalize a provider payload into location points."""

    @property
    def configured(self) -> bool:
        return True
