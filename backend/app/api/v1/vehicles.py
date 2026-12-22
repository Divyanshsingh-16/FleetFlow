from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.files import resolve_upload_path
from app.core.pagination import Page, PageParams
from app.schemas.fleet import VehicleCreate, VehicleDocumentOut, VehicleOut, VehicleUpdate
from app.services.fleet import VehicleService

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


@router.get("", response_model=Page[VehicleOut])
def list_vehicles(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None, vehicle_type: str | None = None,
    sort: str | None = None, order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db),
):
    rows, total = VehicleService(db, ctx).list(PageParams(page, page_size), search=search, status=status, vehicle_type=vehicle_type, sort=sort, order=order)
    return Page.create([VehicleOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=VehicleOut, status_code=201)
def create_vehicle(payload: VehicleCreate, ctx: RequestContext = Depends(require_company("vehicles:manage")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).create(payload)


@router.get("/expiring-documents")
def expiring_documents(
    within_days: int = Query(30, ge=1, le=365),
    ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db),
):
    return VehicleService(db, ctx).expiring_documents(within_days)


@router.get("/documents/{document_id}/download")
def download_document(document_id: uuid.UUID, ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db)):
    document = VehicleService(db, ctx).get_document(document_id)
    path = resolve_upload_path(document.file_path)
    return FileResponse(path, media_type=document.mime_type, filename=document.file_name)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, ctx: RequestContext = Depends(require_company("documents:manage")), db: Session = Depends(get_db)):
    VehicleService(db, ctx).delete_document(document_id)
    return Response(status_code=204)


@router.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: uuid.UUID, ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).get(vehicle_id)


@router.patch("/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(vehicle_id: uuid.UUID, payload: VehicleUpdate, ctx: RequestContext = Depends(require_company("vehicles:manage")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).update(vehicle_id, payload)


@router.post("/{vehicle_id}/archive", response_model=VehicleOut)
def archive_vehicle(vehicle_id: uuid.UUID, ctx: RequestContext = Depends(require_company("vehicles:manage")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).archive(vehicle_id)


@router.get("/{vehicle_id}/history")
def vehicle_history(vehicle_id: uuid.UUID, ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).history(vehicle_id)


@router.get("/{vehicle_id}/documents", response_model=list[VehicleDocumentOut])
def list_documents(vehicle_id: uuid.UUID, ctx: RequestContext = Depends(require_company("vehicles:read")), db: Session = Depends(get_db)):
    return VehicleService(db, ctx).list_documents(vehicle_id)


@router.post("/{vehicle_id}/documents", response_model=VehicleDocumentOut, status_code=201)
def upload_document(
    vehicle_id: uuid.UUID,
    document_type: str = Form(..., min_length=2, max_length=60),
    expires_at: date | None = Form(None),
    file: UploadFile = File(...),
    ctx: RequestContext = Depends(require_company("documents:manage")),
    db: Session = Depends(get_db),
):
    return VehicleService(db, ctx).upload_document(vehicle_id, document_type=document_type, expires_at=expires_at, file=file)
