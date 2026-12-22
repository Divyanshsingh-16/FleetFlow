from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select

from app.models.tracking import Geofence, GeofenceEvent, GpsDevice, GpsLocation
from app.repositories.base import BaseRepository


class GpsDeviceRepository(BaseRepository[GpsDevice]):
    model = GpsDevice
    searchable = ("serial_number", "label")
    sortable = ("serial_number", "last_seen_at", "created_at")

    def by_serial(self, serial: str) -> GpsDevice | None:
        return self.db.execute(select(GpsDevice).where(GpsDevice.serial_number == serial)).scalars().first()


class GpsLocationRepository(BaseRepository[GpsLocation]):
    model = GpsLocation

    def by_idempotency_key(self, key: str) -> GpsLocation | None:
        return self.db.execute(select(GpsLocation).where(GpsLocation.idempotency_key == key)).scalars().first()

    def latest_for_vehicle(self, vehicle_id: uuid.UUID) -> GpsLocation | None:
        return self.db.execute(
            self.scoped()
            .where(GpsLocation.vehicle_id == vehicle_id)
            .order_by(GpsLocation.recorded_at.desc())
            .limit(1)
        ).scalars().first()

    def latest_per_vehicle(self) -> list[GpsLocation]:
        # DISTINCT ON is PostgreSQL-specific; uses the (company_id, vehicle_id, recorded_at) index.
        from sqlalchemy.dialects.postgresql import distinct_on

        stmt = (
            select(GpsLocation)
            .where(GpsLocation.company_id == self.company_id)
            .order_by(GpsLocation.vehicle_id, GpsLocation.recorded_at.desc())
            .ext(distinct_on(GpsLocation.vehicle_id))
        )
        return list(self.db.execute(stmt).scalars().all())

    def history(
        self,
        vehicle_id: uuid.UUID,
        *,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        limit: int = 500,
    ) -> list[GpsLocation]:
        stmt = self.scoped().where(GpsLocation.vehicle_id == vehicle_id)
        if date_from:
            stmt = stmt.where(GpsLocation.recorded_at >= date_from)
        if date_to:
            stmt = stmt.where(GpsLocation.recorded_at <= date_to)
        return list(self.db.execute(stmt.order_by(GpsLocation.recorded_at.asc()).limit(limit)).scalars())

    def purge_before(self, cutoff: datetime) -> int:
        rows = self.db.execute(select(GpsLocation).where(GpsLocation.recorded_at < cutoff)).scalars().all()
        for row in rows:
            self.db.delete(row)
        return len(rows)


class GeofenceRepository(BaseRepository[Geofence]):
    model = Geofence
    searchable = ("name", "description")
    sortable = ("name", "created_at")

    def active(self) -> list[Geofence]:
        return list(self.db.execute(self.scoped().where(Geofence.is_active.is_(True))).scalars())


class GeofenceEventRepository(BaseRepository[GeofenceEvent]):
    model = GeofenceEvent
    sortable = ("occurred_at",)

    def last_event(self, geofence_id: uuid.UUID, vehicle_id: uuid.UUID) -> GeofenceEvent | None:
        return self.db.execute(
            self.scoped()
            .where(GeofenceEvent.geofence_id == geofence_id, GeofenceEvent.vehicle_id == vehicle_id)
            .order_by(GeofenceEvent.occurred_at.desc())
            .limit(1)
        ).scalars().first()
