from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.common import ORMModel


# ---------- Customers ----------
class CustomerBase(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    contact_name: str | None = Field(None, max_length=180)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=40)
    address: str | None = None
    city: str | None = Field(None, max_length=120)
    country: str | None = Field(None, max_length=120)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    notes: str | None = None


class CustomerCreate(CustomerBase):
    code: str | None = Field(None, max_length=30)
    user_id: UUID | None = None


class CustomerUpdate(BaseModel):
    name: str | None = None
    user_id: UUID | None = None
    contact_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    notes: str | None = None
    status: str | None = Field(None, pattern="^(active|inactive)$")


class CustomerOut(CustomerBase, ORMModel):
    id: UUID
    company_id: UUID
    code: str
    user_id: UUID | None
    status: str
    archived_at: datetime | None
    created_at: datetime


# ---------- Shipments ----------
class ShipmentFields(BaseModel):
    pickup_address: str = Field(min_length=3)
    pickup_latitude: float | None = Field(None, ge=-90, le=90)
    pickup_longitude: float | None = Field(None, ge=-180, le=180)
    delivery_address: str = Field(min_length=3)
    delivery_latitude: float | None = Field(None, ge=-90, le=90)
    delivery_longitude: float | None = Field(None, ge=-180, le=180)
    cargo_description: str | None = None
    cargo_weight: Decimal = Field(Decimal("0"), ge=0)
    cargo_volume: Decimal | None = Field(None, ge=0)
    priority: str = Field("normal", pattern="^(low|normal|high|urgent)$")
    expected_pickup_at: datetime | None = None
    expected_delivery_at: datetime | None = None
    special_instructions: str | None = None

    @model_validator(mode="after")
    def _delivery_after_pickup(self):
        if self.expected_pickup_at and self.expected_delivery_at and self.expected_delivery_at < self.expected_pickup_at:
            raise ValueError("expected_delivery_at must be after expected_pickup_at")
        return self


class ShipmentCreate(ShipmentFields):
    customer_id: UUID
    status: str = Field("draft", pattern="^(draft|confirmed)$")


class PortalShipmentRequest(ShipmentFields):
    """Customer-portal request: the customer is resolved from the signed-in user."""


class ShipmentUpdate(BaseModel):
    customer_id: UUID | None = None
    pickup_address: str | None = None
    pickup_latitude: float | None = None
    pickup_longitude: float | None = None
    delivery_address: str | None = None
    delivery_latitude: float | None = None
    delivery_longitude: float | None = None
    cargo_description: str | None = None
    cargo_weight: Decimal | None = Field(None, ge=0)
    cargo_volume: Decimal | None = None
    priority: str | None = Field(None, pattern="^(low|normal|high|urgent)$")
    expected_pickup_at: datetime | None = None
    expected_delivery_at: datetime | None = None
    special_instructions: str | None = None


class ShipmentStatusUpdate(BaseModel):
    status: str
    note: str | None = None


class ShipmentOut(ShipmentFields, ORMModel):
    customer_id: UUID
    id: UUID
    company_id: UUID
    shipment_number: str
    status: str
    delivered_at: datetime | None
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime
    customer_name: str | None = None


class ShipmentStatusHistoryOut(ORMModel):
    id: UUID
    from_status: str | None
    to_status: str
    note: str | None
    changed_by: UUID | None
    created_at: datetime


class ShipmentTimeline(BaseModel):
    shipment: ShipmentOut
    history: list[ShipmentStatusHistoryOut]
    trip_id: UUID | None = None
    trip_number: str | None = None
    delivery_proof_id: UUID | None = None


# ---------- Trips ----------
class TripStopInput(BaseModel):
    kind: str = Field(pattern="^(pickup|delivery)$")
    address: str
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    shipment_id: UUID | None = None
    notes: str | None = None


class TripCreate(BaseModel):
    start_location: str = Field(min_length=3)
    destination: str = Field(min_length=3)
    start_latitude: float | None = None
    start_longitude: float | None = None
    destination_latitude: float | None = None
    destination_longitude: float | None = None
    planned_distance_km: Decimal | None = Field(None, ge=0)
    estimated_start: datetime | None = None
    estimated_arrival: datetime | None = None
    shipment_ids: list[UUID] = Field(default_factory=list)
    vehicle_id: UUID | None = None
    driver_id: UUID | None = None
    notes: str | None = None
    stops: list[TripStopInput] = Field(default_factory=list)


class TripUpdate(BaseModel):
    start_location: str | None = None
    destination: str | None = None
    start_latitude: float | None = None
    start_longitude: float | None = None
    destination_latitude: float | None = None
    destination_longitude: float | None = None
    planned_distance_km: Decimal | None = Field(None, ge=0)
    estimated_start: datetime | None = None
    estimated_arrival: datetime | None = None
    notes: str | None = None


class TripAssign(BaseModel):
    vehicle_id: UUID | None = None
    driver_id: UUID | None = None


class TripOut(ORMModel):
    id: UUID
    company_id: UUID
    trip_number: str
    vehicle_id: UUID | None
    driver_id: UUID | None
    start_location: str
    destination: str
    start_latitude: float | None
    start_longitude: float | None
    destination_latitude: float | None
    destination_longitude: float | None
    planned_distance_km: Decimal | None
    actual_distance_km: Decimal | None
    estimated_start: datetime | None
    estimated_arrival: datetime | None
    actual_start: datetime | None
    actual_completion: datetime | None
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    vehicle_registration: str | None = None
    driver_name: str | None = None
    shipment_ids: list[UUID] = Field(default_factory=list)


class TripStopOut(ORMModel):
    id: UUID
    sequence: int
    kind: str
    address: str
    latitude: float | None
    longitude: float | None
    shipment_id: UUID | None
    status: str
    arrived_at: datetime | None
    completed_at: datetime | None
    notes: str | None


class TripDetail(TripOut):
    stops: list[TripStopOut] = Field(default_factory=list)
    shipments: list[ShipmentOut] = Field(default_factory=list)
    expenses_total: float = 0


class TripCompleteRequest(BaseModel):
    actual_distance_km: Decimal | None = Field(None, ge=0)
    notes: str | None = None


class TripStopUpdate(BaseModel):
    status: str = Field(pattern="^(pending|arrived|completed|skipped)$")
    notes: str | None = None


# ---------- Delivery proof ----------
class DeliveryProofCreate(BaseModel):
    receiver_name: str = Field(min_length=2, max_length=180)
    receiver_phone: str | None = Field(None, max_length=40)
    delivered_at: datetime | None = None
    notes: str | None = None
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    signature_data_url: str | None = None


class DeliveryProofOut(ORMModel):
    id: UUID
    company_id: UUID
    shipment_id: UUID
    trip_id: UUID | None
    receiver_name: str
    receiver_phone: str | None
    delivered_at: datetime
    photo_path: str | None
    signature_path: str | None
    notes: str | None
    latitude: float | None
    longitude: float | None
    created_by: UUID | None
    created_at: datetime
