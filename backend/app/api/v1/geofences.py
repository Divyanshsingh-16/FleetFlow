from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.tracking import GeofenceCreate, GeofenceEventOut, GeofenceOut, GeofenceUpdate
from app.services.tracking import GeofenceService

router = APIRouter(prefix="/geofences", tags=["geofences"])


@router.get("", response_model=Page[GeofenceOut])
def list_geofences(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), search: str | None = None,
    ctx: RequestContext = Depends(require_company("tracking:read")), db: Session = Depends(get_db),
):
    rows, total = GeofenceService(db, ctx).list(PageParams(page, page_size), search=search)
    return Page.create([GeofenceOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=GeofenceOut, status_code=201)
def create_geofence(payload: GeofenceCreate, ctx: RequestContext = Depends(require_company("geofences:manage")), db: Session = Depends(get_db)):
    return GeofenceService(db, ctx).create(payload)


@router.get("/events", response_model=Page[GeofenceEventOut])
def geofence_events(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    ctx: RequestContext = Depends(require_company("tracking:read")), db: Session = Depends(get_db),
):
    rows, total = GeofenceService(db, ctx).events(PageParams(page, page_size))
    return Page.create([GeofenceEventOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.patch("/{fence_id}", response_model=GeofenceOut)
def update_geofence(fence_id: uuid.UUID, payload: GeofenceUpdate, ctx: RequestContext = Depends(require_company("geofences:manage")), db: Session = Depends(get_db)):
    return GeofenceService(db, ctx).update(fence_id, payload)


@router.delete("/{fence_id}", status_code=204)
def delete_geofence(fence_id: uuid.UUID, ctx: RequestContext = Depends(require_company("geofences:manage")), db: Session = Depends(get_db)):
    GeofenceService(db, ctx).delete(fence_id)
    return Response(status_code=204)
