"""enable row level security on tenant-owned tables

Revision ID: 0003_row_level_security
Revises: 0002_seed_rbac
Create Date: 2026-12-22

RLS is defense-in-depth: the application always filters by company_id. The
policy reads the transaction-local `app.current_tenant` setting which the API
sets from the authenticated membership. Table owners bypass RLS unless FORCE is
enabled, so production deployments should connect with a non-owner app role
(see docs/security.md).
"""
from alembic import op

revision = "0003_row_level_security"
down_revision = "0002_seed_rbac"
branch_labels = None
depends_on = None

TENANT_TABLES = [
    "vehicles",
    "vehicle_documents",
    "drivers",
    "driver_documents",
    "customers",
    "shipments",
    "trips",
    "gps_devices",
    "gps_locations",
    "geofences",
    "geofence_events",
    "maintenance_records",
    "maintenance_vendors",
    "fuel_records",
    "expenses",
    "delivery_proofs",
    "notifications",
    "notification_preferences",
    "audit_logs",
    "company_memberships",
]


def upgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (
                company_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
            )
            WITH CHECK (
                company_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
            )
            """
        )


def downgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
