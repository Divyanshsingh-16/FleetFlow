from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.fleet import (
    MaintenanceRecordCreate,
    MaintenanceRecordOut,
    MaintenanceRecordUpdate,
    MaintenanceVendorCreate,
    MaintenanceVendorOut,
)
from app.services.operations import MaintenanceService

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


@router.get("", response_model=Page[MaintenanceRecordOut])
def list_maintenance(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, vehicle_id: uuid.UUID | None = None,
    sort: str | None = None, order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("maintenance:read")), db: Session = Depends(get_db),
):
    rows, total = MaintenanceService(db, ctx).list(PageParams(page, page_size), search=search, vehicle_id=vehicle_id, sort=sort, order=order)
    return Page.create([MaintenanceRecordOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=MaintenanceRecordOut, status_code=201)
def create_maintenance(payload: MaintenanceRecordCreate, ctx: RequestContext = Depends(require_company("maintenance:manage")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).create(payload)


@router.get("/upcoming", response_model=list[MaintenanceRecordOut])
def upcoming_maintenance(limit: int = Query(10, ge=1, le=50), ctx: RequestContext = Depends(require_company("maintenance:read")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).upcoming(limit)


@router.get("/vendors", response_model=list[MaintenanceVendorOut])
def list_vendors(ctx: RequestContext = Depends(require_company("maintenance:read")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).list_vendors()


@router.post("/vendors", response_model=MaintenanceVendorOut, status_code=201)
def create_vendor(payload: MaintenanceVendorCreate, ctx: RequestContext = Depends(require_company("maintenance:manage")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).create_vendor(payload)


@router.get("/{record_id}", response_model=MaintenanceRecordOut)
def get_maintenance(record_id: uuid.UUID, ctx: RequestContext = Depends(require_company("maintenance:read")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).get(record_id)


@router.patch("/{record_id}", response_model=MaintenanceRecordOut)
def update_maintenance(record_id: uuid.UUID, payload: MaintenanceRecordUpdate, ctx: RequestContext = Depends(require_company("maintenance:manage")), db: Session = Depends(get_db)):
    return MaintenanceService(db, ctx).update(record_id, payload)
