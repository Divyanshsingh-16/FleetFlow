from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.schemas.company import DashboardResponse
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _service(ctx: RequestContext, db: Session) -> AnalyticsService:
    return AnalyticsService(db, ctx)


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("analytics:read")), db: Session = Depends(get_db),
):
    return _service(ctx, db).dashboard(date_from, date_to)


@router.get("/fleet")
def fleet_report(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("analytics:read")), db: Session = Depends(get_db),
):
    return _service(ctx, db).fleet_report(date_from, date_to)


@router.get("/deliveries")
def delivery_report(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("analytics:read")), db: Session = Depends(get_db),
):
    return _service(ctx, db).delivery_report(date_from, date_to)


@router.get("/drivers")
def driver_report(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("analytics:read")), db: Session = Depends(get_db),
):
    return _service(ctx, db).driver_report(date_from, date_to)


@router.get("/expenses")
def expense_report(
    date_from: date | None = None, date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("analytics:read")), db: Session = Depends(get_db),
):
    return _service(ctx, db).expense_report(date_from, date_to)
