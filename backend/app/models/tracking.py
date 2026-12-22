from __future__ import annotations

import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import CompanyScopedMixin, IdTimestampMixin


class GpsDevice(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "gps_devices"
    __table_args__ = (
        UniqueConstraint("serial_number", name="uq_gps_devices_serial"),
        Index("ix_gps_devices_company_vehicle", "company_id", "vehicle_id"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), default="fleetflow_http", nullable=False)
    label: Mapped[str | None] = mapped_column(String(120))
    secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    installed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict, nullable=False)


class GpsLocation(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "gps_locations"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_gps_locations_idempotency"),
        Index("ix_gps_locations_company_vehicle_recorded", "company_id", "vehicle_id", "recorded_at"),
        Index("ix_gps_locations_device_recorded", "device_id", "recorded_at"),
        Index("ix_gps_locations_trip", "trip_id"),
    )

    device_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("gps_devices.id", ondelete="SET NULL"))
    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"))
    trip_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL"))
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[object | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=True), nullable=True
    )
    speed_kmh: Mapped[float | None] = mapped_column(Float)
    heading: Mapped[float | None] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    ignition: Mapped[bool | None] = mapped_column(Boolean)
    source: Mapped[str] = mapped_column(String(20), default="device", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    raw_payload: Mapped[dict | None] = mapped_column(JSON)


class Geofence(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "geofences"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    shape: Mapped[str] = mapped_column(String(20), default="circle", nullable=False)
    center_latitude: Mapped[float | None] = mapped_column(Float)
    center_longitude: Mapped[float | None] = mapped_column(Float)
    radius_m: Mapped[float | None] = mapped_column(Float)
    polygon: Mapped[dict | None] = mapped_column(JSON)
    alert_on_enter: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alert_on_exit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class GeofenceEvent(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "geofence_events"
    __table_args__ = (Index("ix_geofence_events_company_occurred", "company_id", "occurred_at"),)

    geofence_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("geofences.id", ondelete="CASCADE"), nullable=False)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    location_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("gps_locations.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
