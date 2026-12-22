import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import ArchivedMixin, CompanyScopedMixin, IdTimestampMixin


class Customer(IdTimestampMixin, CompanyScopedMixin, ArchivedMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_customers_company_code"),
        Index("ix_customers_company_name", "company_id", "name"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    contact_name: Mapped[str | None] = mapped_column(String(180))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(40))
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(120))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class Shipment(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint("company_id", "shipment_number", name="uq_shipments_company_number"),
        CheckConstraint("cargo_weight >= 0", name="cargo_weight_non_negative"),
        Index("ix_shipments_company_status", "company_id", "status"),
        Index("ix_shipments_company_customer", "company_id", "customer_id"),
    )

    shipment_number: Mapped[str] = mapped_column(String(40), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    pickup_address: Mapped[str] = mapped_column(Text, nullable=False)
    pickup_latitude: Mapped[float | None] = mapped_column(Float)
    pickup_longitude: Mapped[float | None] = mapped_column(Float)
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_latitude: Mapped[float | None] = mapped_column(Float)
    delivery_longitude: Mapped[float | None] = mapped_column(Float)
    cargo_description: Mapped[str | None] = mapped_column(Text)
    cargo_weight: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    cargo_volume: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    expected_pickup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    special_instructions: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    customer: Mapped["Customer"] = relationship(lazy="joined")
    status_history: Mapped[list["ShipmentStatusHistory"]] = relationship(back_populates="shipment", cascade="all, delete-orphan")


class ShipmentStatusHistory(IdTimestampMixin, Base):
    __tablename__ = "shipment_status_history"
    __table_args__ = (Index("ix_shipment_history_shipment_created", "shipment_id", "created_at"),)

    shipment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    shipment: Mapped["Shipment"] = relationship(back_populates="status_history")


class Trip(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        UniqueConstraint("company_id", "trip_number", name="uq_trips_company_number"),
        Index("ix_trips_company_status", "company_id", "status"),
        Index("ix_trips_company_vehicle_status", "company_id", "vehicle_id", "status"),
        Index("ix_trips_company_driver_status", "company_id", "driver_id", "status"),
    )

    trip_number: Mapped[str] = mapped_column(String(40), nullable=False)
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="SET NULL"))
    driver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"))
    start_location: Mapped[str] = mapped_column(Text, nullable=False)
    destination: Mapped[str] = mapped_column(Text, nullable=False)
    start_latitude: Mapped[float | None] = mapped_column(Float)
    start_longitude: Mapped[float | None] = mapped_column(Float)
    destination_latitude: Mapped[float | None] = mapped_column(Float)
    destination_longitude: Mapped[float | None] = mapped_column(Float)
    planned_route: Mapped[dict | None] = mapped_column(JSON)
    actual_route: Mapped[dict | None] = mapped_column(JSON)
    planned_distance_km: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    actual_distance_km: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    estimated_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estimated_arrival: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_completion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    vehicle: Mapped["Vehicle | None"] = relationship(lazy="joined")  # noqa: F821
    driver: Mapped["Driver | None"] = relationship(lazy="joined")  # noqa: F821
    stops: Mapped[list["TripStop"]] = relationship(back_populates="trip", cascade="all, delete-orphan", order_by="TripStop.sequence")
    shipment_links: Mapped[list["TripShipment"]] = relationship(back_populates="trip", cascade="all, delete-orphan")


class TripShipment(IdTimestampMixin, Base):
    __tablename__ = "trip_shipments"
    __table_args__ = (UniqueConstraint("trip_id", "shipment_id", name="uq_trip_shipments_trip_shipment"),)

    trip_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    shipment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False)
    stop_order: Mapped[int] = mapped_column(default=0, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="shipment_links")
    shipment: Mapped["Shipment"] = relationship(lazy="joined")


class TripStop(IdTimestampMixin, Base):
    __tablename__ = "trip_stops"
    __table_args__ = (UniqueConstraint("trip_id", "sequence", name="uq_trip_stops_trip_sequence"),)

    trip_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    shipment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="SET NULL"))
    sequence: Mapped[int] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    trip: Mapped["Trip"] = relationship(back_populates="stops")


class DeliveryProof(IdTimestampMixin, CompanyScopedMixin, Base):
    __tablename__ = "delivery_proofs"
    __table_args__ = (Index("ix_delivery_proofs_company_shipment", "company_id", "shipment_id"),)

    shipment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False)
    trip_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL"))
    receiver_name: Mapped[str] = mapped_column(String(180), nullable=False)
    receiver_phone: Mapped[str | None] = mapped_column(String(40))
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    photo_path: Mapped[str | None] = mapped_column(String(500))
    signature_path: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
