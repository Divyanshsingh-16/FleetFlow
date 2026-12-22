from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.logistics import (
    ShipmentOut,
    ShipmentStatusUpdate,
    TripAssign,
    TripCompleteRequest,
    TripCreate,
    TripDetail,
    TripOut,
    TripStopOut,
    TripStopUpdate,
    TripUpdate,
)
from app.services.dispatch import TripService

router = APIRouter(prefix="/trips", tags=["trips"])


def _trip_out(trip) -> TripOut:
    out = TripOut.model_validate(trip)
    out.vehicle_registration = trip.vehicle.registration_number if trip.vehicle else None
    out.driver_name = trip.driver.full_name if trip.driver else None
    out.shipment_ids = [link.shipment_id for link in trip.shipment_links]
    return out


@router.get("", response_model=Page[TripOut])
def list_trips(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None,
    vehicle_id: uuid.UUID | None = None, driver_id: uuid.UUID | None = None,
    sort: str | None = None, order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db),
):
    rows, total = TripService(db, ctx).list(PageParams(page, page_size), search=search, status=status, vehicle_id=vehicle_id, driver_id=driver_id, sort=sort, order=order)
    return Page.create([_trip_out(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=TripOut, status_code=201)
def create_trip(payload: TripCreate, ctx: RequestContext = Depends(require_company("trips:manage")), db: Session = Depends(get_db)):
    return _trip_out(TripService(db, ctx).create(payload))


@router.get("/{trip_id}", response_model=TripDetail)
def get_trip(trip_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    data = TripService(db, ctx).detail(trip_id)
    trip_out = _trip_out(data["trip"])
    return TripDetail(
        **trip_out.model_dump(),
        stops=[TripStopOut.model_validate(s) for s in data["stops"]],
        shipments=[ShipmentOut.model_validate(s) for s in data["shipments"]],
        expenses_total=data["expenses_total"],
    )


@router.patch("/{trip_id}", response_model=TripOut)
def update_trip(trip_id: uuid.UUID, payload: TripUpdate, ctx: RequestContext = Depends(require_company("trips:manage")), db: Session = Depends(get_db)):
    return _trip_out(TripService(db, ctx).update(trip_id, payload))


@router.post("/{trip_id}/assign", response_model=TripOut)
def assign_trip(trip_id: uuid.UUID, payload: TripAssign, ctx: RequestContext = Depends(require_company("trips:dispatch")), db: Session = Depends(get_db)):
    return _trip_out(TripService(db, ctx).assign(trip_id, vehicle_id=payload.vehicle_id, driver_id=payload.driver_id))


@router.post("/{trip_id}/start", response_model=TripOut)
def start_trip(trip_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    return _trip_out(TripService(db, ctx).start(trip_id))


@router.post("/{trip_id}/complete", response_model=TripOut)
def complete_trip(trip_id: uuid.UUID, payload: TripCompleteRequest | None = None, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    service = TripService(db, ctx)
    return _trip_out(service.complete(trip_id, actual_distance_km=payload.actual_distance_km if payload else None, notes=payload.notes if payload else None))


@router.post("/{trip_id}/cancel", response_model=TripOut)
def cancel_trip(trip_id: uuid.UUID, payload: TripCompleteRequest | None = None, ctx: RequestContext = Depends(require_company("trips:dispatch")), db: Session = Depends(get_db)):
    return _trip_out(TripService(db, ctx).cancel(trip_id, payload.notes if payload else None))


@router.patch("/{trip_id}/stops/{stop_id}", response_model=TripStopOut)
def update_stop(trip_id: uuid.UUID, stop_id: uuid.UUID, payload: TripStopUpdate, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    return TripService(db, ctx).update_stop(trip_id, stop_id, status=payload.status, notes=payload.notes)


@router.post("/{trip_id}/shipments/{shipment_id}/status", response_model=ShipmentOut)
def update_trip_shipment_status(
    trip_id: uuid.UUID, shipment_id: uuid.UUID, payload: ShipmentStatusUpdate,
    ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db),
):
    return TripService(db, ctx).update_shipment_status(trip_id, shipment_id, payload.status, payload.note)
