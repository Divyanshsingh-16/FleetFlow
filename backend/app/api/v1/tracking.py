from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.api.deps import get_context, require_company
from app.core.config import settings
from app.core.context import RequestContext
from app.core.database import SessionLocal, get_db
from app.core.exceptions import UnauthorizedError
from app.core.pagination import Page, PageParams
from app.core.realtime import tracking_hub
from app.core.security import TokenError, decode_access_token
from app.gps.registry import get_provider, list_providers
from app.models.tenancy import CompanyMembership, Permission, Role, User, membership_roles, role_permissions
from app.schemas.tracking import (
    DriverLocationIngest,
    GpsDeviceCreate,
    GpsDeviceCreated,
    GpsDeviceOut,
    GpsLocationOut,
    LiveVehicle,
    LocationIngest,
    SimulatorStart,
)
from app.services.tracking import DeviceService, TrackingService, authenticate_device, ingest_device_location

router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.get("/live", response_model=list[LiveVehicle])
def live_vehicles(ctx: RequestContext = Depends(require_company("tracking:read")), db: Session = Depends(get_db)):
    return TrackingService(db, ctx).live()


@router.get("/history/{vehicle_id}", response_model=list[GpsLocationOut])
def location_history(
    vehicle_id: uuid.UUID,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(500, ge=1, le=2000),
    ctx: RequestContext = Depends(require_company("tracking:read")),
    db: Session = Depends(get_db),
):
    return TrackingService(db, ctx).history(vehicle_id, date_from=date_from, date_to=date_to, limit=limit)


@router.get("/providers")
def providers(ctx: RequestContext = Depends(get_context)):
    return {"providers": list_providers(), "map_provider": settings.map_provider}


# ---------- device management ----------
@router.get("/devices", response_model=Page[GpsDeviceOut])
def list_devices(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), search: str | None = None,
    ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db),
):
    rows, total = DeviceService(db, ctx).list(PageParams(page, page_size), search=search)
    return Page.create([GpsDeviceOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("/devices", response_model=GpsDeviceCreated, status_code=201)
def create_device(payload: GpsDeviceCreate, ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db)):
    device, secret = DeviceService(db, ctx).create(
        vehicle_id=payload.vehicle_id, label=payload.label, provider=payload.provider, serial_number=payload.serial_number,
    )
    data = GpsDeviceOut.model_validate(device).model_dump()
    return GpsDeviceCreated(**data, device_secret=secret)


@router.post("/devices/{device_id}/rotate-secret")
def rotate_secret(device_id: uuid.UUID, ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db)):
    return {"device_secret": DeviceService(db, ctx).rotate_secret(device_id)}


@router.post("/devices/{device_id}/status", response_model=GpsDeviceOut)
def set_device_status(
    device_id: uuid.UUID, status: str = Query(..., pattern="^(active|inactive)$"),
    ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db),
):
    return DeviceService(db, ctx).set_status(device_id, status)


# ---------- ingestion ----------
@router.post("/ingest", response_model=GpsLocationOut, status_code=201)
async def device_ingest(
    payload: LocationIngest,
    x_device_serial: str = Header(...), x_device_secret: str = Header(...),
    db: Session = Depends(get_db),
):
    device = authenticate_device(db, x_device_serial, x_device_secret)
    provider = get_provider(device.provider) or get_provider("fleetflow_http")
    point = provider.parse(payload.model_dump(mode="json"))[0] if provider else None
    if point is None:
        from app.gps.base import NormalizedLocation

        point = NormalizedLocation(
            latitude=payload.latitude, longitude=payload.longitude, recorded_at=payload.recorded_at,
            speed_kmh=payload.speed_kmh, heading=payload.heading, accuracy_m=payload.accuracy_m,
            ignition=payload.ignition, raw=payload.model_dump(mode="json"),
        )
    location, created, company_id = ingest_device_location(db, device, point, payload.idempotency_key)
    if created:
        await tracking_hub.publish(
            str(company_id),
            {
                "event": "location",
                "location": {
                    "vehicle_id": str(location.vehicle_id), "latitude": location.latitude,
                    "longitude": location.longitude, "speed_kmh": location.speed_kmh,
                    "heading": location.heading, "source": location.source,
                    "recorded_at": location.recorded_at.isoformat(), "trip_id": str(location.trip_id) if location.trip_id else None,
                },
            },
        )
    return location


