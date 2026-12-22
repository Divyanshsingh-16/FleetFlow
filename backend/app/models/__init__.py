from __future__ import annotations

from app.models.audit import AuditLog
from app.models.base import Base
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
from app.models.logistics import (
    Customer,
    DeliveryProof,
    Shipment,
    ShipmentStatusHistory,
    Trip,
    TripShipment,
    TripStop,
)
from app.models.notifications import Notification, NotificationPreference
from app.models.tenancy import (
    AuthToken,
    Company,
    CompanyMembership,
    Permission,
    RefreshToken,
    Role,
    User,
    membership_roles,
    role_permissions,
)
from app.models.tracking import Geofence, GeofenceEvent, GpsDevice, GpsLocation

__all__ = [
    "Base",
    "AuditLog",
    "AuthToken",
    "Company",
    "CompanyMembership",
    "Customer",
    "DeliveryProof",
    "Driver",
    "DriverDocument",
    "Expense",
    "FuelRecord",
    "Geofence",
    "GeofenceEvent",
    "GpsDevice",
    "GpsLocation",
    "MaintenanceRecord",
    "MaintenanceVendor",
    "Notification",
    "NotificationPreference",
    "Permission",
    "RefreshToken",
    "Role",
    "Shipment",
    "ShipmentStatusHistory",
    "Trip",
    "TripShipment",
    "TripStop",
    "User",
    "Vehicle",
    "VehicleDocument",
    "membership_roles",
    "role_permissions",
]
