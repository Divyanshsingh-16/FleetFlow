from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_context, get_current_user
from app.core.config import settings
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.models.tenancy import User
from app.schemas.auth import (
    ActivateAccountRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    RegisterCompanyRequest,
    ResetPasswordRequest,
    SwitchCompanyRequest,
    TokenPair,
)
from app.schemas.common import MessageResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "ff_refresh"


def _client(request: Request) -> tuple[str | None, str | None]:
    forwarded = request.headers.get("x-forwarded-for")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else None)
    return request.headers.get("user-agent"), ip


def _auth_rate_limit(request: Request) -> None:
    forwarded = request.headers.get("x-forwarded-for")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    rate_limiter.check(f"auth:{ip}", settings.auth_rate_limit_per_minute)


def _set_refresh_cookie(response: Response, pair: TokenPair) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=pair.refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/api/v1/auth",
    )


@router.post("/register-company", response_model=TokenPair, status_code=201, dependencies=[Depends(_auth_rate_limit)])
def register_company(payload: RegisterCompanyRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user_agent, ip = _client(request)
    service = AuthService(db)
    _, company, pair = service.register_company(payload, user_agent=user_agent, ip=ip)
    db.commit()
    _set_refresh_cookie(response, pair)
    return pair


@router.post("/login", response_model=TokenPair, dependencies=[Depends(_auth_rate_limit)])
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user_agent, ip = _client(request)
    service = AuthService(db)
    pair = service.login(payload, user_agent=user_agent, ip=ip)
    db.commit()
    _set_refresh_cookie(response, pair)
    return pair


@router.post("/refresh", response_model=TokenPair, dependencies=[Depends(_auth_rate_limit)])
def refresh(
    response: Response,
    request: Request,
    payload: RefreshRequest | None = None,
    ff_refresh: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    token = (payload.refresh_token if payload else None) or ff_refresh
    if not token:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Refresh token required")
    user_agent, ip = _client(request)
    pair = AuthService(db).refresh(token, user_agent=user_agent, ip=ip)
    db.commit()
    _set_refresh_cookie(response, pair)
    return pair


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    payload: RefreshRequest | None = None,
    ff_refresh: str | None = Cookie(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = (payload.refresh_token if payload else None) or ff_refresh
    AuthService(db).logout(token, user)
    db.commit()
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    return MessageResponse(message="Signed out")


@router.get("/me", response_model=MeResponse)
def me(ctx: RequestContext = Depends(get_context), db: Session = Depends(get_db)):
    return AuthService(db).me(ctx)


@router.post("/switch-company", response_model=TokenPair)
def switch_company(payload: SwitchCompanyRequest, request: Request, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_agent, ip = _client(request)
    pair = AuthService(db).switch_company(user, payload, user_agent=user_agent, ip=ip)
    db.commit()
    _set_refresh_cookie(response, pair)
    return pair


@router.post("/forgot-password", response_model=MessageResponse, dependencies=[Depends(_auth_rate_limit)])
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    raw = AuthService(db).forgot_password(payload)
    db.commit()
    message = "If the email exists, a reset link has been sent."
    if raw and not settings.is_production and not settings.email_enabled:
        message += f" Development reset token: {raw}"
    return MessageResponse(message=message)


@router.post("/reset-password", response_model=MessageResponse, dependencies=[Depends(_auth_rate_limit)])
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    AuthService(db).reset_password(payload)
    db.commit()
    return MessageResponse(message="Password updated. Please sign in.")


@router.post("/activate", response_model=MessageResponse, dependencies=[Depends(_auth_rate_limit)])
def activate(payload: ActivateAccountRequest, db: Session = Depends(get_db)):
    AuthService(db).activate_account(payload)
    db.commit()
    return MessageResponse(message="Account activated. Please sign in.")


@router.post("/change-password", response_model=MessageResponse)
def change_password(payload: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    AuthService(db).change_password(user, payload.current_password, payload.new_password)
    db.commit()
    return MessageResponse(message="Password changed. Other sessions were signed out.")
