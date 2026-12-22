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
from app.schemas.fleet import DriverCreate, DriverDocumentOut, DriverOut, DriverUpdate
from app.services.fleet import DriverService

router = APIRouter(prefix="/drivers", tags=["drivers"])


@router.get("", response_model=Page[DriverOut])
def list_drivers(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None,
    sort: str | None = None, order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("drivers:read")), db: Session = Depends(get_db),
):
    rows, total = DriverService(db, ctx).list(PageParams(page, page_size), search=search, status=status, sort=sort, order=order)
    return Page.create([DriverOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=DriverOut, status_code=201)
def create_driver(payload: DriverCreate, ctx: RequestContext = Depends(require_company("drivers:manage")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).create(payload)


@router.get("/documents/{document_id}/download")
def download_document(document_id: uuid.UUID, ctx: RequestContext = Depends(require_company("drivers:read")), db: Session = Depends(get_db)):
    document = DriverService(db, ctx).get_document(document_id)
    path = resolve_upload_path(document.file_path)
    return FileResponse(path, media_type=document.mime_type, filename=document.file_name)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, ctx: RequestContext = Depends(require_company("documents:manage")), db: Session = Depends(get_db)):
    DriverService(db, ctx).delete_document(document_id)
    return Response(status_code=204)


@router.get("/{driver_id}", response_model=DriverOut)
def get_driver(driver_id: uuid.UUID, ctx: RequestContext = Depends(require_company("drivers:read")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).get(driver_id)


@router.patch("/{driver_id}", response_model=DriverOut)
def update_driver(driver_id: uuid.UUID, payload: DriverUpdate, ctx: RequestContext = Depends(require_company("drivers:manage")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).update(driver_id, payload)


@router.post("/{driver_id}/archive", response_model=DriverOut)
def archive_driver(driver_id: uuid.UUID, ctx: RequestContext = Depends(require_company("drivers:manage")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).archive(driver_id)


@router.get("/{driver_id}/history")
def driver_history(driver_id: uuid.UUID, ctx: RequestContext = Depends(require_company("drivers:read")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).history(driver_id)


@router.get("/{driver_id}/documents", response_model=list[DriverDocumentOut])
def list_documents(driver_id: uuid.UUID, ctx: RequestContext = Depends(require_company("drivers:read")), db: Session = Depends(get_db)):
    return DriverService(db, ctx).list_documents(driver_id)


@router.post("/{driver_id}/documents", response_model=DriverDocumentOut, status_code=201)
def upload_document(
    driver_id: uuid.UUID,
    document_type: str = Form(..., min_length=2, max_length=60),
    expires_at: date | None = Form(None),
    file: UploadFile = File(...),
    ctx: RequestContext = Depends(require_company("documents:manage")),
    db: Session = Depends(get_db),
):
    return DriverService(db, ctx).upload_document(driver_id, document_type=document_type, expires_at=expires_at, file=file)