@router.post("/driver-location", response_model=GpsLocationOut, status_code=201)
async def driver_location(payload: DriverLocationIngest, ctx: RequestContext = Depends(require_company("tracking:ingest")), db: Session = Depends(get_db)):
    location, created = TrackingService(db, ctx).ingest_driver_location(
        latitude=payload.latitude, longitude=payload.longitude, recorded_at=payload.recorded_at,
        speed_kmh=payload.speed_kmh, heading=payload.heading, accuracy_m=payload.accuracy_m,
        trip_id=payload.trip_id, consent=payload.consent,
    )
    if created:
        await tracking_hub.publish(
            str(ctx.company_id),
            {
                "event": "location",
                "location": {
                    "vehicle_id": str(location.vehicle_id), "latitude": location.latitude,
                    "longitude": location.longitude, "speed_kmh": location.speed_kmh,
                    "source": location.source, "recorded_at": location.recorded_at.isoformat(),
                },
            },
        )
    return location


@router.post("/webhook/{provider_name}", status_code=201)
def provider_webhook(provider_name: str, payload: dict, x_device_serial: str | None = Header(None), x_device_secret: str | None = Header(None), db: Session = Depends(get_db)):
    provider = get_provider(provider_name)
    if provider is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError(f"Unknown GPS provider '{provider_name}'")
    if provider_name == "simulator":
        from app.core.exceptions import ValidationError

        raise ValidationError("The simulator cannot be driven through the webhook endpoint")
    if not x_device_serial or not x_device_secret:
        raise UnauthorizedError("Device credentials required")
    device = authenticate_device(db, x_device_serial, x_device_secret)
    points = provider.parse(payload)
    results = []
    for point in points:
        location, created, _ = ingest_device_location(db, device, point, None)
        results.append({"id": str(location.id), "created": created})
    return {"accepted": len(results), "points": results}


# ---------- simulator (development only) ----------
@router.post("/simulator/start")
def start_simulator(payload: SimulatorStart, ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db)):
    return TrackingService(db, ctx).simulator_start(payload)


@router.post("/simulator/stop")
def stop_simulator(session_id: str | None = None, ctx: RequestContext = Depends(require_company("tracking:manage")), db: Session = Depends(get_db)):
    return TrackingService(db, ctx).simulator_stop(session_id)


@router.get("/simulator/status")
def simulator_status(ctx: RequestContext = Depends(require_company("tracking:read")), db: Session = Depends(get_db)):
    return TrackingService(db, ctx).simulator_status()


# ---------- realtime ----------
@router.websocket("/ws")
async def tracking_ws(websocket: WebSocket, token: str = Query(...)):
    from sqlalchemy import select

    db = SessionLocal()
    try:
        try:
            payload = decode_access_token(token)
            user = db.get(User, uuid.UUID(payload["sub"]))
        except (TokenError, KeyError, ValueError):
            await websocket.close(code=4401)
            return
        if user is None or not user.is_active:
            await websocket.close(code=4401)
            return
        membership = db.execute(
            select(CompanyMembership)
            .where(CompanyMembership.user_id == user.id, CompanyMembership.status == "active")
            .order_by(CompanyMembership.created_at.asc())
        ).scalars().first()
        if membership is None:
            await websocket.close(code=4403)
            return
        permissions = set(
            db.execute(
                select(Permission.code)
                .join(role_permissions, role_permissions.c.permission_id == Permission.id)
                .join(Role, Role.id == role_permissions.c.role_id)
                .join(membership_roles, membership_roles.c.role_id == Role.id)
                .where(membership_roles.c.membership_id == membership.id)
            ).scalars().all()
        )
        if "tracking:read" not in permissions and not user.is_superadmin:
            await websocket.close(code=4403)
            return
        company_id = str(membership.company_id)
        await tracking_hub.connect(websocket, company_id)
        service = TrackingService(db, RequestContext(user=user, company=membership.company, membership=membership))
        await websocket.send_json({"event": "snapshot", "vehicles": [
            {**v, "vehicle_id": str(v["vehicle_id"]), "last_seen_at": v["last_seen_at"].isoformat() if v["last_seen_at"] else None, "trip_id": str(v["trip_id"]) if v["trip_id"] else None}
            for v in service.live()
        ]})
        while True:
            message = await websocket.receive_json()
            if message.get("action") == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        if "company_id" in locals():
            tracking_hub.disconnect(websocket, company_id)
        db.close()
