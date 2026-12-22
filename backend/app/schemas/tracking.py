from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class GpsDeviceCreate(BaseModel):
    vehicle_id: UUID
    label: str | None = Field(None, max_length=120)
    provider: str = Field("fleetflow_http", max_length=40)
    serial_number: str | None = Field(None, max_length=80)


class GpsDeviceOut(ORMModel):
    id: UUID
    company_id: UUID
    vehicle_id: UUID
    serial_number: str
    provider: str
    label: str | None
    status: str
    last_seen_at: datetime | None
    installed_at: datetime | None
    created_at: datetime


class GpsDeviceCreated(GpsDeviceOut):
    device_secret: str


class LocationIngest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    recorded_at: datetime
    speed_kmh: float | None = Field(None, ge=0, le=400)
    heading: float | None = Field(None, ge=0, lt=360)
    accuracy_m: float | None = Field(None, ge=0)
    ignition: bool | None = None
    idempotency_key: str | None = Field(None, max_length=120)

    @model_validator(mode="after")
    def _recorded_at_not_future(self):
        if self.recorded_at.tzinfo is None:
            raise ValueError("recorded_at must include a timezone")
        return self


class DriverLocationIngest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    recorded_at: datetime
    speed_kmh: float | None = Field(None, ge=0, le=400)
    heading: float | None = None
    accuracy_m: float | None = None
    trip_id: UUID | None = None
    consent: bool

    @model_validator(mode="after")
    def _consent_required(self):
        if not self.consent:
            raise ValueError("Driver location sharing requires explicit consent")
        return self


class GpsLocationOut(ORMModel):
    id: UUID
    vehicle_id: UUID
    device_id: UUID | None
    driver_id: UUID | None
    trip_id: UUID | None
    latitude: float
    longitude: float
    speed_kmh: float | None
    heading: float | None
    accuracy_m: float | None
    ignition: bool | None
    source: str
    recorded_at: datetime
    received_at: datetime


class LiveVehicle(BaseModel):
    vehicle_id: UUID
    registration_number: str
    name: str
    status: str
    latitude: float | None = None
    longitude: float | None = None
    speed_kmh: float | None = None
    heading: float | None = None
    last_seen_at: datetime | None = None
    online: bool = False
    source: str | None = None
    driver_name: str | None = None
    trip_id: UUID | None = None


class SimulatorStart(BaseModel):
    vehicle_id: UUID
    route: list[tuple[float, float]] | None = None
    speed_kmh: float = Field(45, gt=0, le=160)
    duration_seconds: int = Field(300, ge=10, le=7200)


class SimulatorStatus(BaseModel):
    running: bool
    simulator_id: str | None = None
    vehicle_id: UUID | None = None
    points_sent: int = 0
    message: str | None = None


class GeofenceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    shape: str = Field("circle", pattern="^(circle|polygon)$")
    center_latitude: float | None = Field(None, ge=-90, le=90)
    center_longitude: float | None = Field(None, ge=-180, le=180)
    radius_m: float | None = Field(None, gt=0)
    polygon: dict | None = None
    alert_on_enter: bool = True
    alert_on_exit: bool = True
    is_active: bool = True
    description: str | None = None

    @model_validator(mode="after")
    def _validate_shape(self):
        if self.shape == "circle" and (
            self.center_latitude is None or self.center_longitude is None or self.radius_m is None
        ):
            raise ValueError("Circle geofences require center coordinates and radius_m")
        if self.shape == "polygon" and not self.polygon:
            raise ValueError("Polygon geofences require a polygon")
        return self


class GeofenceUpdate(BaseModel):
    name: str | None = None
    center_latitude: float | None = None
    center_longitude: float | None = None
    radius_m: float | None = Field(None, gt=0)
    polygon: dict | None = None
    alert_on_enter: bool | None = None
    alert_on_exit: bool | None = None
    is_active: bool | None = None
    description: str | None = None


class GeofenceOut(ORMModel):
    id: UUID
    company_id: UUID
    name: str
    shape: str
    center_latitude: float | None
    center_longitude: float | None
    radius_m: float | None
    polygon: dict | None
    alert_on_enter: bool
    alert_on_exit: bool
    is_active: bool
    description: str | None
    created_at: datetime


class GeofenceEventOut(ORMModel):
    id: UUID
    geofence_id: UUID
    vehicle_id: UUID
    event_type: str
    occurred_at: datetime
    created_at: datetime
