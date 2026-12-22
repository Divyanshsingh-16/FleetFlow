from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.logistics import (
    DeliveryProofCreate,
    DeliveryProofOut,
    PortalShipmentRequest,
    ShipmentCreate,
    ShipmentOut,
    ShipmentStatusUpdate,
    ShipmentTimeline,
    ShipmentUpdate,
)
from app.services.dispatch import DeliveryProofService
from app.services.logistics import ShipmentService

router = APIRouter(prefix="/shipments", tags=["shipments"])


@router.get("", response_model=Page[ShipmentOut])
def list_shipments(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None, priority: str | None = None,
    customer_id: uuid.UUID | None = None, sort: str | None = None,
    order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db),
):
    rows, total = ShipmentService(db, ctx).list(PageParams(page, page_size), search=search, status=status, priority=priority, customer_id=customer_id, sort=sort, order=order)
    return Page.create([_out(r) for r in rows], total, PageParams(page, page_size))


def _out(shipment) -> ShipmentOut:
    data = ShipmentOut.model_validate(shipment)
    if shipment.customer:
        data.customer_name = shipment.customer.name
    return data


@router.post("", response_model=ShipmentOut, status_code=201)
def create_shipment(payload: ShipmentCreate, ctx: RequestContext = Depends(require_company("shipments:manage")), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).create(payload))


@router.post("/portal/requests", response_model=ShipmentOut, status_code=201)
def customer_request(payload: PortalShipmentRequest, ctx: RequestContext = Depends(require_company("shipments:read_own")), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).create_customer_request(payload))


@router.get("/{shipment_id}", response_model=ShipmentOut)
def get_shipment(shipment_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).get(shipment_id))


@router.patch("/{shipment_id}", response_model=ShipmentOut)
def update_shipment(shipment_id: uuid.UUID, payload: ShipmentUpdate, ctx: RequestContext = Depends(require_company("shipments:manage")), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).update(shipment_id, payload))


@router.post("/{shipment_id}/status", response_model=ShipmentOut)
def update_status(shipment_id: uuid.UUID, payload: ShipmentStatusUpdate, ctx: RequestContext = Depends(require_company("shipments:manage")), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).change_status(shipment_id, payload.status, payload.note))


@router.post("/{shipment_id}/cancel", response_model=ShipmentOut)
def cancel_shipment(shipment_id: uuid.UUID, payload: ShipmentStatusUpdate | None = None, ctx: RequestContext = Depends(require_company("shipments:manage")), db: Session = Depends(get_db)):
    return _out(ShipmentService(db, ctx).cancel(shipment_id, payload.note if payload else None))


@router.get("/{shipment_id}/timeline", response_model=ShipmentTimeline)
def shipment_timeline(shipment_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    data = ShipmentService(db, ctx).timeline(shipment_id)
    return ShipmentTimeline(
        shipment=_out(data["shipment"]), history=data["history"],
        trip_id=data["trip_id"], trip_number=data["trip_number"], delivery_proof_id=data["delivery_proof_id"],
    )


@router.post("/{shipment_id}/delivery-proof", response_model=DeliveryProofOut, status_code=201)
def create_delivery_proof(
    shipment_id: uuid.UUID,
    receiver_name: str = Form(..., min_length=2, max_length=180),
    receiver_phone: str | None = Form(None, max_length=40),
    notes: str | None = Form(None),
    latitude: float | None = Form(None, ge=-90, le=90),
    longitude: float | None = Form(None, ge=-180, le=180),
    signature_data_url: str | None = Form(None),
    photo: UploadFile | None = File(None),
    ctx: RequestContext = Depends(require_company("delivery_proofs:create")),
    db: Session = Depends(get_db),
):
    data = DeliveryProofCreate(
        receiver_name=receiver_name, receiver_phone=receiver_phone, notes=notes,
        latitude=latitude, longitude=longitude, signature_data_url=signature_data_url,
    )
    return DeliveryProofService(db, ctx).create(shipment_id, data, photo=photo)


@router.get("/{shipment_id}/delivery-proof", response_model=DeliveryProofOut)
def get_delivery_proof(shipment_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    return DeliveryProofService(db, ctx).get_for_shipment(shipment_id)
