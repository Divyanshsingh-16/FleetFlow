import base64
import binascii
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import ShipmentStatus, TripStatus
from app.core.context import RequestContext
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.files import save_bytes, save_upload
from app.core.pagination import PageParams
from app.models.fleet import Driver, Vehicle
from app.models.logistics import DeliveryProof, Shipment, Trip, TripShipment, TripStop
from app.models.tracking import GpsLocation
from app.repositories.fleet import DriverRepository, VehicleRepository
from app.repositories.logistics import (
    DeliveryProofRepository,
    ShipmentRepository,
    TripRepository,
    TripStopRepository,
)
from app.schemas.logistics import DeliveryProofCreate, TripCreate, TripStopInput, TripUpdate
from app.services.audit import record_audit
from app.services.common import next_number, utcnow
from app.services.geo import path_distance_km
from app.services.logistics import ShipmentService
from app.services.notification import create_notifications, notify_permission

MAX_SIGNATURE_BYTES = 2 * 1024 * 1024


class TripService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = TripRepository(db, self.company.id)
        self.stops = TripStopRepository(db, self.company.id)
        self.vehicles = VehicleRepository(db, self.company.id)
        self.drivers = DriverRepository(db, self.company.id)
        self.shipments = ShipmentRepository(db, self.company.id)
        self.shipment_service = ShipmentService(db, ctx)

    # ---------- access ----------
    def _read_stmt(self):
        if self.ctx.can("trips:read_all"):
            return self.repo.scoped()
        if self.ctx.can("trips:read_own"):
            return self.repo.for_driver_user(self.ctx.user.id)
        raise ForbiddenError("You do not have permission to view trips")

    def _ensure_can_read(self, trip: Trip) -> None:
        if self.ctx.can("trips:read_all"):
            return
        driver = self.drivers.by_user(self.ctx.user.id)
        if self.ctx.can("trips:read_own") and driver and trip.driver_id == driver.id:
            return
        raise ForbiddenError("You cannot access this trip")

    def _driver_for_user(self) -> Driver | None:
        return self.drivers.by_user(self.ctx.user.id)

    # ---------- queries ----------
    def list(self, params: PageParams, *, search=None, status=None, vehicle_id=None, driver_id=None, sort=None, order="desc"):
        return self.repo.paginate(
            params, search=search, sort=sort, order=order,
            filters={"status": status, "vehicle_id": vehicle_id, "driver_id": driver_id},
            stmt=self._read_stmt(),
        )

    def get(self, trip_id: uuid.UUID) -> Trip:
        trip = self.repo.require(trip_id, include_archived=True)
        self._ensure_can_read(trip)
        return trip

    def detail(self, trip_id: uuid.UUID) -> dict:
        trip = self.get(trip_id)
        shipments = self.repo.shipments(trip.id)
        stops = self.stops.for_trip(trip.id)
        from app.models.fleet import Expense

        expenses_total = self.db.execute(
            select(Expense.amount).where(Expense.company_id == self.company.id, Expense.trip_id == trip.id)
        ).scalars().all()
        return {
            "trip": trip,
            "stops": stops,
            "shipments": shipments,
            "expenses_total": float(sum(expenses_total or [])),
        }

    # ---------- creation ----------
    def create(self, data: TripCreate) -> Trip:
        self.ctx.require("trips:manage")
        shipments = self._validated_shipments(data.shipment_ids)
        vehicle = self.vehicles.require(data.vehicle_id) if data.vehicle_id else None
        driver = self.drivers.require(data.driver_id) if data.driver_id else None
        if vehicle and driver:
            self._assert_no_conflict(vehicle.id, driver.id)
            self._assert_capacity(vehicle, shipments)
            self._assert_vehicle_assignable(vehicle)
            self._assert_driver_assignable(driver)

        trip = Trip(
            company_id=self.company.id,
            trip_number=next_number(self.db, Trip, self.company.id, "TRP"),
            vehicle_id=vehicle.id if vehicle else None,
            driver_id=driver.id if driver else None,
            status=TripStatus.SCHEDULED.value if (vehicle and driver) else TripStatus.DRAFT.value,
            # explicit fields (shipment_ids/stops are not Trip columns)
            **data.model_dump(exclude={"shipment_ids", "stops", "vehicle_id", "driver_id"}),
            created_by=self.ctx.user.id,
        )
        self.db.add(trip)
        self.db.flush()

        for index, shipment in enumerate(shipments):
            self.db.add(TripShipment(trip_id=trip.id, shipment_id=shipment.id, stop_order=index))

        stops = data.stops or self._default_stops(shipments)
        if not stops and shipments:
            stops = self._default_stops(shipments)
        for sequence, stop in enumerate(stops, start=1):
            self.db.add(
                TripStop(
                    trip_id=trip.id,
                    shipment_id=stop.shipment_id,
                    sequence=sequence,
                    kind=stop.kind,
                    address=stop.address,
                    latitude=stop.latitude,
                    longitude=stop.longitude,
                    notes=stop.notes,
                )
            )

        if vehicle and driver:
            vehicle.status = "assigned"
            self._transition_assigned_shipments(shipments, trip)
            create_notifications(
                self.db, company_id=self.company.id,
                user_ids=[driver.user_id] if driver.user_id else [],
                type="trip_assigned", title=f"Trip {trip.trip_number} assigned to you",
                body=f"{trip.start_location} → {trip.destination}",
                data={"trip_id": str(trip.id)},
            )
        record_audit(self.db, self.ctx, action="trip.create", entity_type="trip", entity_id=trip.id, after={"trip_number": trip.trip_number, "shipment_ids": [str(s.id) for s in shipments]})
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def _validated_shipments(self, shipment_ids: list[uuid.UUID]) -> list[Shipment]:
        shipments: list[Shipment] = []
        for shipment_id in dict.fromkeys(shipment_ids):
            shipment = self.shipments.require(shipment_id, include_archived=True)
            if shipment.status in {ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED}:
                raise ConflictError(f"Shipment {shipment.shipment_number} is already final")
            existing = self.db.query(TripShipment).join(Trip, Trip.id == TripShipment.trip_id).filter(
                TripShipment.shipment_id == shipment_id,
                Trip.status.in_((TripStatus.SCHEDULED.value, TripStatus.IN_PROGRESS.value)),
            ).first()
            if existing:
                raise ConflictError(f"Shipment {shipment.shipment_number} is already assigned to an active trip")
            shipments.append(shipment)
        return shipments

    def _default_stops(self, shipments: list[Shipment]) -> list[TripStopInput]:
        stops: list[TripStopInput] = []
        for shipment in shipments:
            stops.append(TripStopInput(kind="pickup", address=shipment.pickup_address, latitude=shipment.pickup_latitude, longitude=shipment.pickup_longitude, shipment_id=shipment.id))
        for shipment in shipments:
            stops.append(TripStopInput(kind="delivery", address=shipment.delivery_address, latitude=shipment.delivery_latitude, longitude=shipment.delivery_longitude, shipment_id=shipment.id))
        return stops

    def update(self, trip_id: uuid.UUID, data: TripUpdate) -> Trip:
        self.ctx.require("trips:manage")
        trip = self.repo.require(trip_id)
        if trip.status != TripStatus.DRAFT:
            raise ConflictError("Only draft trips can be edited")
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(trip, field, value)
        self.db.commit()
        self.db.refresh(trip)
        return trip

    # ---------- assignment ----------
    def _assert_no_conflict(self, vehicle_id: uuid.UUID | None, driver_id: uuid.UUID | None, exclude_trip_id: uuid.UUID | None = None) -> None:
        conflict = self.repo.active_conflict(vehicle_id=vehicle_id, driver_id=driver_id, exclude_trip_id=exclude_trip_id)
        if conflict:
            raise ConflictError(f"{'Vehicle' if conflict.vehicle_id == vehicle_id else 'Driver'} is already assigned to active trip {conflict.trip_number}")

    def _assert_capacity(self, vehicle: Vehicle, shipments: list[Shipment]) -> None:
        if vehicle.capacity and vehicle.capacity_unit == "kg" and shipments:
            total = sum((s.cargo_weight or Decimal(0)) for s in shipments)
            if total > vehicle.capacity:
                raise ConflictError(f"Shipments weigh {total}kg which exceeds vehicle capacity {vehicle.capacity}kg")

    def _assert_vehicle_assignable(self, vehicle: Vehicle) -> None:
        if vehicle.archived_at is not None:
            raise ConflictError("Vehicle is archived")
        if vehicle.status in {"under_maintenance", "inactive"}:
            raise ConflictError(f"Vehicle is {vehicle.status.replace('_', ' ')} and cannot be assigned")

    def _assert_driver_assignable(self, driver: Driver) -> None:
        if driver.archived_at is not None:
            raise ConflictError("Driver is archived")
        if driver.status in {"suspended", "inactive", "off_duty"}:
            raise ConflictError(f"Driver is {driver.status.replace('_', ' ')} and cannot be assigned")

    def assign(self, trip_id: uuid.UUID, *, vehicle_id: uuid.UUID | None, driver_id: uuid.UUID | None) -> Trip:
        self.ctx.require("trips:dispatch")
        trip = self.repo.require(trip_id)
        if trip.status not in {TripStatus.DRAFT, TripStatus.SCHEDULED}:
            raise ConflictError("Only draft or scheduled trips can be (re)assigned")
        vehicle = self.vehicles.require(vehicle_id or trip.vehicle_id) if (vehicle_id or trip.vehicle_id) else None
        driver = self.drivers.require(driver_id or trip.driver_id) if (driver_id or trip.driver_id) else None
        if vehicle is None or driver is None:
            raise ValidationError("Both a vehicle and a driver are required to dispatch a trip")
        self._assert_no_conflict(vehicle.id, driver.id, exclude_trip_id=trip.id)
        self._assert_vehicle_assignable(vehicle)
        self._assert_driver_assignable(driver)
        shipment_list = self.repo.shipments(trip.id)
        self._assert_capacity(vehicle, shipment_list)
        trip.vehicle_id = vehicle.id
        trip.driver_id = driver.id
        trip.status = TripStatus.SCHEDULED
        vehicle.status = "assigned"
        self._transition_assigned_shipments(shipment_list, trip)
        create_notifications(
            self.db, company_id=self.company.id,
            user_ids=[driver.user_id] if driver.user_id else [],
            type="trip_assigned", title=f"Trip {trip.trip_number} assigned to you",
            body=f"{trip.start_location} → {trip.destination}",
            data={"trip_id": str(trip.id)},
        )
        record_audit(self.db, self.ctx, action="trip.assign", entity_type="trip", entity_id=trip.id, after={"vehicle_id": str(vehicle.id), "driver_id": str(driver.id)})
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def _transition_assigned_shipments(self, shipments: list[Shipment], trip: Trip) -> None:
        for shipment in shipments:
            if shipment.status in {ShipmentStatus.CONFIRMED, ShipmentStatus.DRAFT}:
                self.shipment_service._transition(
                    shipment, ShipmentStatus.ASSIGNED, note=f"Assigned to trip {trip.trip_number}",
                    actor_id=self.ctx.user.id, enforce_assignment=False,
                )

    # ---------- lifecycle ----------
    def start(self, trip_id: uuid.UUID) -> Trip:
        trip = self.repo.require(trip_id)
        driver = self._driver_for_user()
        is_driver = driver is not None and trip.driver_id == driver.id
        if not (self.ctx.can("trips:dispatch") or is_driver):
            raise ForbiddenError("You cannot start this trip")
        if trip.status != TripStatus.SCHEDULED:
            raise ConflictError("Only scheduled trips can be started")
        if not trip.vehicle_id or not trip.driver_id:
            raise ConflictError("Trip must have a vehicle and driver before starting")
        vehicle = self.vehicles.require(trip.vehicle_id)
        trip_driver = self.drivers.require(trip.driver_id)
        self._assert_no_conflict(vehicle.id, trip_driver.id, exclude_trip_id=trip.id)
        now = utcnow()
        trip.status = TripStatus.IN_PROGRESS
        trip.actual_start = now
        vehicle.status = "on_trip"
        trip_driver.status = "on_trip"
        for shipment in self.repo.shipments(trip.id):
            if shipment.status == ShipmentStatus.ASSIGNED:
                self.shipment_service._transition(shipment, ShipmentStatus.PICKED_UP, note=f"Trip {trip.trip_number} started", actor_id=self.ctx.user.id)
        record_audit(self.db, self.ctx, action="trip.start", entity_type="trip", entity_id=trip.id)
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def complete(self, trip_id: uuid.UUID, *, actual_distance_km: Decimal | None = None, notes: str | None = None) -> Trip:
        trip = self.repo.require(trip_id)
        driver = self._driver_for_user()
        is_driver = driver is not None and trip.driver_id == driver.id
        if not (self.ctx.can("trips:dispatch") or is_driver):
            raise ForbiddenError("You cannot complete this trip")
        if trip.status != TripStatus.IN_PROGRESS:
            raise ConflictError("Only in-progress trips can be completed")
        shipments = self.repo.shipments(trip.id)
        open_shipments = [s for s in shipments if s.status not in {ShipmentStatus.DELIVERED, ShipmentStatus.FAILED_DELIVERY, ShipmentStatus.CANCELLED}]
        if open_shipments:
            raise ConflictError(
                "All shipments must be delivered, failed or cancelled before completing the trip",
                details=[{"id": str(s.id), "number": s.shipment_number, "status": s.status} for s in open_shipments],
            )
        if actual_distance_km is None:
            actual_distance_km = self._gps_distance(trip)
        trip.actual_distance_km = actual_distance_km
        trip.actual_completion = utcnow()
        trip.status = TripStatus.COMPLETED
        if notes:
            trip.notes = notes
        vehicle = self.vehicles.get(trip.vehicle_id) if trip.vehicle_id else None
        trip_driver = self.drivers.get(trip.driver_id) if trip.driver_id else None
        if vehicle:
            vehicle.status = "available"
        if trip_driver:
            trip_driver.status = "available"
        record_audit(self.db, self.ctx, action="trip.complete", entity_type="trip", entity_id=trip.id, after={"actual_distance_km": str(actual_distance_km) if actual_distance_km else None})
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def _gps_distance(self, trip: Trip) -> Decimal:
        if not trip.vehicle_id or not trip.actual_start:
            return Decimal("0")
        stmt = (
            select(GpsLocation.latitude, GpsLocation.longitude)
            .where(
                GpsLocation.company_id == self.company.id,
                GpsLocation.vehicle_id == trip.vehicle_id,
                GpsLocation.recorded_at >= trip.actual_start,
            )
            .order_by(GpsLocation.recorded_at.asc())
        )
        points = [(row[0], row[1]) for row in self.db.execute(stmt).all()]
        return Decimal(str(round(path_distance_km(points), 2))) if len(points) > 1 else Decimal("0")

    def cancel(self, trip_id: uuid.UUID, note: str | None = None) -> Trip:
        self.ctx.require("trips:dispatch")
        trip = self.repo.require(trip_id)
        if trip.status in {TripStatus.COMPLETED, TripStatus.CANCELLED}:
            raise ConflictError("Trip is already final")
        trip.status = TripStatus.CANCELLED
        if trip.vehicle_id:
            vehicle = self.vehicles.get(trip.vehicle_id)
            if vehicle and vehicle.status in {"assigned", "on_trip"}:
                vehicle.status = "available"
        if trip.driver_id:
            driver = self.drivers.get(trip.driver_id)
            if driver and driver.status == "on_trip":
                driver.status = "available"
        for shipment in self.repo.shipments(trip.id):
            if shipment.status == ShipmentStatus.ASSIGNED:
                self.shipment_service._transition(shipment, ShipmentStatus.CONFIRMED, note="Trip cancelled", actor_id=self.ctx.user.id, enforce_assignment=False)
        record_audit(self.db, self.ctx, action="trip.cancel", entity_type="trip", entity_id=trip.id, description=note)
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def update_stop(self, trip_id: uuid.UUID, stop_id: uuid.UUID, *, status: str, notes: str | None = None) -> TripStop:
        trip = self.repo.require(trip_id)
        driver = self._driver_for_user()
        is_driver = driver is not None and trip.driver_id == driver.id
        if not (self.ctx.can("trips:dispatch") or is_driver):
            raise ForbiddenError("You cannot update stops for this trip")
        stop = self.stops.get(stop_id)
        if stop is None or stop.trip_id != trip.id:
            raise NotFoundError("Trip stop not found")
        stop.status = status
        if notes:
            stop.notes = notes
        if status == "arrived" and stop.arrived_at is None:
            stop.arrived_at = utcnow()
        if status == "completed":
            stop.completed_at = utcnow()
        self.db.commit()
        self.db.refresh(stop)
        return stop

    def update_shipment_status(self, trip_id: uuid.UUID, shipment_id: uuid.UUID, new_status: str, note: str | None = None) -> Shipment:
        trip = self.repo.require(trip_id)
        if not self._actor_can_operate(trip):
            raise ForbiddenError("You cannot update shipments for this trip")
        shipment = self.shipments.require(shipment_id, include_archived=True)
        linked = self.db.query(TripShipment).filter(TripShipment.trip_id == trip.id, TripShipment.shipment_id == shipment.id).first()
        if linked is None:
            raise NotFoundError("Shipment is not part of this trip")
        if new_status == ShipmentStatus.DELIVERED:
            raise ValidationError("Capture a delivery proof to mark the shipment delivered")
        if new_status not in {ShipmentStatus.IN_TRANSIT, ShipmentStatus.OUT_FOR_DELIVERY, ShipmentStatus.FAILED_DELIVERY, ShipmentStatus.ON_HOLD}:
            raise ValidationError("Drivers can only report in-transit, out-for-delivery, failed or on-hold statuses")
        self.shipment_service._transition(shipment, new_status, note=note, actor_id=self.ctx.user.id, enforce_assignment=False)
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def _actor_can_operate(self, trip: Trip) -> bool:
        if self.ctx.can("trips:dispatch"):
            return True
        driver = self._driver_for_user()
        return bool(driver and trip.driver_id == driver.id and self.ctx.can("trips:read_own"))

    # ---------- dispatch board ----------
    def board(self) -> dict:
        self.ctx.require("trips:read_all")
        trips = self.db.execute(self.repo.scoped().order_by(Trip.created_at.desc()).limit(200)).scalars().all()
        vehicles = self.db.execute(
            select(Vehicle).where(Vehicle.company_id == self.company.id, Vehicle.archived_at.is_(None), Vehicle.status.in_(("available",)))
        ).scalars().all()
        drivers = self.db.execute(
            select(Driver).where(
                Driver.company_id == self.company.id,
                Driver.archived_at.is_(None),
                Driver.status == "available",
                Driver.id.not_in(
                    select(Trip.driver_id).where(
                        Trip.status.in_((TripStatus.SCHEDULED.value, TripStatus.IN_PROGRESS.value)),
                        Trip.driver_id.is_not(None),
                    )
                ),
            )
        ).scalars().all()
        assigned_shipments = select(TripShipment.shipment_id).join(Trip, Trip.id == TripShipment.trip_id).where(
            Trip.status.in_((TripStatus.SCHEDULED.value, TripStatus.IN_PROGRESS.value))
        )
        unassigned = self.db.execute(
            select(Shipment)
            .where(Shipment.company_id == self.company.id, Shipment.status.in_((ShipmentStatus.CONFIRMED.value, ShipmentStatus.DRAFT.value)))
            .where(Shipment.id.not_in(assigned_shipments))
            .order_by(Shipment.expected_pickup_at.asc().nulls_last(), Shipment.created_at.asc())
            .limit(100)
        ).scalars().all()
        columns: dict[str, list] = {status: [] for status in TripStatus}
        for trip in trips:
            columns[trip.status].append(
                {
                    "id": str(trip.id), "trip_number": trip.trip_number, "status": trip.status,
                    "start_location": trip.start_location, "destination": trip.destination,
                    "vehicle": trip.vehicle.registration_number if trip.vehicle else None,
                    "driver": trip.driver.full_name if trip.driver else None,
                    "estimated_start": trip.estimated_start, "shipments": len(trip.shipment_links),
                }
            )
        return {
            "columns": columns,
            "available_vehicles": [{"id": str(v.id), "registration_number": v.registration_number, "name": v.name, "capacity": float(v.capacity), "capacity_unit": v.capacity_unit} for v in vehicles],
            "available_drivers": [{"id": str(d.id), "full_name": d.full_name, "phone": d.phone} for d in drivers],
            "unassigned_shipments": [
                {
                    "id": str(s.id), "shipment_number": s.shipment_number, "status": s.status,
                    "customer": s.customer.name if s.customer else None,
                    "pickup_address": s.pickup_address, "delivery_address": s.delivery_address,
                    "priority": s.priority, "cargo_weight": float(s.cargo_weight),
                }
                for s in unassigned
            ],
        }


