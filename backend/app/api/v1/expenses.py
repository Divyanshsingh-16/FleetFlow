from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.fleet import ExpenseCreate, ExpenseDecision, ExpenseOut, ExpenseUpdate
from app.services.operations import ExpenseService

router = APIRouter(prefix="/expenses", tags=["expenses"])


@router.get("", response_model=Page[ExpenseOut])
def list_expenses(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    search: str | None = None, status: str | None = None, category: str | None = None,
    vehicle_id: uuid.UUID | None = None, sort: str | None = None,
    order: str = Query("desc", pattern="^(asc|desc)$"),
    ctx: RequestContext = Depends(require_company("expenses:read")), db: Session = Depends(get_db),
):
    rows, total = ExpenseService(db, ctx).list(PageParams(page, page_size), search=search, status=status, category=category, vehicle_id=vehicle_id, sort=sort, order=order)
    return Page.create([ExpenseOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.post("", response_model=ExpenseOut, status_code=201)
def create_expense(payload: ExpenseCreate, ctx: RequestContext = Depends(require_company("expenses:manage")), db: Session = Depends(get_db)):
    return ExpenseService(db, ctx).create(payload)


@router.get("/category-totals")
def category_totals(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("expenses:read")), db: Session = Depends(get_db),
):
    return ExpenseService(db, ctx).category_totals(date_from, date_to)


@router.get("/{expense_id}", response_model=ExpenseOut)
def get_expense(expense_id: uuid.UUID, ctx: RequestContext = Depends(require_company("expenses:read")), db: Session = Depends(get_db)):
    return ExpenseService(db, ctx).get(expense_id)


@router.patch("/{expense_id}", response_model=ExpenseOut)
def update_expense(expense_id: uuid.UUID, payload: ExpenseUpdate, ctx: RequestContext = Depends(require_company("expenses:manage")), db: Session = Depends(get_db)):
    return ExpenseService(db, ctx).update(expense_id, payload)


@router.post("/{expense_id}/decision", response_model=ExpenseOut)
def decide_expense(expense_id: uuid.UUID, payload: ExpenseDecision, ctx: RequestContext = Depends(require_company("expenses:approve")), db: Session = Depends(get_db)):
    return ExpenseService(db, ctx).decide(expense_id, payload)


@router.post("/{expense_id}/receipt", response_model=ExpenseOut)
def upload_receipt(expense_id: uuid.UUID, file: UploadFile = File(...), ctx: RequestContext = Depends(require_company("expenses:manage")), db: Session = Depends(get_db)):
    return ExpenseService(db, ctx).upload_receipt(expense_id, file)
