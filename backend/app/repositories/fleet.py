from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.models.fleet import (
    Driver,
    DriverDocument,
    Expense,
    FuelRecord,
    MaintenanceRecord,
    MaintenanceVendor,
    Vehicle,
    VehicleDocument,
)
from app.repositories.base import BaseRepository


class VehicleRepository(BaseRepository[Vehicle]):
    model = Vehicle
    searchable = ("registration_number", "name", "vehicle_type", "manufacturer", "model")
    sortable = ("registration_number", "name", "status", "current_odometer", "created_at")

    def by_registration(self, registration: str) -> Vehicle | None:
        return self.find_one(registration_number=registration)

    def expiring_documents(self, within_days: int = 30) -> list[dict]:
        limit = date.today() + timedelta(days=within_days)
        results: list[dict] = []
        fields = {
            "insurance": Vehicle.insurance_expiry,
            "fitness": Vehicle.fitness_expiry,
            "permit": Vehicle.permit_expiry,
            "pollution": Vehicle.pollution_expiry,
        }
        for label, column in fields.items():
            rows = self.db.execute(
                self.scoped()
                .where(column.is_not(None), column <= limit)
                .order_by(column.asc())
            ).scalars().all()
            for vehicle in rows:
                expiry = getattr(vehicle, f"{label}_expiry")
                results.append(
                    {
                        "vehicle_id": str(vehicle.id),
                        "registration_number": vehicle.registration_number,
                        "document": label,
                        "expires_on": expiry.isoformat() if expiry else None,
                        "days_left": (expiry - date.today()).days if expiry else None,
                    }
                )
        return sorted(results, key=lambda row: row["expires_on"] or "9999")[:20]

    def status_counts(self) -> dict[str, int]:
        rows = self.db.execute(
            select(Vehicle.status, func.count()).where(
                Vehicle.company_id == self.company_id, Vehicle.archived_at.is_(None)
            ).group_by(Vehicle.status)
        ).all()
        return {status: count for status, count in rows}

    def bump_odometer(self, vehicle_id: uuid.UUID, odometer: Decimal | None) -> None:
        if odometer is None:
            return
        vehicle = self.get(vehicle_id)
        if vehicle and odometer > vehicle.current_odometer:
            vehicle.current_odometer = odometer


class VehicleDocumentRepository(BaseRepository[VehicleDocument]):
    model = VehicleDocument
    sortable = ("created_at", "expires_at")


class DriverRepository(BaseRepository[Driver]):
    model = Driver
    searchable = ("full_name", "phone", "license_number", "email")
    sortable = ("full_name", "status", "created_at", "license_expiry")

    def expiring_licenses(self, within_days: int = 30) -> list[Driver]:
        limit = date.today() + timedelta(days=within_days)
        return list(
            self.db.execute(
                self.scoped()
                .where(Driver.license_expiry.is_not(None), Driver.license_expiry <= limit)
                .order_by(Driver.license_expiry.asc())
                .limit(20)
            ).scalars()
        )

    def by_user(self, user_id: uuid.UUID) -> Driver | None:
        return self.find_one(user_id=user_id)


class DriverDocumentRepository(BaseRepository[DriverDocument]):
    model = DriverDocument
    sortable = ("created_at", "expires_at")


class MaintenanceRepository(BaseRepository[MaintenanceRecord]):
    model = MaintenanceRecord
    searchable = ("service_type", "description")
    sortable = ("service_date", "total_cost", "created_at")

    def upcoming(self, limit: int = 10) -> list[MaintenanceRecord]:
        stmt = (
            self.scoped()
            .where(MaintenanceRecord.next_service_date.is_not(None), MaintenanceRecord.status != "cancelled")
            .order_by(MaintenanceRecord.next_service_date.asc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars())

    def total_cost_between(self, date_from: date, date_to: date) -> Decimal:
        value = self.db.execute(
            select(func.coalesce(func.sum(MaintenanceRecord.total_cost), 0)).where(
                MaintenanceRecord.company_id == self.company_id,
                MaintenanceRecord.service_date >= date_from,
                MaintenanceRecord.service_date <= date_to,
            )
        ).scalar_one()
        return Decimal(value)


class MaintenanceVendorRepository(BaseRepository[MaintenanceVendor]):
    model = MaintenanceVendor
    searchable = ("name", "contact_name", "phone")


class FuelRepository(BaseRepository[FuelRecord]):
    model = FuelRecord
    searchable = ("station_name",)
    sortable = ("filled_at", "total_cost", "quantity")

    def vehicle_totals(self, vehicle_id: uuid.UUID, date_from: date | None = None, date_to: date | None = None):
        stmt = select(
            func.coalesce(func.sum(FuelRecord.quantity), 0),
            func.coalesce(func.sum(FuelRecord.total_cost), 0),
            func.min(FuelRecord.odometer),
            func.max(FuelRecord.odometer),
        ).where(FuelRecord.company_id == self.company_id, FuelRecord.vehicle_id == vehicle_id)
        if date_from:
            stmt = stmt.where(FuelRecord.filled_at >= date_from)
        if date_to:
            stmt = stmt.where(FuelRecord.filled_at <= date_to)
        return self.db.execute(stmt).one()

    def monthly_totals(self) -> list[dict]:
        month = func.date_trunc("month", FuelRecord.filled_at)
        rows = self.db.execute(
            select(month.label("month"), func.sum(FuelRecord.quantity), func.sum(FuelRecord.total_cost))
            .where(FuelRecord.company_id == self.company_id)
            .group_by(month)
            .order_by(month)
        ).all()
        return [
            {"month": row[0].date().isoformat() if row[0] else None, "liters": float(row[1] or 0), "cost": float(row[2] or 0)}
            for row in rows
        ]


class ExpenseRepository(BaseRepository[Expense]):
    model = Expense
    searchable = ("description", "category")
    sortable = ("incurred_on", "amount", "created_at", "status")

    def monthly_totals(self, status: str | None = "approved") -> list[dict]:
        month = func.date_trunc("month", Expense.incurred_on)
        stmt = (
            select(month.label("month"), func.sum(Expense.amount))
            .where(Expense.company_id == self.company_id)
            .group_by(month)
            .order_by(month)
        )
        if status:
            stmt = stmt.where(Expense.status == status)
        rows = self.db.execute(stmt).all()
        return [{"month": row[0].date().isoformat() if row[0] else None, "amount": float(row[1] or 0)} for row in rows]

    def category_totals(self, date_from: date | None = None, date_to: date | None = None) -> list[dict]:
        stmt = (
            select(Expense.category, func.sum(Expense.amount), func.count())
            .where(Expense.company_id == self.company_id, Expense.status == "approved")
            .group_by(Expense.category)
        )
        if date_from:
            stmt = stmt.where(Expense.incurred_on >= date_from)
        if date_to:
            stmt = stmt.where(Expense.incurred_on <= date_to)
        return [
            {"category": row[0], "amount": float(row[1] or 0), "count": int(row[2])}
            for row in self.db.execute(stmt).all()
        ]
