from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.services.analytics import AnalyticsService
from app.services.reports import export_report

router = APIRouter(prefix="/reports", tags=["reports"])

REPORTS = {
    "fleet": "Fleet utilization and maintenance",
    "deliveries": "Shipment delivery performance",
    "drivers": "Driver performance",
    "expenses": "Operating expenses and cost per km",
}


@router.get("")
def available_reports(ctx: RequestContext = Depends(require_company("reports:export"))):
    return [{"key": key, "description": desc} for key, desc in REPORTS.items()]


@router.get("/{report}")
def export(
    report: str,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    ctx: RequestContext = Depends(require_company("reports:export")),
    db: Session = Depends(get_db),
):
    service = AnalyticsService(db, ctx)
    builders = {
        "fleet": service.fleet_report,
        "deliveries": service.delivery_report,
        "drivers": service.driver_report,
        "expenses": service.expense_report,
    }
    builder = builders.get(report)
    if builder is None:
        raise NotFoundError(f"Unknown report '{report}'")
    table = builder(date_from, date_to)
    payload, media_type, filename = export_report(table, format)
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
