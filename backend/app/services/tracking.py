from __future__ import annotations

import hashlib
import math
import threading
import time
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import DeviceStatus, LocationSource
from app.core.context import RequestContext
from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationError
from app.core.pagination import PageParams
from app.core.rate_limit import rate_limiter
from app.core.security import constant_time_compare, generate_opaque_token, hash_token, utcnow
from app.gps.base import NormalizedLocation
from app.models.fleet import Vehicle
from app.models.logistics import Trip, TripStop
from app.models.tracking import Geofence, GeofenceEvent, GpsDevice, GpsLocation
from app.repositories.fleet import DriverRepository, VehicleRepository
from app.repositories.logistics import TripRepository
from app.repositories.tracking import (
    GeofenceEventRepository,
    GeofenceRepository,
    GpsDeviceRepository,
    GpsLocationRepository,
)
from app.schemas.tracking import GeofenceCreate, GeofenceUpdate, SimulatorStart
from app.services.audit import record_audit
from app.services.geo import haversine_km
from app.services.notification import notify_permission

OVERSPEED_DEFAULT = 100.0
ROUTE_DEVIATION_KM = 10.0
MAX_CLOCK_SKEW = timedelta(minutes=5)
MAX_LOCATION_AGE = timedelta(days=30)


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------
class _Dedupe:
    """Process-local (optionally Redis-backed) alert throttling."""

    def __init__(self) -> None:
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()
        self._redis = None
        try:
            import redis

            client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=0.2)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    def first(self, key: str, window_seconds: int) -> bool:
        if self._redis is not None:
            try:
                return bool(self._redis.set(f"dedupe:{key}", "1", nx=True, ex=window_seconds))
            except Exception:
                pass
        now = time.time()
        with self._lock:
            last = self._last.get(key, 0)
            if now - last < window_seconds:
                return False
            self._last[key] = now
            return True


_dedupe = _Dedupe()


def point_in_polygon(lat: float, lng: float, polygon: list[list[float]]) -> bool:
    """Ray casting. polygon is [[lng, lat], ...] (GeoJSON order)."""
    inside = False
    if len(polygon) < 3:
        return False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, yi = polygon[i][0], polygon[i][1]
        xj, yj = polygon[j][0], polygon[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi)
        if intersects:
            inside = not inside
        j = i
    return inside


