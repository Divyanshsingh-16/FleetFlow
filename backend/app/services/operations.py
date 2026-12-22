from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.core.exceptions import ValidationError
from app.core.files import save_upload
from app.core.pagination import PageParams
from app.models.fleet import Expense, FuelRecord, MaintenanceRecord, MaintenanceVendor
from app.repositories.fleet import (
    ExpenseRepository,
    FuelRepository,
    MaintenanceRepository,
    MaintenanceVendorRepository,
    VehicleRepository,
)
from app.schemas.fleet import (
    ExpenseCreate,
    ExpenseDecision,
    ExpenseUpdate,
    FuelRecordCreate,
    MaintenanceRecordCreate,
    MaintenanceRecordUpdate,
    MaintenanceVendorCreate,
)
from app.services.audit import record_audit
from app.services.common import utcnow


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class MaintenanceService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = MaintenanceRepository(db, self.company.id)
        self.vendors = MaintenanceVendorRepository(db, self.company.id)
        self.vehicles = VehicleRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None, vehicle_id=None, sort=None, order="desc"):
        return self.repo.paginate(params, search=search, sort=sort, order=order, filters={"vehicle_id": vehicle_id})

    def get(self, record_id: uuid.UUID) -> MaintenanceRecord:
        return self.repo.require(record_id)

    def create(self, data: MaintenanceRecordCreate) -> MaintenanceRecord:
        vehicle = self.vehicles.require(data.vehicle_id)
        if data.vendor_id:
            self.vendors.require(data.vendor_id)
        values = data.model_dump()
        record = MaintenanceRecord(
            company_id=self.company.id,
            **values,
            total_cost=_money(data.parts_cost + data.labor_cost),
            created_by=self.ctx.user.id,
        )
        self.db.add(record)
        if data.status in {"scheduled", "in_progress"} and vehicle.status not in {"on_trip"}:
            vehicle.status = "under_maintenance"
        self.vehicles.bump_odometer(vehicle.id, data.odometer)
        self.db.flush()
        record_audit(self.db, self.ctx, action="maintenance.create", entity_type="maintenance_record", entity_id=record.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(record)
        return record

    def update(self, record_id: uuid.UUID, data: MaintenanceRecordUpdate) -> MaintenanceRecord:
        record = self.repo.require(record_id)
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(record, field, value)
        record.total_cost = _money(record.parts_cost + record.labor_cost)
        vehicle = self.vehicles.require(record.vehicle_id)
        if record.status == "completed" and vehicle.status == "under_maintenance":
            vehicle.status = "available"
        elif record.status in {"scheduled", "in_progress"} and vehicle.status not in {"on_trip"}:
            vehicle.status = "under_maintenance"
        if changes.get("odometer"):
            self.vehicles.bump_odometer(vehicle.id, changes["odometer"])
        record_audit(self.db, self.ctx, action="maintenance.update", entity_type="maintenance_record", entity_id=record.id, after=data.model_dump(exclude_unset=True, mode="json"))
        self.db.commit()
        self.db.refresh(record)
        return record

    def upcoming(self, limit: int = 10) -> list[MaintenanceRecord]:
        return self.repo.upcoming(limit)

    def list_vendors(self) -> list[MaintenanceVendor]:
        return list(self.db.query(MaintenanceVendor).filter(MaintenanceVendor.company_id == self.company.id).order_by(MaintenanceVendor.name).all())

    def create_vendor(self, data: MaintenanceVendorCreate) -> MaintenanceVendor:
        vendor = MaintenanceVendor(company_id=self.company.id, **data.model_dump())
        self.db.add(vendor)
        record_audit(self.db, self.ctx, action="maintenance.vendor.create", entity_type="maintenance_vendor", entity_id=vendor.id)
        self.db.commit()
        self.db.refresh(vendor)
        return vendor


class FuelService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = FuelRepository(db, self.company.id)
        self.vehicles = VehicleRepository(db, self.company.id)

    def list(self, params: PageParams, *, vehicle_id=None, sort=None, order="desc"):
        return self.repo.paginate(params, sort=sort, order=order, filters={"vehicle_id": vehicle_id})

    def create(self, data: FuelRecordCreate) -> FuelRecord:
        vehicle = self.vehicles.require(data.vehicle_id)
        record = FuelRecord(
            company_id=self.company.id,
            **data.model_dump(),
            total_cost=_money(data.quantity * data.unit_price),
            created_by=self.ctx.user.id,
        )
        self.db.add(record)
        self.vehicles.bump_odometer(vehicle.id, data.odometer)
        self.db.flush()
        record_audit(self.db, self.ctx, action="fuel.create", entity_type="fuel_record", entity_id=record.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(record)
        return record

    def efficiency(self, vehicle_id: uuid.UUID, date_from: date | None = None, date_to: date | None = None) -> dict:
        self.vehicles.require(vehicle_id)
        liters, cost, min_odo, max_odo = self.repo.vehicle_totals(vehicle_id, date_from, date_to)
        distance = float(max_odo - min_odo) if min_odo is not None and max_odo is not None else 0.0
        liters_f = float(liters or 0)
        return {
            "vehicle_id": str(vehicle_id),
            "distance_km": round(distance, 2),
            "fuel_liters": round(liters_f, 3),
            "fuel_cost": float(cost or 0),
            "km_per_liter": round(distance / liters_f, 3) if liters_f > 0 and distance > 0 else None,
        }

    def monthly_totals(self) -> list[dict]:
        return self.repo.monthly_totals()


class ExpenseService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = ExpenseRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None, status=None, category=None, vehicle_id=None, sort=None, order="desc"):
        filters = {"status": status, "category": category, "vehicle_id": vehicle_id}
        return self.repo.paginate(params, search=search, sort=sort, order=order, filters=filters)

    def get(self, expense_id: uuid.UUID) -> Expense:
        return self.repo.require(expense_id)

    def create(self, data: ExpenseCreate) -> Expense:
        expense = Expense(
            company_id=self.company.id,
            **data.model_dump(),
            status="pending",
            submitted_by=self.ctx.user.id,
        )
        self.db.add(expense)
        self.db.flush()
        record_audit(self.db, self.ctx, action="expense.create", entity_type="expense", entity_id=expense.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def update(self, expense_id: uuid.UUID, data: ExpenseUpdate) -> Expense:
        expense = self.repo.require(expense_id)
        if expense.status == "approved":
            raise ValidationError("Approved expenses cannot be edited")
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(expense, field, value)
        record_audit(self.db, self.ctx, action="expense.update", entity_type="expense", entity_id=expense.id)
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def decide(self, expense_id: uuid.UUID, data: ExpenseDecision) -> Expense:
        expense = self.repo.require(expense_id)
        if expense.status != "pending":
            raise ValidationError("Only pending expenses can be decided")
        expense.status = data.decision
        expense.approved_by = self.ctx.user.id
        expense.approved_at = utcnow()
        record_audit(self.db, self.ctx, action=f"expense.{data.decision}", entity_type="expense", entity_id=expense.id, after={"decision": data.decision, "note": data.note})
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def upload_receipt(self, expense_id: uuid.UUID, file: UploadFile) -> Expense:
        expense = self.repo.require(expense_id)
        stored = save_upload(file.file, file.filename or "receipt", file.content_type, company_id=self.company.id, category="expense-receipts")
        expense.receipt_path = stored.path
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def category_totals(self, date_from: date | None = None, date_to: date | None = None) -> list[dict]:
        return self.repo.category_totals(date_from, date_to)

    def monthly_totals(self) -> list[dict]:
        return self.repo.monthly_totals()
