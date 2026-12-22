from __future__ import annotations

from enum import StrEnum


class VehicleStatus(StrEnum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    ON_TRIP = "on_trip"
    UNDER_MAINTENANCE = "under_maintenance"
    INACTIVE = "inactive"


class DriverStatus(StrEnum):
    AVAILABLE = "available"
    ON_TRIP = "on_trip"
    OFF_DUTY = "off_duty"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"


class ShipmentStatus(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    FAILED_DELIVERY = "failed_delivery"
    ON_HOLD = "on_hold"


SHIPMENT_TRANSITIONS: dict[str, set[str]] = {
    ShipmentStatus.DRAFT: {ShipmentStatus.CONFIRMED, ShipmentStatus.CANCELLED},
    ShipmentStatus.CONFIRMED: {
        ShipmentStatus.ASSIGNED,
        ShipmentStatus.ON_HOLD,
        ShipmentStatus.CANCELLED,
    },
    ShipmentStatus.ASSIGNED: {
        ShipmentStatus.PICKED_UP,
        ShipmentStatus.CONFIRMED,
        ShipmentStatus.ON_HOLD,
        ShipmentStatus.CANCELLED,
    },
    ShipmentStatus.PICKED_UP: {
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.FAILED_DELIVERY,
        ShipmentStatus.ON_HOLD,
    },
    ShipmentStatus.IN_TRANSIT: {
        ShipmentStatus.OUT_FOR_DELIVERY,
        ShipmentStatus.FAILED_DELIVERY,
        ShipmentStatus.ON_HOLD,
    },
    ShipmentStatus.OUT_FOR_DELIVERY: {
        ShipmentStatus.DELIVERED,
        ShipmentStatus.FAILED_DELIVERY,
        ShipmentStatus.ON_HOLD,
    },
    ShipmentStatus.ON_HOLD: {
        ShipmentStatus.CONFIRMED,
        ShipmentStatus.ASSIGNED,
        ShipmentStatus.CANCELLED,
    },
    ShipmentStatus.FAILED_DELIVERY: {
        ShipmentStatus.OUT_FOR_DELIVERY,
        ShipmentStatus.ON_HOLD,
        ShipmentStatus.CANCELLED,
    },
    ShipmentStatus.DELIVERED: set(),
    ShipmentStatus.CANCELLED: set(),
}

SHIPMENT_TERMINAL_STATUSES = {
    ShipmentStatus.DELIVERED,
    ShipmentStatus.CANCELLED,
}


class TripStatus(StrEnum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


TRIP_ACTIVE_STATUSES = {TripStatus.SCHEDULED, TripStatus.IN_PROGRESS}


class ExpenseStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ExpenseCategory(StrEnum):
    FUEL = "fuel"
    MAINTENANCE = "maintenance"
    TOLLS = "tolls"
    DRIVER_ALLOWANCE = "driver_allowance"
    PARKING = "parking"
    INSURANCE = "insurance"
    PERMITS = "permits"
    OTHER = "other"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class StopKind(StrEnum):
    PICKUP = "pickup"
    DELIVERY = "delivery"


class StopStatus(StrEnum):
    PENDING = "pending"
    ARRIVED = "arrived"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class DeviceStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    OFFLINE = "offline"


class LocationSource(StrEnum):
    DEVICE = "device"
    SIMULATOR = "simulator"
    MOBILE = "mobile"
