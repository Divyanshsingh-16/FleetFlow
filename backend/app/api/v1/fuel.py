from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.fleet import FuelRecordCreate, FuelRecordOut
from app.services.operations import FuelService

router = APIRouter(prefix="/fuel", tags=["fuel"])


@router.get("", response_model=Page[FuelRecordOut])
def list_fuel(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    vehicle_id: uuid.UUID | None = None, sort: str | None = None,
    order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("fuel:read")), db: Session = Depends(get_db),
):
    rows, total = FuelService(db, ctx).list(PageParams(page, page_size), vehicle_id=vehicle_id, sort=sort, order=order)
    return Page.create([FuelRecordOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=FuelRecordOut, status_code=201)
def create_fuel(payload: FuelRecordCreate, ctx: RequestContext = Depends(require_company("fuel:manage")), db: Session = Depends(get_db)):
    return FuelService(db, ctx).create(payload)


@router.get("/monthly-totals")
def monthly_totals(ctx: RequestContext = Depends(require_company("fuel:read")), db: Session = Depends(get_db)):
    return FuelService(db, ctx).monthly_totals()


@router.get("/efficiency/{vehicle_id}")
def efficiency(vehicle_id: uuid.UUID, ctx: RequestContext = Depends(require_company("fuel:read")), db: Session = Depends(get_db)):
    return FuelService(db, ctx).efficiency(vehicle_id)
