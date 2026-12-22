from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    audit_logs,
    auth,
    companies,
    customers,
    delivery_proofs,
    dispatch,
    drivers,
    expenses,
    fuel,
    geofences,
    maintenance,
    notifications,
    reports,
    roles,
    shipments,
    tracking,
    trips,
    users,
    vehicles,
)

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
def health() -> dict:
    return {"status": "ok", "service": "fleetflow-api", "version": "1.0.0"}


for module in (
    auth, companies, users, roles, vehicles, drivers, customers, shipments, trips,
    dispatch, tracking, geofences, maintenance, fuel, expenses, delivery_proofs,
    notifications, analytics, reports, audit_logs,
):
    api_router.include_router(module.router)
