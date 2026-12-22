import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.constants import SHIPMENT_TERMINAL_STATUSES, SHIPMENT_TRANSITIONS, ShipmentStatus
from app.core.context import RequestContext
from app.core.exceptions import ConflictError, ForbiddenError, InvalidTransitionError, NotFoundError, ValidationError
from app.core.pagination import PageParams
from app.models.logistics import Customer, DeliveryProof, Shipment, ShipmentStatusHistory, Trip, TripShipment
from app.repositories.logistics import (
    CustomerRepository,
    DeliveryProofRepository,
    ShipmentHistoryRepository,
    ShipmentRepository,
    TripRepository,
)
from app.schemas.logistics import CustomerCreate, CustomerUpdate, ShipmentCreate, ShipmentUpdate
from app.services.audit import record_audit
from app.services.common import next_number, utcnow
from app.services.notification import notify_permission


class CustomerService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = CustomerRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None, status=None, sort=None, order="desc"):
        return self.repo.paginate(params, search=search, sort=sort, order=order, filters={"status": status})

    def get(self, customer_id: uuid.UUID) -> Customer:
        return self.repo.require(customer_id)

    def create(self, data: CustomerCreate) -> Customer:
        code = data.code or next_number(self.db, Customer, self.company.id, "CUS", width=4)
        if self.repo.find_one(code=code):
            raise ConflictError("A customer with this code already exists")
        customer = Customer(company_id=self.company.id, **data.model_dump(exclude={"code"}), code=code)
        self.db.add(customer)
        self.db.flush()
        record_audit(self.db, self.ctx, action="customer.create", entity_type="customer", entity_id=customer.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def update(self, customer_id: uuid.UUID, data: CustomerUpdate) -> Customer:
        customer = self.repo.require(customer_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(customer, field, value)
        record_audit(self.db, self.ctx, action="customer.update", entity_type="customer", entity_id=customer.id)
        self.db.commit()
        self.db.refresh(customer)
        return customer


class ShipmentService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = ShipmentRepository(db, self.company.id)
        self.history = ShipmentHistoryRepository(db)
        self.customers = CustomerRepository(db, self.company.id)
        self.trips = TripRepository(db, self.company.id)
        self.proofs = DeliveryProofRepository(db, self.company.id)

    # ---------- access ----------
    def _read_stmt(self):
        if self.ctx.can("shipments:read_all"):
            return self.repo.scoped()
        if self.ctx.can("shipments:read_own"):
            return self.repo.for_customer_user(self.ctx.user.id)
        raise ForbiddenError("You do not have permission to view shipments")

    def _ensure_can_read(self, shipment: Shipment) -> None:
        if self.ctx.can("shipments:read_all") or self.ctx.is_superadmin:
            return
        customer = self.customers.get(shipment.customer_id)
        if self.ctx.can("shipments:read_own") and customer and customer.user_id == self.ctx.user.id:
            return
        raise ForbiddenError("You cannot access this shipment")

    # ---------- queries ----------
    def list(self, params: PageParams, *, search=None, status=None, priority=None, customer_id=None, sort=None, order="desc"):
        rows, total = self.repo.paginate(
            params,
            search=search,
            sort=sort,
            order=order,
            filters={"status": status, "priority": priority, "customer_id": customer_id},
            stmt=self._read_stmt(),
        )
        return rows, total

    def get(self, shipment_id: uuid.UUID) -> Shipment:
        shipment = self.repo.require(shipment_id, include_archived=True)
        self._ensure_can_read(shipment)
        return shipment

    def timeline(self, shipment_id: uuid.UUID) -> dict:
        shipment = self.get(shipment_id)
        link = self.db.query(TripShipment).filter(TripShipment.shipment_id == shipment.id).order_by(TripShipment.created_at.desc()).first()
        trip = self.trips.get(link.trip_id) if link else None
        proof = self.proofs.for_shipment(shipment.id)
        return {
            "shipment": shipment,
            "history": self.history.for_shipment(shipment.id),
            "trip_id": trip.id if trip else None,
            "trip_number": trip.trip_number if trip else None,
            "delivery_proof_id": proof.id if proof else None,
        }

    # ---------- writes ----------
    def create(self, data: ShipmentCreate) -> Shipment:
        self.ctx.require("shipments:manage")
        customer = self.customers.require(data.customer_id)
        if customer.status != "active":
            raise ValidationError("Customer is inactive")
        shipment = Shipment(
            company_id=self.company.id,
            shipment_number=next_number(self.db, Shipment, self.company.id, "SHP"),
            **data.model_dump(),
            created_by=self.ctx.user.id,
        )
        self.db.add(shipment)
        self.db.flush()
        self.db.add(
            ShipmentStatusHistory(
                shipment_id=shipment.id, from_status=None, to_status=shipment.status,
                note="Shipment created", changed_by=self.ctx.user.id,
            )
        )
        record_audit(self.db, self.ctx, action="shipment.create", entity_type="shipment", entity_id=shipment.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def create_customer_request(self, data: ShipmentCreate) -> Shipment:
        customer = self.customers.find_one(user_id=self.ctx.user.id)
        if customer is None:
            raise ValidationError("Your account is not linked to a customer profile")
        if data.customer_id != customer.id:
            raise ForbiddenError("You can only create shipments for your own customer account")
        shipment = Shipment(
            company_id=self.company.id,
            shipment_number=next_number(self.db, Shipment, self.company.id, "SHP"),
            **data.model_dump(exclude={"status"}),
            status=ShipmentStatus.DRAFT,
            created_by=self.ctx.user.id,
        )
        self.db.add(shipment)
        self.db.flush()
        self.db.add(ShipmentStatusHistory(shipment_id=shipment.id, to_status=shipment.status, note="Shipment request submitted", changed_by=self.ctx.user.id))
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def update(self, shipment_id: uuid.UUID, data: ShipmentUpdate) -> Shipment:
        self.ctx.require("shipments:manage")
        shipment = self.repo.require(shipment_id)
        if shipment.status not in {ShipmentStatus.DRAFT, ShipmentStatus.CONFIRMED, ShipmentStatus.ON_HOLD}:
            raise ConflictError("Shipment can only be edited before pickup or while on hold")
        if data.customer_id is not None:
            self.customers.require(data.customer_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(shipment, field, value)
        record_audit(self.db, self.ctx, action="shipment.update", entity_type="shipment", entity_id=shipment.id)
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def change_status(self, shipment_id: uuid.UUID, new_status: str, note: str | None = None) -> Shipment:
        self.ctx.require("shipments:manage")
        shipment = self.repo.require(shipment_id)
        self._transition(shipment, new_status, note=note, actor_id=self.ctx.user.id)
        record_audit(self.db, self.ctx, action="shipment.status", entity_type="shipment", entity_id=shipment.id, after={"status": new_status})
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def _transition(self, shipment: Shipment, new_status: str, *, note: str | None, actor_id: uuid.UUID | None, enforce_assignment: bool = True) -> None:
        try:
            target = ShipmentStatus(new_status)
        except ValueError as exc:
            raise ValidationError(f"Unknown shipment status: {new_status}") from exc
        current = ShipmentStatus(shipment.status)
        if target == current:
            return
        if target not in SHIPMENT_TRANSITIONS.get(current, set()):
            raise InvalidTransitionError(f"Cannot move shipment from {current} to {target}")
        if target == ShipmentStatus.ASSIGNED and enforce_assignment:
            link = self.db.query(TripShipment).filter(TripShipment.shipment_id == shipment.id).first()
            if link is None:
                raise ConflictError("Create/assign a trip before marking the shipment as assigned")
        if target == ShipmentStatus.DELIVERED:
            proof = self.proofs.for_shipment(shipment.id)
            if proof is None:
                raise ConflictError("A delivery proof is required before marking the shipment delivered")
        shipment.status = target.value
        if target == ShipmentStatus.DELIVERED:
            shipment.delivered_at = utcnow()
        self.db.add(
            ShipmentStatusHistory(
                shipment_id=shipment.id, from_status=current.value, to_status=target.value,
                note=note, changed_by=actor_id,
            )
        )
        notify_permission(
            self.db,
            company_id=self.company.id,
            permission="shipments:read_all",
            type=f"shipment_{target.value}",
            title=f"Shipment {shipment.shipment_number} is now {target.value.replace('_', ' ')}",
            body=note,
            data={"shipment_id": str(shipment.id), "status": target.value},
        )

    def cancel(self, shipment_id: uuid.UUID, note: str | None = None) -> Shipment:
        self.ctx.require("shipments:manage")
        shipment = self.repo.require(shipment_id)
        if shipment.status in SHIPMENT_TERMINAL_STATUSES:
            raise ConflictError("Shipment is already final")
        link = self.db.query(TripShipment).filter(TripShipment.shipment_id == shipment.id).first()
        if link:
            trip = self.trips.get(link.trip_id)
            if trip and trip.status == "in_progress":
                raise ConflictError("Cannot cancel a shipment that is on an in-progress trip")
        previous = shipment.status
        shipment.status = ShipmentStatus.CANCELLED.value
        self.db.add(ShipmentStatusHistory(shipment_id=shipment.id, from_status=previous, to_status=shipment.status, note=note or "Shipment cancelled", changed_by=self.ctx.user.id))
        record_audit(self.db, self.ctx, action="shipment.cancel", entity_type="shipment", entity_id=shipment.id)
        self.db.commit()
        self.db.refresh(shipment)
        return shipment
