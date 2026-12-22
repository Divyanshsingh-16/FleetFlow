import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.context import RequestContext
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.permissions import ALL_PERMISSION_CODES, PERMISSIONS
from app.core.security import generate_opaque_token, hash_password, hash_token, utcnow
from app.models.tenancy import AuthToken, Company, CompanyMembership, Permission, Role, User
from app.repositories.tenancy import (
    CompanyRepository,
    MembershipRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)
from app.schemas.company import (
    CompanyOut,
    CompanyUpdate,
    InviteResult,
    MembershipOut,
    PermissionOut,
    PlatformCompanyUpdate,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    RoleWithPermissions,
    UserInvite,
    UserUpdate,
)
from app.services.audit import record_audit
from app.services.email import send_email
from app.services.notification import create_notifications

ACTIVATION = "activation"


class CompanyService:
    def __init__(self, db: Session):
        self.db = db
        self.companies = CompanyRepository(db)

    def current(self, ctx: RequestContext) -> Company:
        return ctx.require_company()

    def update(self, ctx: RequestContext, data: CompanyUpdate) -> Company:
        company = ctx.require_company()
        before = {"name": company.name, "timezone": company.timezone, "currency": company.currency}
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(company, field, value)
        record_audit(
            self.db, ctx, action="company.update", entity_type="company", entity_id=company.id,
            before=before, after={"name": company.name, "timezone": company.timezone, "currency": company.currency},
        )
        self.db.commit()
        self.db.refresh(company)
        return company

    # ---------- platform admin ----------
    def platform_list(self, ctx: RequestContext, *, page, page_size, search: str | None):
        from app.core.pagination import PageParams

        repo = CompanyRepository(self.db)
        rows, total = repo.paginate(PageParams(page=page, page_size=page_size), search=search, sort="created_at")
        return rows, total

    def platform_update(self, ctx: RequestContext, company_id: uuid.UUID, data: PlatformCompanyUpdate) -> Company:
        if not ctx.is_superadmin:
            raise ForbiddenError("Platform administrator access required")
        company = self.companies.get(company_id)
        if company is None:
            raise NotFoundError("Company not found")
        before = {"status": company.status, "subscription_plan": company.subscription_plan}
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(company, field, value)
        record_audit(
            self.db, ctx, action="platform.company.update", entity_type="company", entity_id=company.id,
            before=before, after=data.model_dump(exclude_unset=True), company_id=company.id,
        )
        self.db.commit()
        self.db.refresh(company)
        return company


class UserService:
    def __init__(self, db: Session):
        self.db = db
        self.memberships = MembershipRepository(db)
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)

    def list(self, ctx: RequestContext) -> list[CompanyMembership]:
        company = ctx.require_company()
        return self.memberships.list_with_users(self.db, company.id)

    def invite(self, ctx: RequestContext, data: UserInvite) -> InviteResult:
        company = ctx.require_company()
        roles = self.roles.by_codes(company.id, data.role_codes)
        if len(roles) != len(set(data.role_codes)):
            raise ValidationError("One or more role codes are invalid")
        if any(role.code == "super_admin" for role in roles):
            raise ForbiddenError("Cannot assign the platform super admin role")
        email = data.email.lower()
        user = self.users.get_by_email(email)
        created_user = False
        if user is None:
            user = User(
                email=email,
                full_name=data.full_name,
                phone=data.phone,
                hashed_password=hash_password(generate_opaque_token()),
                is_active=False,
            )
            self.db.add(user)
            self.db.flush()
            created_user = True
        existing = self.memberships.for_user_and_company(user.id, company.id)
        if existing is not None:
            raise ConflictError("This user is already a member of the company")
        membership = CompanyMembership(company_id=company.id, user_id=user.id, status="active")
        membership.roles.extend(roles)
        self.db.add(membership)
        activation_token = None
        if created_user:
            raw = generate_opaque_token()
            self.db.add(
                AuthToken(
                    user_id=user.id,
                    purpose=ACTIVATION,
                    token_hash=hash_token(raw),
                    expires_at=utcnow() + timedelta(days=7),
                )
            )
            activation_token = raw
            send_email(email, "You have been invited to FleetFlow", f"Activate your account with this token: {raw}")
        record_audit(
            self.db, ctx, action="user.invite", entity_type="user", entity_id=user.id,
            after={"email": email, "roles": data.role_codes},
        )
        self.db.commit()
        return InviteResult(
            id=user.id,
            activation_token=activation_token if (activation_token and not settings.is_production) else None,
            email_sent=settings.email_enabled,
        )

    def update(self, ctx: RequestContext, user_id: uuid.UUID, data: UserUpdate) -> CompanyMembership:
        company = ctx.require_company()
        membership = self.memberships.for_user_and_company(user_id, company.id)
        if membership is None:
            raise NotFoundError("Membership not found")
        if membership.user_id == ctx.user.id and data.is_active is False:
            raise ValidationError("You cannot deactivate your own account")
        if data.full_name is not None:
            membership.user.full_name = data.full_name
        if data.phone is not None:
            membership.user.phone = data.phone
        if data.is_active is not None:
            membership.user.is_active = data.is_active
            membership.status = "active" if data.is_active else "suspended"
        if data.role_codes is not None:
            if membership.user_id == ctx.user.id and "company_admin" not in data.role_codes:
                other_admins = [
                    m for m in self.memberships.list_with_users(self.db, company.id)
                    if m.id != membership.id and any(r.code == "company_admin" for r in m.roles)
                ]
                if not other_admins:
                    raise ValidationError("The company must keep at least one administrator")
            roles = self.roles.by_codes(company.id, data.role_codes)
            if len(roles) != len(set(data.role_codes)):
                raise ValidationError("One or more role codes are invalid")
            membership.roles = roles
        record_audit(
            self.db, ctx, action="user.update", entity_type="user", entity_id=user_id,
            after=data.model_dump(exclude_unset=True),
        )
        self.db.commit()
        self.db.refresh(membership)
        return membership

    def deactivate(self, ctx: RequestContext, user_id: uuid.UUID) -> None:
        company = ctx.require_company()
        membership = self.memberships.for_user_and_company(user_id, company.id)
        if membership is None:
            raise NotFoundError("Membership not found")
        if user_id == ctx.user.id:
            raise ValidationError("You cannot remove yourself from the company")
        self.db.delete(membership)
        record_audit(self.db, ctx, action="user.remove", entity_type="user", entity_id=user_id)
        self.db.commit()


