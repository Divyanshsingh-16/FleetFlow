"""seed permissions and system roles

Revision ID: 0002_seed_rbac
Revises: 3f40e9810e55
Create Date: 2026-12-22

"""
import uuid

from alembic import op
import sqlalchemy as sa

from app.core.permissions import PERMISSIONS, ROLE_DEFINITIONS

revision = "0002_seed_rbac"
down_revision = "3f40e9810e55"
branch_labels = None
depends_on = None

NS = uuid.UUID("6d1f4b7a-3c1e-5b8e-9f0a-2d7c6e5b4a39")


def _uuid(kind: str, code: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"{kind}:{code}")


def upgrade() -> None:
    conn = op.get_bind()
    permission_table = sa.table(
        "permissions",
        sa.column("id", sa.Uuid),
        sa.column("code", sa.String),
        sa.column("description", sa.Text),
    )
    role_table = sa.table(
        "roles",
        sa.column("id", sa.Uuid),
        sa.column("company_id", sa.Uuid),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("is_system", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    mapping_table = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Uuid),
        sa.column("permission_id", sa.Uuid),
    )
    now = sa.func.now()
    for perm in PERMISSIONS:
        if conn.execute(sa.text("SELECT 1 FROM permissions WHERE code = :code"), {"code": perm.code}).first():
            continue
        conn.execute(permission_table.insert().values(id=_uuid("permission", perm.code), code=perm.code, description=perm.description))
    for code, definition in ROLE_DEFINITIONS.items():
        existing = conn.execute(sa.text("SELECT id FROM roles WHERE code = :code AND company_id IS NULL"), {"code": code}).first()
        role_id = existing[0] if existing else _uuid("role", code)
        if not existing:
            conn.execute(role_table.insert().values(
                id=role_id, company_id=None, code=code, name=definition["name"],
                description=definition["description"], is_system=True, created_at=now, updated_at=now,
            ))
        for perm_code in definition["permissions"]:
            perm_id = conn.execute(sa.text("SELECT id FROM permissions WHERE code = :code"), {"code": perm_code}).scalar_one()
            exists = conn.execute(
                sa.text("SELECT 1 FROM role_permissions WHERE role_id = :r AND permission_id = :p"),
                {"r": role_id, "p": perm_id},
            ).first()
            if not exists:
                conn.execute(mapping_table.insert().values(role_id=role_id, permission_id=perm_id))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE company_id IS NULL AND is_system = true)"))
    conn.execute(sa.text("DELETE FROM roles WHERE company_id IS NULL AND is_system = true"))
    conn.execute(sa.text("DELETE FROM permissions"))
