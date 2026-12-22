from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


# ---------- Vehicles ----------
class VehicleBase(BaseModel):
    registration_number: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    vehicle_type: str = Field(min_length=2, max_length=60)
    manufacturer: str | None = Field(None, max_length=80)
    model: str | None = Field(None, max_length=80)
    manufacturing_year: int | None = Field(None, ge=1900, le=2100)
    fuel_type: str = Field("diesel", max_length=30)
    capacity: Decimal = Field(Decimal("0"), ge=0)
    capacity_unit: str = Field("kg", max_length=20)
    chassis_number: str | None = Field(None, max_length=80)
    engine_number: str | None = Field(None, max_length=80)
    current_odometer: Decimal = Field(Decimal("0"), ge=0)
    ownership_type: str = Field("owned", max_length=30)
    registration_date: date | None = None
    insurance_expiry: date | None = None
    fitness_expiry: date | None = None
    permit_expiry: date | None = None
    pollution_expiry: date | None = None
    notes: str | None = None


class VehicleCreate(VehicleBase):
    status: str = Field("available", pattern="^(available|assigned|on_trip|under_maintenance|inactive)$")


class VehicleUpdate(BaseModel):
    registration_number: str | None = Field(None, min_length=2, max_length=40)
    name: str | None = Field(None, min_length=2, max_length=120)
    vehicle_type: str | None = Field(None, min_length=2, max_length=60)
    manufacturer: str | None = None
    model: str | None = None
    manufacturing_year: int | None = Field(None, ge=1900, le=2100)
    fuel_type: str | None = None
    capacity: Decimal | None = Field(None, ge=0)
    capacity_unit: str | None = None
    chassis_number: str | None = None
    engine_number: str | None = None
    current_odometer: Decimal | None = Field(None, ge=0)
    ownership_type: str | None = None
    registration_date: date | None = None
    insurance_expiry: date | None = None
    fitness_expiry: date | None = None
    permit_expiry: date | None = None
    pollution_expiry: date | None = None
    status: str | None = Field(None, pattern="^(available|assigned|on_trip|under_maintenance|inactive)$")
    notes: str | None = None


class VehicleOut(VehicleBase, ORMModel):
    id: UUID
    company_id: UUID
    status: str
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class VehicleDocumentOut(ORMModel):
    id: UUID
    vehicle_id: UUID
    document_type: str
    file_name: str
    mime_type: str
    size_bytes: int
    expires_at: date | None
    uploaded_by: UUID | None
    created_at: datetime


# ---------- Drivers ----------
class DriverBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=180)
    email: EmailStr | None = None
    phone: str = Field(min_length=3, max_length=40)
    address: str | None = None
    date_of_birth: date | None = None
    license_number: str = Field(min_length=2, max_length=60)
    license_type: str = Field("commercial", max_length=30)
    license_expiry: date | None = None
    joined_on: date | None = None
    emergency_contact: str | None = Field(None, max_length=180)


class DriverCreate(DriverBase):
    status: str = Field("available", pattern="^(available|on_trip|off_duty|suspended|inactive)$")
    user_id: UUID | None = None


class DriverUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=180)
    email: EmailStr | None = None
    phone: str | None = Field(None, min_length=3, max_length=40)
    address: str | None = None
    date_of_birth: date | None = None
    license_number: str | None = Field(None, min_length=2, max_length=60)
    license_type: str | None = None
    license_expiry: date | None = None
    joined_on: date | None = None
    emergency_contact: str | None = None
    status: str | None = Field(None, pattern="^(available|on_trip|off_duty|suspended|inactive)$")


class DriverOut(DriverBase, ORMModel):
    id: UUID
    company_id: UUID
    user_id: UUID | None
    status: str
    profile_image_path: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DriverDocumentOut(ORMModel):
    id: UUID
    driver_id: UUID
    document_type: str
    file_name: str
    mime_type: str
    size_bytes: int
    expires_at: date | None
    uploaded_by: UUID | None
    created_at: datetime


