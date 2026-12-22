from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.logistics import CustomerCreate, CustomerOut, CustomerUpdate
from app.services.logistics import CustomerService

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=Page[CustomerOut])
def list_customers(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None,
    sort: str | None = None, order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("customers:read")), db: Session = Depends(get_db),
):
    rows, total = CustomerService(db, ctx).list(PageParams(page, page_size), search=search, status=status, sort=sort, order=order)
    return Page.create([CustomerOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(payload: CustomerCreate, ctx: RequestContext = Depends(require_company("customers:manage")), db: Session = Depends(get_db)):
    return CustomerService(db, ctx).create(payload)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: uuid.UUID, ctx: RequestContext = Depends(require_company("customers:read")), db: Session = Depends(get_db)):
    return CustomerService(db, ctx).get(customer_id)


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: uuid.UUID, payload: CustomerUpdate, ctx: RequestContext = Depends(require_company("customers:manage")), db: Session = Depends(get_db)):
    return CustomerService(db, ctx).update(customer_id, payload)