class RoleService:
    def __init__(self, db: Session):
        self.db = db
        self.roles = RoleRepository(db)
        self.permissions = PermissionRepository(db)

    def list(self, ctx: RequestContext) -> list[Role]:
        company = ctx.require_company()
        return self.roles.available_for_company(company.id)

    def permissions_catalog(self) -> list[PermissionOut]:
        return [PermissionOut(id=uuid.uuid5(uuid.NAMESPACE_URL, p.code), code=p.code, description=p.description) for p in PERMISSIONS]

    def create(self, ctx: RequestContext, data: RoleCreate) -> Role:
        company = ctx.require_company()
        if self.roles.get_by_code(data.code, company.id):
            raise ConflictError("A role with this code already exists")
        permission_rows = self.permissions.by_codes(data.permission_codes)
        if len(permission_rows) != len(set(data.permission_codes)):
            raise ValidationError("One or more permission codes are invalid")
        role = Role(
            company_id=company.id,
            code=data.code,
            name=data.name,
            description=data.description,
            is_system=False,
        )
        role.permissions.extend(permission_rows)
        self.db.add(role)
        record_audit(self.db, ctx, action="role.create", entity_type="role", entity_id=role.id, after=data.model_dump())
        self.db.commit()
        self.db.refresh(role)
        return role

    def update(self, ctx: RequestContext, role_id: uuid.UUID, data: RoleUpdate) -> Role:
        company = ctx.require_company()
        role = self.roles.get(role_id)
        if role is None or role.company_id != company.id:
            raise NotFoundError("Role not found")
        if role.is_system:
            raise ForbiddenError("System roles cannot be modified")
        if data.name is not None:
            role.name = data.name
        if data.description is not None:
            role.description = data.description
        if data.permission_codes is not None:
            permission_rows = self.permissions.by_codes(data.permission_codes)
            if len(permission_rows) != len(set(data.permission_codes)):
                raise ValidationError("One or more permission codes are invalid")
            role.permissions = permission_rows
        record_audit(self.db, ctx, action="role.update", entity_type="role", entity_id=role.id, after=data.model_dump(exclude_unset=True))
        self.db.commit()
        self.db.refresh(role)
        return role

    def delete(self, ctx: RequestContext, role_id: uuid.UUID) -> None:
        company = ctx.require_company()
        role = self.roles.get(role_id)
        if role is None or role.company_id != company.id:
            raise NotFoundError("Role not found")
        if role.is_system:
            raise ForbiddenError("System roles cannot be deleted")
        self.db.delete(role)
        record_audit(self.db, ctx, action="role.delete", entity_type="role", entity_id=role_id)
        self.db.commit()
