from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select

from app.models.logistics import (
    Customer,
    DeliveryProof,
    Shipment,
    ShipmentStatusHistory,
    Trip,
    TripShipment,
    TripStop,
)
from app.repositories.base import BaseRepository


class CustomerRepository(BaseRepository[Customer]):
    model = Customer
    searchable = ("name", "code", "email", "phone", "city")
    sortable = ("name", "code", "created_at")


class ShipmentRepository(BaseRepository[Shipment]):
    model = Shipment
    searchable = ("shipment_number", "pickup_address", "delivery_address", "cargo_description")
    sortable = ("shipment_number", "status", "expected_delivery_at", "created_at", "priority")

    def for_customer_user(self, user_id: uuid.UUID):
        return self.scoped().join(Customer, Shipment.customer_id == Customer.id).where(Customer.user_id == user_id)

    def counts_by_status(self) -> dict[str, int]:
        rows = self.db.execute(
            select(Shipment.status, func.count())
            .where(Shipment.company_id == self.company_id)
            .group_by(Shipment.status)
        ).all()
        return {status: count for status, count in rows}

    def monthly_volume(self) -> list[dict]:
        month = func.date_trunc("month", Shipment.created_at)
        rows = self.db.execute(
            select(month.label("month"), func.count())
            .where(Shipment.company_id == self.company_id)
            .group_by(month)
            .order_by(month)
        ).all()
        return [{"month": row[0].date().isoformat() if row[0] else None, "count": int(row[1])} for row in rows]

    def delivery_stats(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        stmt = select(Shipment.status, func.count()).where(Shipment.company_id == self.company_id)
        if date_from:
            stmt = stmt.where(func.date(Shipment.created_at) >= date_from)
        if date_to:
            stmt = stmt.where(func.date(Shipment.created_at) <= date_to)
        counts = {status: count for status, count in self.db.execute(stmt.group_by(Shipment.status)).all()}
        delivered = counts.get("delivered", 0)
        failed = counts.get("failed_delivery", 0)
        attempts = delivered + failed
        return {
            "delivered": delivered,
            "failed": failed,
            "total": sum(counts.values()),
            "success_rate": round(delivered / attempts * 100, 2) if attempts else 0.0,
            "by_status": counts,
        }


class ShipmentHistoryRepository(BaseRepository[ShipmentStatusHistory]):
    model = ShipmentStatusHistory

    def for_shipment(self, shipment_id: uuid.UUID) -> list[ShipmentStatusHistory]:
        return list(
            self.db.execute(
                select(ShipmentStatusHistory)
                .where(ShipmentStatusHistory.shipment_id == shipment_id)
                .order_by(ShipmentStatusHistory.created_at.asc())
            ).scalars()
        )


class TripRepository(BaseRepository[Trip]):
    model = Trip
    searchable = ("trip_number", "start_location", "destination")
    sortable = ("trip_number", "status", "estimated_start", "created_at")

    def active_conflict(self, *, vehicle_id: uuid.UUID | None = None, driver_id: uuid.UUID | None = None, exclude_trip_id: uuid.UUID | None = None) -> Trip | None:
        stmt = self.scoped().where(Trip.status.in_(("scheduled", "in_progress")))
        if exclude_trip_id:
            stmt = stmt.where(Trip.id != exclude_trip_id)
        if vehicle_id:
            conflict = self.db.execute(stmt.where(Trip.vehicle_id == vehicle_id)).scalars().first()
            if conflict:
                return conflict
        if driver_id:
            conflict = self.db.execute(stmt.where(Trip.driver_id == driver_id)).scalars().first()
            if conflict:
                return conflict
        return None

    def for_driver_user(self, user_id: uuid.UUID):
        from app.models.fleet import Driver

        return self.scoped().join(Driver, Trip.driver_id == Driver.id).where(Driver.user_id == user_id)

    def counts_by_status(self) -> dict[str, int]:
        rows = self.db.execute(
            select(Trip.status, func.count()).where(Trip.company_id == self.company_id).group_by(Trip.status)
        ).all()
        return {status: count for status, count in rows}

    def shipments(self, trip_id: uuid.UUID) -> list[Shipment]:
        stmt = (
            select(Shipment)
            .join(TripShipment, TripShipment.shipment_id == Shipment.id)
            .where(TripShipment.trip_id == trip_id)
            .order_by(TripShipment.stop_order)
        )
        return list(self.db.execute(stmt).unique().scalars().all())


class TripStopRepository(BaseRepository[TripStop]):
    model = TripStop

    def for_trip(self, trip_id: uuid.UUID) -> list[TripStop]:
        return list(
            self.db.execute(
                select(TripStop).where(TripStop.trip_id == trip_id).order_by(TripStop.sequence)
            ).scalars()
        )


class DeliveryProofRepository(BaseRepository[DeliveryProof]):
    model = DeliveryProof
    sortable = ("delivered_at", "created_at")

    def for_shipment(self, shipment_id: uuid.UUID) -> DeliveryProof | None:
        return self.db.execute(
            self.scoped().where(DeliveryProof.shipment_id == shipment_id).order_by(DeliveryProof.created_at.desc())
        ).scalars().first()
