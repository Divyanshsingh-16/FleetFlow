import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.context import RequestContext
from app.core.exceptions import ConflictError, UnauthorizedError, ValidationError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    utcnow,
    verify_password,
)
from app.models.tenancy import AuthToken, Company, CompanyMembership, RefreshToken, Role, User
from app.repositories.tenancy import (
    AuthTokenRepository,
    CompanyRepository,
    MembershipRepository,
    PermissionRepository,
    RefreshTokenRepository,
    RoleRepository,
    UserRepository,
)
from app.schemas.auth import (
    ActivateAccountRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    MembershipSummary,
    RegisterCompanyRequest,
    ResetPasswordRequest,
    SwitchCompanyRequest,
    TokenPair,
    UserSummary,
)
from app.services.common import ensure_company_active, hash_new_password, unique_slug, validate_password, utcnow as now
from app.services.email import send_email

PASSWORD_RESET = "password_reset"
ACTIVATION = "activation"


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.companies = CompanyRepository(db)
        self.memberships = MembershipRepository(db)
        self.roles = RoleRepository(db)
        self.permissions = PermissionRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)
        self.auth_tokens = AuthTokenRepository(db)

    # ---------- registration / login ----------
    def register_company(self, data: RegisterCompanyRequest, *, user_agent: str | None = None, ip: str | None = None) -> tuple[User, Company, TokenPair]:
        email = data.email.lower()
        if self.users.get_by_email(email):
            raise ConflictError("An account with this email already exists")
        validate_password(data.password)
        company = Company(
            name=data.company_name,
            slug=unique_slug(self.db, data.company_name, Company),
            currency=data.currency.upper(),
            timezone=data.timezone,
            contact_email=email,
            status="active",
            subscription_plan="trial",
        )
        self.db.add(company)
        self.db.flush()
        user = User(
            email=email,
            hashed_password=hash_password(data.password),
            full_name=data.admin_full_name,
            phone=data.phone,
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()
        membership = CompanyMembership(company_id=company.id, user_id=user.id, status="active", is_owner=True)
        admin_role = self.roles.by_code_any_scope("company_admin")
        if admin_role is None:
            raise ValidationError("System roles are not initialized. Run the database seed.")
        membership.roles.append(admin_role)
        self.db.add(membership)
        self.db.flush()
        pair = self.issue_tokens(user, company.id, user_agent=user_agent, ip=ip)
        return user, company, pair

    def login(self, data: LoginRequest, *, user_agent: str | None = None, ip: str | None = None) -> TokenPair:
        user = self.users.get_by_email(data.email.lower())
        if user is None or not verify_password(data.password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Account is inactive")
        memberships = [m for m in self.memberships.for_user(user.id) if m.status == "active"]
        company_id = None
        if data.company_id is not None:
            membership = next((m for m in memberships if m.company_id == data.company_id), None)
            if membership is None and not user.is_superadmin:
                raise UnauthorizedError("You are not a member of this company")
            company_id = data.company_id
        elif memberships:
            company_id = memberships[0].company_id
        if company_id is not None:
            company = self.companies.get(company_id)
            ensure_company_active(company, is_superadmin=user.is_superadmin)
        user.last_login_at = utcnow()
        pair = self.issue_tokens(user, company_id, user_agent=user_agent, ip=ip)
        return pair

    def issue_tokens(self, user: User, company_id: uuid.UUID | None, *, user_agent: str | None = None, ip: str | None = None) -> TokenPair:
        access = create_access_token(user_id=user.id, company_id=company_id, token_version=user.token_version)
        refresh = generate_opaque_token()
        self.db.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(refresh),
                expires_at=utcnow() + timedelta(days=settings.refresh_token_expire_days),
                user_agent=(user_agent or "")[:400] or None,
                ip_address=ip,
            )
        )
        self.db.flush()
        return TokenPair(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.access_token_expire_minutes * 60,
            company_id=company_id,
        )

    def refresh(self, refresh_token: str, *, user_agent: str | None = None, ip: str | None = None) -> TokenPair:
        token_hash = hash_token(refresh_token)
        stored = self.refresh_tokens.by_hash(token_hash)
        if stored is None:
            raise UnauthorizedError("Invalid refresh token")
        if stored.revoked_at is not None:
            # Reuse of a rotated token: revoke the whole family.
            self.refresh_tokens.revoke_all_for_user(stored.user_id, utcnow())
            self.db.commit()
            raise UnauthorizedError("Refresh token reuse detected. Please sign in again.")
        if stored.expires_at <= utcnow():
            raise UnauthorizedError("Refresh token expired")
        user = self.users.get(stored.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account is inactive")
        memberships = [m for m in self.memberships.for_user(user.id) if m.status == "active"]
        company_id = memberships[0].company_id if memberships else None
        pair = self.issue_tokens(user, company_id, user_agent=user_agent, ip=ip)
        stored.revoked_at = utcnow()
        stored.replaced_by_hash = hash_token(pair.refresh_token)
        self.db.flush()
        return pair

    def logout(self, refresh_token: str | None, user: User) -> None:
        if refresh_token:
            stored = self.refresh_tokens.by_hash(hash_token(refresh_token))
            if stored and stored.user_id == user.id and stored.revoked_at is None:
                stored.revoked_at = utcnow()
        else:
            self.refresh_tokens.revoke_all_for_user(user.id, utcnow())

    def switch_company(self, user: User, data: SwitchCompanyRequest, *, user_agent: str | None = None, ip: str | None = None) -> TokenPair:
        membership = self.memberships.for_user_and_company(user.id, data.company_id)
        if membership is None or membership.status != "active":
            if not user.is_superadmin:
                raise UnauthorizedError("You are not a member of this company")
        company = self.companies.get(data.company_id)
        if company is None:
            raise UnauthorizedError("Company not found")
        ensure_company_active(company, is_superadmin=user.is_superadmin)
        return self.issue_tokens(user, data.company_id, user_agent=user_agent, ip=ip)

    # ---------- profile ----------
    def me(self, ctx: RequestContext) -> MeResponse:
        memberships = []
        for membership in self.memberships.for_user(ctx.user.id):
            if membership.status != "active":
                continue
            memberships.append(
                MembershipSummary(
                    membership_id=membership.id,
                    company=membership.company,
                    roles=sorted(role.code for role in membership.roles),
                    status=membership.status,
                    is_owner=membership.is_owner,
                )
            )
        return MeResponse(
            user=UserSummary.model_validate(ctx.user),
            memberships=memberships,
            active_company_id=ctx.company_id,
            roles=list(ctx.roles),
            permissions=sorted(ctx.permissions) if not ctx.is_superadmin else sorted(self.permissions.all_codes()),
        )

    # ---------- passwords ----------
    def forgot_password(self, data: ForgotPasswordRequest) -> str | None:
        user = self.users.get_by_email(data.email.lower())
        if user is None or not user.is_active:
            return None
        raw = generate_opaque_token()
        self.db.add(
            AuthToken(
                user_id=user.id,
                purpose=PASSWORD_RESET,
                token_hash=hash_token(raw),
                expires_at=utcnow() + timedelta(hours=1),
            )
        )
        send_email(user.email, "Reset your FleetFlow password", f"Use this token to reset your password: {raw}")
        return raw

    def reset_password(self, data: ResetPasswordRequest) -> None:
        validate_password(data.new_password)
        token = self.auth_tokens.by_hash(hash_token(data.token), PASSWORD_RESET)
        if token is None or token.used_at is not None or token.expires_at <= utcnow():
            raise UnauthorizedError("Invalid or expired reset token")
        user = self.users.get(token.user_id)
        if user is None:
            raise UnauthorizedError("Invalid reset token")
        user.hashed_password = hash_password(data.new_password)
        user.token_version += 1
        token.used_at = utcnow()
        self.refresh_tokens.revoke_all_for_user(user.id, utcnow())

    def activate_account(self, data: ActivateAccountRequest) -> None:
        validate_password(data.password)
        token = self.auth_tokens.by_hash(hash_token(data.token), ACTIVATION)
        if token is None or token.used_at is not None or token.expires_at <= utcnow():
            raise UnauthorizedError("Invalid or expired activation token")
        user = self.users.get(token.user_id)
        if user is None:
            raise UnauthorizedError("Invalid activation token")
        user.hashed_password = hash_password(data.password)
        user.is_active = True
        token.used_at = utcnow()

    def change_password(self, user: User, current_password: str, new_password: str) -> None:
        if not verify_password(current_password, user.hashed_password):
            raise UnauthorizedError("Current password is incorrect")
        validate_password(new_password)
        user.hashed_password = hash_password(new_password)
        user.token_version += 1
        self.refresh_tokens.revoke_all_for_user(user.id, utcnow())
