from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDef:
    code: str
    description: str


PERMISSIONS: list[PermissionDef] = [
    PermissionDef("platform:manage", "Manage platform companies and configuration"),
    PermissionDef("company:read", "View company settings"),
    PermissionDef("company:manage", "Update company settings"),
    PermissionDef("users:read", "View company users"),
    PermissionDef("users:manage", "Invite, update, deactivate company users"),
    PermissionDef("roles:read", "View roles and permissions"),
    PermissionDef("roles:manage", "Create and change roles"),
    PermissionDef("audit:read", "View audit logs"),
    PermissionDef("vehicles:read", "View vehicles"),
    PermissionDef("vehicles:manage", "Create, update, archive vehicles"),
    PermissionDef("documents:manage", "Upload and manage vehicle/driver documents"),
    PermissionDef("drivers:read", "View drivers"),
    PermissionDef("drivers:manage", "Create and update drivers"),
    PermissionDef("maintenance:read", "View maintenance"),
    PermissionDef("maintenance:manage", "Manage maintenance records and vendors"),
    PermissionDef("fuel:read", "View fuel records"),
    PermissionDef("fuel:manage", "Record fuel purchases"),
    PermissionDef("customers:read", "View customers"),
    PermissionDef("customers:manage", "Create and update customers"),
    PermissionDef("shipments:read_all", "View all company shipments"),
    PermissionDef("shipments:read_own", "View own customer shipments"),
    PermissionDef("shipments:manage", "Create and update shipments"),
    PermissionDef("shipments:assign", "Assign shipments to trips"),
    PermissionDef("trips:read_all", "View all trips"),
    PermissionDef("trips:read_own", "View assigned driver trips"),
    PermissionDef("trips:manage", "Create and update trips"),
    PermissionDef("trips:dispatch", "Assign vehicles/drivers and dispatch trips"),
    PermissionDef("tracking:read", "View live tracking and history"),
    PermissionDef("tracking:manage", "Manage GPS devices and simulators"),
    PermissionDef("tracking:ingest", "Send GPS locations"),
    PermissionDef("geofences:manage", "Manage geofences"),
    PermissionDef("delivery_proofs:read", "View delivery proofs"),
    PermissionDef("delivery_proofs:create", "Capture delivery proofs"),
    PermissionDef("expenses:read", "View expenses"),
    PermissionDef("expenses:manage", "Record expenses"),
    PermissionDef("expenses:approve", "Approve or reject expenses"),
    PermissionDef("analytics:read", "View analytics dashboards"),
    PermissionDef("reports:export", "Export reports"),
    PermissionDef("notifications:read", "View notifications"),
]

ALL_PERMISSION_CODES = frozenset(p.code for p in PERMISSIONS)


ROLE_DEFINITIONS: dict[str, dict] = {
    "super_admin": {
        "name": "Super Admin",
        "description": "Platform-level administrator",
        "permissions": ALL_PERMISSION_CODES,
    },
    "company_admin": {
        "name": "Company Admin",
        "description": "Administrator of a logistics company",
        "permissions": ALL_PERMISSION_CODES - {"platform:manage"},
    },
    "fleet_manager": {
        "name": "Fleet Manager",
        "description": "Manages vehicles, drivers, maintenance and fleet health",
        "permissions": {
            "company:read", "users:read", "vehicles:read", "vehicles:manage",
            "documents:manage", "drivers:read", "drivers:manage", "maintenance:read",
            "maintenance:manage", "fuel:read", "fuel:manage", "tracking:read",
            "tracking:manage", "geofences:manage", "expenses:read", "analytics:read",
            "reports:export", "notifications:read", "trips:read_all",
        },
    },
    "dispatcher": {
        "name": "Dispatcher",
        "description": "Plans shipments, trips and dispatches drivers",
        "permissions": {
            "company:read", "vehicles:read", "drivers:read", "customers:read",
            "customers:manage", "shipments:read_all", "shipments:manage",
            "shipments:assign", "trips:read_all", "trips:manage", "trips:dispatch",
            "tracking:read", "delivery_proofs:read", "expenses:read", "analytics:read",
            "reports:export", "notifications:read", "maintenance:read",
        },
    },
    "driver": {
        "name": "Driver",
        "description": "Driver using the mobile portal",
        "permissions": {
            "trips:read_own", "tracking:ingest", "delivery_proofs:create",
            "notifications:read", "documents:manage",
        },
    },
    "customer": {
        "name": "Customer",
        "description": "Customer portal user tracking their shipments",
        "permissions": {
            "shipments:read_own", "delivery_proofs:read", "notifications:read",
        },
    },
}

SYSTEM_ROLE_CODES = tuple(ROLE_DEFINITIONS.keys())
