from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company, require_superadmin
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.company import CompanyOut, CompanyUpdate, PlatformCompanyUpdate
from app.services.company import CompanyService

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("/current", response_model=CompanyOut)
def current_company(ctx: RequestContext = Depends(require_company("company:read")), db: Session = Depends(get_db)):
    return CompanyService(db).current(ctx)


@router.patch("/current", response_model=CompanyOut)
def update_company(payload: CompanyUpdate, ctx: RequestContext = Depends(require_company("company:manage")), db: Session = Depends(get_db)):
    return CompanyService(db).update(ctx, payload)


@router.get("/platform", response_model=Page[CompanyOut])
def platform_companies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    ctx: RequestContext = Depends(require_superadmin()),
    db: Session = Depends(get_db),
):
    rows, total = CompanyService(db).platform_list(ctx, page=page, page_size=page_size, search=search)
    return Page.create([CompanyOut.model_validate(r) for r in rows], total, PageParams(page=page, page_size=page_size))


@router.patch("/platform/{company_id}", response_model=CompanyOut)
def platform_update_company(company_id: uuid.UUID, payload: PlatformCompanyUpdate, ctx: RequestContext = Depends(require_superadmin()), db: Session = Depends(get_db)):
    return CompanyService(db).platform_update(ctx, company_id, payload)