class DeliveryProofService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.shipments = ShipmentRepository(db, self.company.id)
        self.trips = TripRepository(db, self.company.id)
        self.proofs = DeliveryProofRepository(db, self.company.id)
        self.shipment_service = ShipmentService(db, ctx)

    def _shipment_for_actor(self, shipment_id: uuid.UUID) -> Shipment:
        shipment = self.shipments.require(shipment_id, include_archived=True)
        if self.ctx.can("shipments:read_all"):
            return shipment
        # Driver may only act on shipments in their assigned trip.
        if self.ctx.can("delivery_proofs:create"):
            link = self.db.query(TripShipment).join(Trip, Trip.id == TripShipment.trip_id).join(Driver, Driver.id == Trip.driver_id).filter(
                TripShipment.shipment_id == shipment.id, Driver.user_id == self.ctx.user.id
            ).first()
            if link:
                return shipment
        raise ForbiddenError("You cannot add a delivery proof for this shipment")

    def create(
        self,
        shipment_id: uuid.UUID,
        data: DeliveryProofCreate,
        *,
        photo: UploadFile | None = None,
    ) -> DeliveryProof:
        shipment = self._shipment_for_actor(shipment_id)
        if shipment.status == ShipmentStatus.DELIVERED:
            raise ConflictError("Shipment is already delivered")
        if shipment.status in {ShipmentStatus.CANCELLED, ShipmentStatus.DRAFT}:
            raise ConflictError(f"Cannot deliver a shipment in status {shipment.status}")
        if photo is None and not data.signature_data_url:
            raise ValidationError("A delivery photo or a receiver signature is required")

        photo_path = None
        if photo is not None:
            stored = save_upload(photo.file, photo.filename or "proof.jpg", photo.content_type, company_id=self.company.id, category="delivery-proofs")
            photo_path = stored.path
        signature_path = None
        if data.signature_data_url:
            signature_path = self._store_signature(data.signature_data_url)

        trip_link = self.db.query(TripShipment).filter(TripShipment.shipment_id == shipment.id).order_by(TripShipment.created_at.desc()).first()
        proof = DeliveryProof(
            company_id=self.company.id,
            shipment_id=shipment.id,
            trip_id=trip_link.trip_id if trip_link else None,
            receiver_name=data.receiver_name,
            receiver_phone=data.receiver_phone,
            delivered_at=data.delivered_at or utcnow(),
            photo_path=photo_path,
            signature_path=signature_path,
            notes=data.notes,
            latitude=data.latitude,
            longitude=data.longitude,
            created_by=self.ctx.user.id,
        )
        self.db.add(proof)
        self.db.flush()
        self.shipment_service._transition(
            shipment, ShipmentStatus.DELIVERED,
            note=f"Delivered to {data.receiver_name}", actor_id=self.ctx.user.id,
        )
        record_audit(self.db, self.ctx, action="delivery_proof.create", entity_type="delivery_proof", entity_id=proof.id, after={"shipment_id": str(shipment.id)})
        self.db.commit()
        self.db.refresh(proof)
        return proof

    def _store_signature(self, data_url: str) -> str:
        try:
            header, encoded = data_url.split(",", 1)
        except ValueError as exc:
            raise ValidationError("Invalid signature data") from exc
        if not header.startswith("data:image/png;base64"):
            raise ValidationError("Signature must be a base64 PNG data URL")
        try:
            payload = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValidationError("Invalid signature encoding") from exc
        if len(payload) > MAX_SIGNATURE_BYTES:
            raise ValidationError("Signature is too large")
        stored = save_bytes(payload, filename="signature.png", company_id=self.company.id, category="signatures", forced_mime="image/png")
        return stored.path

    def get_for_shipment(self, shipment_id: uuid.UUID) -> DeliveryProof:
        shipment = self.shipments.require(shipment_id)
        if not (self.ctx.can("shipments:read_all") or self.ctx.can("shipments:read_own")):
            raise ForbiddenError("You cannot view this delivery proof")
        proof = self.proofs.for_shipment(shipment.id)
        if proof is None:
            raise NotFoundError("Delivery proof not found")
        return proof

    def get_proof(self, proof_id: uuid.UUID) -> DeliveryProof:
        from app.models.logistics import Customer

        proof = self.proofs.get(proof_id)
        if proof is None:
            raise NotFoundError("Delivery proof not found")
        if self.ctx.can("shipments:read_all"):
            return proof
        shipment = self.shipments.require(proof.shipment_id, include_archived=True)
        customer = self.db.get(Customer, shipment.customer_id)
        if self.ctx.can("shipments:read_own") and customer and customer.user_id == self.ctx.user.id:
            return proof
        driver = self.db.query(Driver).filter(Driver.user_id == self.ctx.user.id).first()
        trip = self.trips.get(proof.trip_id) if proof.trip_id else None
        if driver and trip and trip.driver_id == driver.id:
            return proof
        raise ForbiddenError("You cannot view this delivery proof")