def _distance_to_segment_km(point: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    # Equirectangular approximation, adequate for a deviation alert.
    lat0 = math.radians(point[0])
    scale_x = 111.32 * math.cos(lat0)
    scale_y = 110.57
    px, py = point[1] * scale_x, point[0] * scale_y
    ax, ay = a[1] * scale_x, a[0] * scale_y
    bx, by = b[1] * scale_x, b[0] * scale_y
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


# ---------------------------------------------------------------------------
# core ingestion (shared by HTTP devices, driver mobile and the simulator)
# ---------------------------------------------------------------------------
def store_location(
    db: Session,
    *,
    company_id: uuid.UUID,
    vehicle: Vehicle,
    point: NormalizedLocation,
    source: str,
    device: GpsDevice | None = None,
    driver_id: uuid.UUID | None = None,
    trip_id: uuid.UUID | None = None,
    idempotency_key: str | None = None,
    overspeed_threshold: float = OVERSPEED_DEFAULT,
) -> tuple[GpsLocation, bool]:
    """Persist a location point, evaluate alerts and return (location, created)."""
    locations = GpsLocationRepository(db, company_id)
    key = idempotency_key or hashlib.sha256(
        f"{device.serial_number if device else source}:{point.recorded_at.isoformat()}:{point.latitude:.6f}:{point.longitude:.6f}".encode()
    ).hexdigest()
    existing = locations.by_idempotency_key(key)
    if existing is not None:
        return existing, False

    now = utcnow()
    location = GpsLocation(
        company_id=company_id,
        device_id=device.id if device else None,
        vehicle_id=vehicle.id,
        driver_id=driver_id,
        trip_id=trip_id,
        latitude=point.latitude,
        longitude=point.longitude,
        location=f"SRID=4326;POINT({point.longitude} {point.latitude})",
        speed_kmh=point.speed_kmh,
        heading=point.heading,
        accuracy_m=point.accuracy_m,
        ignition=point.ignition,
        source=source,
        recorded_at=point.recorded_at,
        received_at=now,
        idempotency_key=key,
        raw_payload=point.raw or None,
    )
    db.add(location)
    if device is not None:
        device.last_seen_at = now
        device.status = DeviceStatus.ACTIVE.value
    db.flush()

    _evaluate_geofences(db, company_id=company_id, vehicle=vehicle, location=location)
    if point.speed_kmh is not None and point.speed_kmh > overspeed_threshold:
        if _dedupe.first(f"overspeed:{vehicle.id}", 600):
            notify_permission(
                db,
                company_id=company_id,
                permission="tracking:read",
                type="overspeed",
                title=f"Overspeed detected: {vehicle.registration_number}",
                body=f"{point.speed_kmh:.0f} km/h (limit {overspeed_threshold:.0f})",
                data={"vehicle_id": str(vehicle.id), "speed_kmh": point.speed_kmh, "latitude": point.latitude, "longitude": point.longitude},
            )
    if trip_id is not None:
        _evaluate_route_deviation(db, company_id=company_id, vehicle=vehicle, trip_id=trip_id, location=location)
    return location, True


def _evaluate_geofences(db: Session, *, company_id: uuid.UUID, vehicle: Vehicle, location: GpsLocation) -> None:
    fences = GeofenceRepository(db, company_id).active()
    if not fences:
        return
    events = GeofenceEventRepository(db, company_id)
    for fence in fences:
        if fence.shape == "circle":
            inside = haversine_km(location.latitude, location.longitude, fence.center_latitude, fence.center_longitude) * 1000 <= (fence.radius_m or 0)
        else:
            coords = (fence.polygon or {}).get("coordinates", [[]])[0] if fence.polygon else []
            inside = point_in_polygon(location.latitude, location.longitude, coords)
        last = events.last_event(fence.id, vehicle.id)
        last_type = last.event_type if last else None
        if inside and last_type != "enter" and fence.alert_on_enter:
            db.add(GeofenceEvent(company_id=company_id, geofence_id=fence.id, vehicle_id=vehicle.id, location_id=location.id, event_type="enter", occurred_at=location.recorded_at))
            notify_permission(
                db, company_id=company_id, permission="tracking:read", type="geofence_enter",
                title=f"{vehicle.registration_number} entered {fence.name}",
                body="Geofence entry alert", data={"geofence_id": str(fence.id), "vehicle_id": str(vehicle.id)},
            )
        elif not inside and last_type == "enter" and fence.alert_on_exit:
            db.add(GeofenceEvent(company_id=company_id, geofence_id=fence.id, vehicle_id=vehicle.id, location_id=location.id, event_type="exit", occurred_at=location.recorded_at))
            notify_permission(
                db, company_id=company_id, permission="tracking:read", type="geofence_exit",
                title=f"{vehicle.registration_number} exited {fence.name}",
                body="Geofence exit alert", data={"geofence_id": str(fence.id), "vehicle_id": str(vehicle.id)},
            )


def _evaluate_route_deviation(db: Session, *, company_id: uuid.UUID, vehicle: Vehicle, trip_id: uuid.UUID, location: GpsLocation) -> None:
    trip = TripRepository(db, company_id).get(trip_id)
    if trip is None or trip.status != "in_progress":
        return
    stops = db.execute(select(TripStop).where(TripStop.trip_id == trip_id).order_by(TripStop.sequence)).scalars().all()
    coords = [(s.latitude, s.longitude) for s in stops if s.latitude is not None and s.longitude is not None]
    if len(coords) < 2:
        return
    point = (location.latitude, location.longitude)
    distance = min(_distance_to_segment_km(point, coords[i], coords[i + 1]) for i in range(len(coords) - 1))
    if distance > ROUTE_DEVIATION_KM and _dedupe.first(f"deviation:{trip_id}", 1800):
        notify_permission(
            db, company_id=company_id, permission="tracking:read", type="route_deviation",
            title=f"{vehicle.registration_number} deviated from the planned route",
            body=f"Approximately {distance:.1f} km from the planned route",
            data={"trip_id": str(trip_id), "vehicle_id": str(vehicle.id), "distance_km": round(distance, 2)},
        )


# ---------------------------------------------------------------------------
# device management + authenticated ingestion
# ---------------------------------------------------------------------------
class DeviceService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = GpsDeviceRepository(db, self.company.id)
        self.vehicles = VehicleRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None):
        return self.repo.paginate(params, search=search)

    def create(self, *, vehicle_id: uuid.UUID, label: str | None, provider: str, serial_number: str | None) -> tuple[GpsDevice, str]:
        self.vehicles.require(vehicle_id)
        serial = (serial_number or f"FF-{uuid.uuid4().hex[:10].upper()}").strip()
        if self.repo.by_serial(serial):
            raise ConflictError("A device with this serial number already exists")
        secret = generate_opaque_token()
        device = GpsDevice(
            company_id=self.company.id,
            vehicle_id=vehicle_id,
            serial_number=serial,
            provider=provider,
            label=label,
            secret_hash=hash_token(secret),
            status=DeviceStatus.ACTIVE.value,
            installed_at=utcnow(),
        )
        self.db.add(device)
        record_audit(self.db, self.ctx, action="gps_device.create", entity_type="gps_device", entity_id=device.id, after={"serial": serial, "vehicle_id": str(vehicle_id)})
        self.db.commit()
        self.db.refresh(device)
        return device, secret

    def rotate_secret(self, device_id: uuid.UUID) -> str:
        device = self.repo.require(device_id)
        secret = generate_opaque_token()
        device.secret_hash = hash_token(secret)
        record_audit(self.db, self.ctx, action="gps_device.rotate_secret", entity_type="gps_device", entity_id=device.id)
        self.db.commit()
        return secret

    def set_status(self, device_id: uuid.UUID, status: str) -> GpsDevice:
        device = self.repo.require(device_id)
        device.status = status
        self.db.commit()
        self.db.refresh(device)
        return device


