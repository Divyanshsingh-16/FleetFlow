import re
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError, ValidationError
from app.core.security import generate_opaque_token, hash_password, hash_token, verify_password


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60] or "company"


def unique_slug(db: Session, name: str, model) -> str:
    base = slugify(name)
    candidate = base
    counter = 1
    while db.query(model).filter(model.slug == candidate).first() is not None:
        counter += 1
        candidate = f"{base}-{counter}"
    return candidate


def next_number(db: Session, model, company_id: uuid.UUID, prefix: str, width: int = 5) -> str:
    count = db.query(model).filter(model.company_id == company_id).count()
    return f"{prefix}-{count + 1:0{width}d}"


def validate_password(password: str) -> None:
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValidationError("Password must contain at least one letter and one number")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def authenticate_password(user, password: str) -> None:
    if not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password")


def ensure_company_active(company, *, is_superadmin: bool = False) -> None:
    if company is not None and company.status in {"suspended", "archived"} and not is_superadmin:
        raise ForbiddenError("This company account is suspended. Contact your administrator.")


def hash_new_password(password: str) -> str:
    validate_password(password)
    return hash_password(password)


def new_token_pair_payload(refresh_token: str, access_token: str, expires_in: int, company_id) -> dict:
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "company_id": company_id,
    }


def issue_activation_token() -> tuple[str, str]:
    token = generate_opaque_token()
    return token, hash_token(token)