class DriverPerformance(BaseModel):
    driver_id: UUID
    full_name: str
    trips_completed: int
    deliveries_completed: int
    deliveries_failed: int
    distance_covered_km: float
    on_time_rate: float
    success_rate: float


# ---------- Maintenance ----------
class MaintenanceVendorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    contact_name: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None


class MaintenanceVendorOut(ORMModel):
    id: UUID
    company_id: UUID
    name: str
    contact_name: str | None
    phone: str | None
    email: str | None
    address: str | None
    is_active: bool
    created_at: datetime


class MaintenanceRecordCreate(BaseModel):
    vehicle_id: UUID
    vendor_id: UUID | None = None
    service_type: str = Field(min_length=2, max_length=80)
    service_date: date
    odometer: Decimal | None = Field(None, ge=0)
    description: str | None = None
    parts_cost: Decimal = Field(Decimal("0"), ge=0)
    labor_cost: Decimal = Field(Decimal("0"), ge=0)
    status: str = Field("completed", pattern="^(scheduled|in_progress|completed|cancelled)$")
    next_service_date: date | None = None
    next_service_odometer: Decimal | None = Field(None, ge=0)


class MaintenanceRecordUpdate(BaseModel):
    vendor_id: UUID | None = None
    service_type: str | None = None
    service_date: date | None = None
    odometer: Decimal | None = None
    description: str | None = None
    parts_cost: Decimal | None = Field(None, ge=0)
    labor_cost: Decimal | None = Field(None, ge=0)
    status: str | None = None
    next_service_date: date | None = None
    next_service_odometer: Decimal | None = None


class MaintenanceRecordOut(ORMModel):
    id: UUID
    company_id: UUID
    vehicle_id: UUID
    vendor_id: UUID | None
    service_type: str
    service_date: date
    odometer: Decimal | None
    description: str | None
    parts_cost: Decimal
    labor_cost: Decimal
    total_cost: Decimal
    status: str
    next_service_date: date | None
    next_service_odometer: Decimal | None
    created_at: datetime


# ---------- Fuel ----------
class FuelRecordCreate(BaseModel):
    vehicle_id: UUID
    trip_id: UUID | None = None
    driver_id: UUID | None = None
    fuel_type: str = "diesel"
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    odometer: Decimal | None = Field(None, ge=0)
    station_name: str | None = None
    filled_at: datetime


class FuelRecordOut(ORMModel):
    id: UUID
    company_id: UUID
    vehicle_id: UUID
    trip_id: UUID | None
    driver_id: UUID | None
    fuel_type: str
    quantity: Decimal
    unit_price: Decimal
    total_cost: Decimal
    odometer: Decimal | None
    station_name: str | None
    filled_at: datetime
    created_at: datetime


class FuelEfficiency(BaseModel):
    vehicle_id: UUID
    distance_km: float
    fuel_liters: float
    km_per_liter: float | None


# ---------- Expenses ----------
class ExpenseCreate(BaseModel):
    vehicle_id: UUID | None = None
    trip_id: UUID | None = None
    category: str = Field(pattern="^(fuel|maintenance|tolls|driver_allowance|parking|insurance|permits|other)$")
    amount: Decimal = Field(gt=0)
    currency: str = Field("USD", min_length=3, max_length=3)
    description: str | None = None
    incurred_on: date


class ExpenseUpdate(BaseModel):
    vehicle_id: UUID | None = None
    trip_id: UUID | None = None
    category: str | None = None
    amount: Decimal | None = Field(None, gt=0)
    description: str | None = None
    incurred_on: date | None = None


class ExpenseDecision(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    note: str | None = None


class ExpenseOut(ORMModel):
    id: UUID
    company_id: UUID
    vehicle_id: UUID | None
    trip_id: UUID | None
    category: str
    amount: Decimal
    currency: str
    description: str | None
    incurred_on: date
    receipt_path: str | None
    status: str
    submitted_by: UUID | None
    approved_by: UUID | None
    approved_at: datetime | None
    created_at: datetime