def authenticate_device(db: Session, serial: str, secret: str) -> GpsDevice:
    device = GpsDeviceRepository(db).by_serial(serial)
    if device is None or not constant_time_compare(device.secret_hash, hash_token(secret)):
        raise UnauthorizedError("Invalid device credentials")
    if device.status == DeviceStatus.INACTIVE.value:
        raise UnauthorizedError("Device is inactive")
    return device


def ingest_device_location(
    db: Session, device: GpsDevice, point: NormalizedLocation, idempotency_key: str | None
) -> tuple[GpsLocation, bool, uuid.UUID]:
    """Authenticated device ingestion. Company context comes from the device, never the payload."""
    from app.models.tenancy import Company

    company = db.get(Company, device.company_id)
    if company is None or company.status in {"suspended", "archived"}:
        raise UnauthorizedError("Company account is not active")
    rate_limiter.check(f"gps:{device.serial_number}", settings.gps_ingest_rate_limit_per_minute)
    if point.recorded_at.tzinfo is None:
        raise ValidationError("recorded_at must include a timezone")
    now = utcnow()
    if point.recorded_at > now + MAX_CLOCK_SKEW:
        raise ValidationError("recorded_at is in the future")
    if point.recorded_at < now - MAX_LOCATION_AGE:
        raise ValidationError("recorded_at is too old")
    vehicle = db.get(Vehicle, device.vehicle_id)
    if vehicle is None:
        raise NotFoundError("Device is not linked to a vehicle")
    trip = db.execute(
        select(Trip).where(Trip.company_id == company.id, Trip.vehicle_id == vehicle.id, Trip.status == "in_progress")
    ).scalars().first()
    location, created = store_location(
        db,
        company_id=company.id,
        vehicle=vehicle,
        point=point,
        source=LocationSource.DEVICE.value,
        device=device,
        driver_id=trip.driver_id if trip else None,
        trip_id=trip.id if trip else None,
        idempotency_key=idempotency_key,
        overspeed_threshold=float((company.settings or {}).get("overspeed_kmh", OVERSPEED_DEFAULT)),
    )
    db.commit()
    db.refresh(location)
    return location, created, company.id


