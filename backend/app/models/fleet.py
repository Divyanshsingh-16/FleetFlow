from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import ArchivedMixin, CompanyScopedMixin, IdTimestampMixin


class Vehicle(IdTimestampMixin, CompanyScopedMixin, ArchivedMixin, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("company_id", "registration_number", name="uq_vehicles_company_registration"),
        CheckConstraint("capacity >= 0", name="capacity_non_negative"),
        Index("ix_vehicles_company_status", "company_id", "status"),
    )

    registration_number: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(60), nullable=False)
    manufacturer: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(80))
    manufacturing_year: Mapped[int | None] = mapped_column()
    fuel_type: Mapped[str] = mapped_column(String(30), default="diesel", nullable=False)
    capacity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    capacity_unit: Mapped[str] = mapped_column(String(20), default="kg", nullable=False)
    chassis_number: Mapped[str | None] = mapped_column(String(80))
    engine_number: Mapped[str | None] = mapped_column(String(80))
    current_odometer: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    ownership_type: Mapped[str] = mapped_column(String(30), default="owned", nullable=False)
    registration_date: Mapped[date | None] = mapped_column(Date)
    insurance_expiry: Mapped[date | None] = mapped_column(Date)
    fitness_expiry: Mapped[date | None] = mapped_column(Date)
    permit_expiry: Mapped[date | None] = mapped_column(Date)
    pollution_expiry: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="available", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    documents: Mapped[list[VehicleDocument]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")


class VehicleDocument(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "vehicle_documents"
    __table_args__ = (Index("ix_vehicle_documents_company_vehicle", "company_id", "vehicle_id"),)

    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(default=0, nullable=False)
    expires_at: Mapped[date | None] = mapped_column(Date)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    vehicle: Mapped[Vehicle] = relationship(back_populates="documents")


class Driver(IdTimestampMixin, CompanyScopedMixin, ArchivedMixin, Base):
    __tablename__ = "drivers"
    __table_args__ = (
        UniqueConstraint("company_id", "license_number", name="uq_drivers_company_license"),
        Index("ix_drivers_company_status", "company_id", "status"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    address: Mapped[str | None] = mapped_column(Text)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    license_number: Mapped[str] = mapped_column(String(60), nullable=False)
    license_type: Mapped[str] = mapped_column(String(30), default="commercial", nullable=False)
    license_expiry: Mapped[date | None] = mapped_column(Date)
    joined_on: Mapped[date | None] = mapped_column(Date)
    emergency_contact: Mapped[str | None] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(30), default="available", nullable=False)
    profile_image_path: Mapped[str | None] = mapped_column(String(500))

    documents: Mapped[list[DriverDocument]] = relationship(back_populates="driver", cascade="all, delete-orphan")


class DriverDocument(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "driver_documents"

    driver_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(default=0, nullable=False)
    expires_at: Mapped[date | None] = mapped_column(Date)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    driver: Mapped[Driver] = relationship(back_populates="documents")


class MaintenanceVendor(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "maintenance_vendors"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_name: Mapped[str | None] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)


class MaintenanceRecord(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (Index("ix_maintenance_company_vehicle_date", "company_id", "vehicle_id", "service_date"),)

    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("maintenance_vendors.id", ondelete="SET NULL"))
    service_type: Mapped[str] = mapped_column(String(80), nullable=False)
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    description: Mapped[str | None] = mapped_column(Text)
    parts_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    labor_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="completed", nullable=False)
    next_service_date: Mapped[date | None] = mapped_column(Date)
    next_service_odometer: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))


class FuelRecord(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "fuel_records"
    __table_args__ = (Index("ix_fuel_company_vehicle_date", "company_id", "vehicle_id", "filled_at"),)

    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    trip_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL"))
    driver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"))
    fuel_type: Mapped[str] = mapped_column(String(30), default="diesel", nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    odometer: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    station_name: Mapped[str | None] = mapped_column(String(160))
    filled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    receipt_path: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))


class Expense(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expenses_company_category_date", "company_id", "category", "incurred_on"),)

    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="SET NULL"))
    trip_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL"))
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    incurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    receipt_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
