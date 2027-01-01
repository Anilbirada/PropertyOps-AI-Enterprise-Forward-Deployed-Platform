"""phase3_auth_rbac_sessions_and_rls

Revision ID: a9f3c2d81e40
Revises: 010ed0710345
Create Date: 2027-01-01 00:20:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a9f3c2d81e40"
down_revision: Union[str, None] = "010ed0710345"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_RLS_TABLES = [
    "customers",
    "properties",
    "property_documents",
    "maintenance_tickets",
    "knowledge_documents",
    "document_chunks",
    "ai_conversations",
    "ai_agents",
    "agent_executions",
    "workflows",
    "workflow_executions",
    "approval_requests",
    "integrations",
    "notifications",
    "audit_logs",
    "user_sessions",
]


def upgrade() -> None:
    # 1. Users brute-force lockout columns
    op.add_column("users", sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    # 2. Maintenance tickets ownership column for customer-level IDOR protection
    op.add_column("maintenance_tickets", sa.Column("created_by_user_id", sa.Integer(), nullable=True))
    op.create_index("ix_maintenance_tickets_created_by_user_id", "maintenance_tickets", ["created_by_user_id"])

    # 3. Organization-specific RBAC permission overrides
    op.create_table(
        "organization_role_permissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permission_id", sa.Integer(), sa.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "role_id", "permission_id", name="uq_org_role_perm"),
    )
    op.create_index("ix_org_role_perms_org_id", "organization_role_permissions", ["organization_id"])

    # 4. Active user sessions
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.String(64), nullable=False, unique=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("refresh_jti", sa.String(120), nullable=False),
        sa.Column("ip_address", sa.String(60), nullable=False, server_default="127.0.0.1"),
        sa.Column("user_agent", sa.String(300), nullable=False, server_default=""),
        sa.Column("is_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_sessions_session_id", "user_sessions", ["session_id"], unique=True)
    op.create_index("ix_sessions_org_user", "user_sessions", ["organization_id", "user_id"])

    # 5. Login history
    op.create_table(
        "login_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("email", sa.String(200), nullable=False),
        sa.Column("ip_address", sa.String(60), nullable=False, server_default="127.0.0.1"),
        sa.Column("user_agent", sa.String(300), nullable=False, server_default=""),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("failure_reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_login_history_email", "login_history", ["email"])
    op.create_index("ix_login_history_org_user", "login_history", ["organization_id", "user_id"])

    # 6. PostgreSQL Row-Level Security (RLS) policies (applied when running on PostgreSQL)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in TENANT_RLS_TABLES:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                CREATE POLICY tenant_isolation_{tbl} ON {tbl}
                USING (
                    current_setting('app.current_organization_id', true) IS NULL
                    OR organization_id = current_setting('app.current_organization_id', true)::int
                );
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in TENANT_RLS_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("login_history")
    op.drop_table("user_sessions")
    op.drop_table("organization_role_permissions")
    op.drop_index("ix_maintenance_tickets_created_by_user_id", table_name="maintenance_tickets")
    op.drop_column("maintenance_tickets", "created_by_user_id")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