class TrackingService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.locations = GpsLocationRepository(db, self.company.id)
        self.devices = GpsDeviceRepository(db, self.company.id)
        self.vehicles = VehicleRepository(db, self.company.id)
        self.drivers = DriverRepository(db, self.company.id)
        self.trips = TripRepository(db, self.company.id)

    # ---------- reads ----------
    def live(self) -> list[dict]:
        threshold = timedelta(seconds=settings.gps_offline_threshold_seconds)
        latest = self.locations.latest_per_vehicle()
        vehicles = {v.id: v for v in self.db.execute(self.vehicles.scoped()).scalars().all()}
        active_trips = {
            trip.vehicle_id: trip
            for trip in self.db.execute(self.trips.scoped().where(Trip.status == "in_progress")).scalars().all()
        }
        driver_names = {
            d.id: d.full_name for d in self.db.execute(self.drivers.scoped()).scalars().all()
        }
        latest_by_vehicle = {loc.vehicle_id: loc for loc in latest}
        rows: list[dict] = []
        for vehicle in vehicles.values():
            loc = latest_by_vehicle.get(vehicle.id)
            trip = active_trips.get(vehicle.id)
            online = bool(loc and utcnow() - loc.received_at <= threshold)
            rows.append(
                {
                    "vehicle_id": vehicle.id,
                    "registration_number": vehicle.registration_number,
                    "name": vehicle.name,
                    "status": vehicle.status,
                    "latitude": loc.latitude if loc else None,
                    "longitude": loc.longitude if loc else None,
                    "speed_kmh": loc.speed_kmh if loc else None,
                    "heading": loc.heading if loc else None,
                    "last_seen_at": loc.recorded_at if loc else None,
                    "online": online,
                    "source": loc.source if loc else None,
                    "driver_name": driver_names.get(trip.driver_id) if trip and trip.driver_id else None,
                    "trip_id": trip.id if trip else None,
                }
            )
        return rows

    def history(self, vehicle_id: uuid.UUID, *, date_from: datetime | None, date_to: datetime | None, limit: int = 500) -> list[GpsLocation]:
        self.vehicles.require(vehicle_id)
        return self.locations.history(vehicle_id, date_from=date_from, date_to=date_to, limit=min(limit, 2000))

    # ---------- ingestion ----------
    def ingest_driver_location(self, *, latitude: float, longitude: float, recorded_at: datetime, speed_kmh: float | None, heading: float | None, accuracy_m: float | None, trip_id: uuid.UUID | None, consent: bool) -> tuple[GpsLocation, bool]:
        if not consent:
            raise ValidationError("Explicit consent is required to share driver location")
        self.ctx.require("tracking:ingest")
        driver = self.drivers.by_user(self.ctx.user.id)
        if driver is None:
            raise ForbiddenError("Your user account is not linked to a driver profile")
        trip = self.trips.get(trip_id) if trip_id else self.db.execute(
            self.trips.scoped().where(Trip.driver_id == driver.id, Trip.status == "in_progress")
        ).scalars().first()
        if trip is None or trip.driver_id != driver.id:
            raise ForbiddenError("You can only share location for your own active trip")
        if trip.vehicle_id is None:
            raise ConflictError("Trip has no vehicle")
        if recorded_at.tzinfo is None:
            raise ValidationError("recorded_at must include a timezone")
        vehicle = self.vehicles.require(trip.vehicle_id)
        point = NormalizedLocation(
            latitude=latitude, longitude=longitude, recorded_at=recorded_at,
            speed_kmh=speed_kmh, heading=heading, accuracy_m=accuracy_m, ignition=True,
            raw={"consent": True, "source": "driver_mobile"},
        )
        location, created = store_location(
            self.db, company_id=self.company.id, vehicle=vehicle, point=point,
            source=LocationSource.MOBILE.value, driver_id=driver.id, trip_id=trip.id,
        )
        self.db.commit()
        self.db.refresh(location)
        return location, created

    # ---------- simulator ----------
    def simulator_start(self, data: SimulatorStart) -> dict:
        self.ctx.require("tracking:manage")
        vehicle = self.vehicles.require(data.vehicle_id)
        active_trip = self.db.execute(
            self.trips.scoped().where(Trip.vehicle_id == vehicle.id, Trip.status.in_(("scheduled", "in_progress")))
        ).scalars().first()
        route = data.route or _route_from_trip(self.db, active_trip) or _default_route()
        session_id = simulator.start(
            company_id=self.company.id, vehicle_id=vehicle.id, route=route,
            speed_kmh=data.speed_kmh, duration_seconds=data.duration_seconds,
        )
        record_audit(self.db, self.ctx, action="gps_simulator.start", entity_type="vehicle", entity_id=vehicle.id, after={"session": session_id, "points": len(route)})
        self.db.commit()
        return {"running": True, "simulator_id": session_id, "vehicle_id": vehicle.id, "points_sent": 0, "message": "Development simulator started. Data is labeled as simulated."}

    def simulator_stop(self, session_id: str | None = None) -> dict:
        self.ctx.require("tracking:manage")
        stopped = simulator.stop(session_id)
        return {"running": simulator.running, "message": f"Stopped {stopped} simulator session(s)"}

    def simulator_status(self) -> dict:
        return simulator.status()


def _default_route() -> list[tuple[float, float]]:
    # Bengaluru -> Mysuru style corridor (development data only).
    return [
        (12.9716, 77.5946),
        (12.9250, 77.5010),
        (12.8500, 77.4000),
        (12.7800, 77.2800),
        (12.7200, 77.1500),
        (12.6800, 77.0500),
        (12.6500, 76.9500),
    ]


