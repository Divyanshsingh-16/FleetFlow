from __future__ import annotations

from datetime import UTC, datetime

from app.core.exceptions import ValidationError
from app.gps.base import GpsProvider, NormalizedLocation


class HttpDeviceProvider(GpsProvider):
    """FleetFlow's own HTTP device protocol.

    Devices authenticate with a per-device serial + secret; the secret is hashed
    at rest. This provider normalizes the device payload; authentication happens in
    the ingestion service because it needs database access.
    """

    name = "fleetflow_http"

    def verify_request(self, headers: dict[str, str], body: bytes) -> bool:
        return bool(headers.get("x-device-serial") and headers.get("x-device-secret"))

    def parse(self, payload: dict) -> list[NormalizedLocation]:
        try:
            recorded_at = datetime.fromisoformat(str(payload["recorded_at"]).replace("Z", "+00:00"))
            return [
                NormalizedLocation(
                    latitude=float(payload["latitude"]),
                    longitude=float(payload["longitude"]),
                    recorded_at=recorded_at,
                    speed_kmh=payload.get("speed_kmh"),
                    heading=payload.get("heading"),
                    accuracy_m=payload.get("accuracy_m"),
                    ignition=payload.get("ignition"),
                    raw=payload,
                )
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError("Invalid device payload") from exc


class SimulatorProvider(GpsProvider):
    """Development-only provider that yields synthetic movement along a route.

    Points produced here are always stored with source='simulator' and are never
    presented as real device data.
    """

    name = "simulator"

    def verify_request(self, headers: dict[str, str], body: bytes) -> bool:
        return False  # simulator is triggered through the authenticated app UI, not a webhook

    def parse(self, payload: dict) -> list[NormalizedLocation]:
        now = datetime.now(UTC)
        return [
            NormalizedLocation(
                latitude=float(payload["latitude"]),
                longitude=float(payload["longitude"]),
                recorded_at=now,
                speed_kmh=payload.get("speed_kmh"),
                heading=payload.get("heading"),
                accuracy_m=8.0,
                ignition=True,
                raw=payload,
            )
        ]
