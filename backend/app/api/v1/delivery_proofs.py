from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.files import resolve_upload_path
from app.services.dispatch import DeliveryProofService

router = APIRouter(prefix="/delivery-proofs", tags=["delivery-proofs"])


@router.get("/{proof_id}/photo")
def download_photo(proof_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    proof = DeliveryProofService(db, ctx).get_proof(proof_id)
    if not proof.photo_path:
        raise NotFoundError("This delivery proof has no photo")
    return FileResponse(resolve_upload_path(proof.photo_path), filename="delivery-photo")


@router.get("/{proof_id}/signature")
def download_signature(proof_id: uuid.UUID, ctx: RequestContext = Depends(require_company()), db: Session = Depends(get_db)):
    proof = DeliveryProofService(db, ctx).get_proof(proof_id)
    if not proof.signature_path:
        raise NotFoundError("This delivery proof has no signature")
    return FileResponse(resolve_upload_path(proof.signature_path), media_type="image/png", filename="signature.png")