def _route_from_trip(db: Session, trip: Trip | None) -> list[tuple[float, float]] | None:
    if trip is None:
        return None
    stops = db.execute(select(TripStop).where(TripStop.trip_id == trip.id).order_by(TripStop.sequence)).scalars().all()
    coords = [(s.latitude, s.longitude) for s in stops if s.latitude is not None and s.longitude is not None]
    return coords if len(coords) >= 2 else None


def interpolate_route(route: list[tuple[float, float]], steps_per_leg: int = 20) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for i in range(len(route) - 1):
        (lat1, lng1), (lat2, lng2) = route[i], route[i + 1]
        for step in range(steps_per_leg):
            t = step / steps_per_leg
            points.append((lat1 + (lat2 - lat1) * t, lng1 + (lng2 - lng1) * t))
    points.append(route[-1])
    return points


class _Simulator:
    """In-process development GPS simulator.

    It writes points through the same ingestion path as real devices, with
    source='simulator'. It is intentionally not a Celery job: this keeps the
    development experience working without a worker while still exercising the
    real storage + alerting pipeline.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, dict] = {}
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return bool(self._sessions)

    def start(self, *, company_id, vehicle_id, route, speed_kmh: float, duration_seconds: int) -> str:
        session_id = uuid.uuid4().hex[:12]
        points = interpolate_route(route)
        interval = max(duration_seconds / max(len(points), 1), 0.25)
        stop_event = threading.Event()
        thread = threading.Thread(
            target=self._run,
            args=(session_id, str(company_id), str(vehicle_id), points, speed_kmh, interval, stop_event),
            daemon=True,
            name=f"gps-sim-{session_id}",
        )
        with self._lock:
            self._sessions[session_id] = {"company_id": company_id, "vehicle_id": vehicle_id, "stop": stop_event, "thread": thread, "points_sent": 0}
        thread.start()
        return session_id

    def _run(self, session_id, company_id, vehicle_id, points, speed_kmh, interval, stop_event) -> None:
        from app.gps.providers import SimulatorProvider

        provider = SimulatorProvider()
        vehicle_uuid = uuid.UUID(vehicle_id)
        company_uuid = uuid.UUID(company_id)
        for lat, lng in points:
            if stop_event.is_set():
                break
            db = SessionLocal()
            try:
                vehicle = db.get(Vehicle, vehicle_uuid)
                if vehicle is None:
                    break
                point = provider.parse({"latitude": lat, "longitude": lng, "speed_kmh": speed_kmh})[0]
                store_location(
                    db, company_id=company_uuid, vehicle=vehicle, point=point,
                    source=LocationSource.SIMULATOR.value,
                )
                db.commit()
                with self._lock:
                    if session_id in self._sessions:
                        self._sessions[session_id]["points_sent"] += 1
            except Exception:
                db.rollback()
                import logging

                logging.getLogger("fleetflow.gps_simulator").exception("Simulator point failed")
            finally:
                db.close()
            if stop_event.wait(interval):
                break
        with self._lock:
            self._sessions.pop(session_id, None)

    def stop(self, session_id: str | None = None) -> int:
        with self._lock:
            keys = [session_id] if session_id in self._sessions else list(self._sessions)
            for key in keys:
                self._sessions[key]["stop"].set()
                self._sessions.pop(key, None)
            return len(keys)

    def status(self) -> dict:
        with self._lock:
            sessions = [
                {"simulator_id": sid, "vehicle_id": str(s["vehicle_id"]), "points_sent": s["points_sent"]}
                for sid, s in self._sessions.items()
            ]
        return {"running": bool(sessions), "sessions": sessions}


simulator = _Simulator()


class GeofenceService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = GeofenceRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None):
        return self.repo.paginate(params, search=search)

    def create(self, data: GeofenceCreate) -> Geofence:
        fence = Geofence(company_id=self.company.id, **data.model_dump())
        self.db.add(fence)
        self.db.flush()
        record_audit(self.db, self.ctx, action="geofence.create", entity_type="geofence", entity_id=fence.id, after={"name": fence.name})
        self.db.commit()
        self.db.refresh(fence)
        return fence

    def update(self, fence_id: uuid.UUID, data: GeofenceUpdate) -> Geofence:
        fence = self.repo.require(fence_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(fence, field, value)
        self.db.commit()
        self.db.refresh(fence)
        return fence

    def delete(self, fence_id: uuid.UUID) -> None:
        fence = self.repo.require(fence_id)
        self.db.delete(fence)
        self.db.commit()

    def events(self, params: PageParams):
        repo = GeofenceEventRepository(self.db, self.company.id)
        return repo.paginate(params, sort="occurred_at", order="desc")
