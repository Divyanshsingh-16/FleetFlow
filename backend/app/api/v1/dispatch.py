from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.services.dispatch import TripService

router = APIRouter(prefix="/dispatch", tags=["dispatch"])


@router.get("/board")
def dispatch_board(ctx: RequestContext = Depends(require_company("trips:read_all")), db: Session = Depends(get_db)):
    return TripService(db, ctx).board()
