"""phase7_approvals_integrations

Revision ID: c9d4e8a2b105
Revises: e4b91d7c3f82
Create Date: 2027-01-01 08:40:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "c9d4e8a2b105"
down_revision = "e4b91d7c3f82"
branch_labels = None
depends_on = None


def _add_column_if_missing(table_name: str, column: sa.Column) -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = {c["name"] for c in insp.get_columns(table_name)}
    if column.name not in existing:
        op.add_column(table_name, column)


def upgrade() -> None:
    # Extend approval_requests
    _add_column_if_missing("approval_requests", sa.Column("requested_by_user_id", sa.Integer(), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("assigned_approver_id", sa.Integer(), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("risk_level", sa.String(30), nullable=False, server_default="medium"))
    _add_column_if_missing("approval_requests", sa.Column("proposed_action", sa.JSON(), nullable=False, server_default="{}"))
    _add_column_if_missing("approval_requests", sa.Column("ai_explanation", sa.Text(), nullable=False, server_default=""))
    _add_column_if_missing("approval_requests", sa.Column("supporting_documents", sa.JSON(), nullable=False, server_default="[]"))
    _add_column_if_missing("approval_requests", sa.Column("business_impact", sa.Text(), nullable=False, server_default=""))
    _add_column_if_missing("approval_requests", sa.Column("workflow_execution_id", sa.Integer(), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("escalated_to", sa.String(150), nullable=False, server_default=""))
    _add_column_if_missing("approval_requests", sa.Column("execution_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    _add_column_if_missing("approval_requests", sa.Column("external_operation_id", sa.String(150), nullable=False, server_default=""))

    # Extend integrations
    _add_column_if_missing("integrations", sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"))
    _add_column_if_missing("integrations", sa.Column("auth_type", sa.String(40), nullable=False, server_default="api_key"))
    _add_column_if_missing("integrations", sa.Column("auth_status", sa.String(40), nullable=False, server_default="unconfigured"))
    _add_column_if_missing("integrations", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    _add_column_if_missing("integrations", sa.Column("last_error", sa.Text(), nullable=False, server_default=""))
    _add_column_if_missing("integrations", sa.Column("capabilities", sa.JSON(), nullable=False, server_default="[]"))
    _add_column_if_missing("integrations", sa.Column("permissions_scope", sa.JSON(), nullable=False, server_default="[]"))

    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    if "approval_policies" not in existing_tables:
        op.create_table(
            "approval_policies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("category", sa.String(80), nullable=False),
            sa.Column("display_name", sa.String(150), nullable=False),
            sa.Column("default_risk_level", sa.String(30), nullable=False, server_default="medium"),
            sa.Column("allowed_roles", sa.JSON(), nullable=False),
            sa.Column("prevent_self_approval", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("require_confirmation", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("expiry_hours", sa.Integer(), nullable=False, server_default="48"),
            sa.Column("escalation_role", sa.String(80), nullable=False, server_default="org_admin"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "category", name="uq_approval_policy_org_cat"),
        )

    if "approval_assignments" not in existing_tables:
        op.create_table(
            "approval_assignments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("approval_request_id", sa.Integer(), sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
            sa.Column("assignee_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("assignee_role", sa.String(80), nullable=False, server_default="org_admin"),
            sa.Column("status", sa.String(40), nullable=False, server_default="assigned"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "approval_comments" not in existing_tables:
        op.create_table(
            "approval_comments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("approval_request_id", sa.Integer(), sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
            sa.Column("author_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("author_name", sa.String(150), nullable=False),
            sa.Column("comment_type", sa.String(40), nullable=False, server_default="comment"),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "approval_history" not in existing_tables:
        op.create_table(
            "approval_history",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("approval_request_id", sa.Integer(), sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("actor_name", sa.String(150), nullable=False),
            sa.Column("actor_role", sa.String(60), nullable=False, server_default="org_admin"),
            sa.Column("action", sa.String(60), nullable=False),
            sa.Column("details", sa.Text(), nullable=False, server_default=""),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "approval_delegations" not in existing_tables:
        op.create_table(
            "approval_delegations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("delegator_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("delegate_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("category", sa.String(80), nullable=False, server_default="all"),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "integration_credentials" not in existing_tables:
        op.create_table(
            "integration_credentials",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("integration_id", sa.Integer(), sa.ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("key_name", sa.String(80), nullable=False),
            sa.Column("encrypted_value", sa.Text(), nullable=False),
            sa.Column("masked_preview", sa.String(40), nullable=False, server_default="****"),
            sa.Column("key_version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_by", sa.String(150), nullable=False, server_default="System"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "integration_id", "key_name", name="uq_integ_cred_org_key"),
        )

    if "integration_executions" not in existing_tables:
        op.create_table(
            "integration_executions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("integration_id", sa.Integer(), sa.ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("approval_id", sa.Integer(), sa.ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True),
            sa.Column("workflow_execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("operation", sa.String(100), nullable=False),
            sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"),
            sa.Column("idempotency_key", sa.String(120), nullable=False, server_default=""),
            sa.Column("status", sa.String(40), nullable=False, server_default="completed"),
            sa.Column("request_payload", sa.JSON(), nullable=False),
            sa.Column("response_payload", sa.JSON(), nullable=False),
            sa.Column("external_ref_id", sa.String(150), nullable=False, server_default=""),
            sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "webhook_events" not in existing_tables:
        op.create_table(
            "webhook_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("provider", sa.String(60), nullable=False),
            sa.Column("event_id", sa.String(150), nullable=False),
            sa.Column("event_type", sa.String(100), nullable=False, server_default="event"),
            sa.Column("signature_valid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("payload_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(40), nullable=False, server_default="processed"),
            sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("provider", "event_id", name="uq_webhook_provider_event_id"),
        )

    if "external_operation_records" not in existing_tables:
        op.create_table(
            "external_operation_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("approval_id", sa.Integer(), sa.ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True),
            sa.Column("workflow_execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("integration_id", sa.Integer(), sa.ForeignKey("integrations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("operation", sa.String(100), nullable=False),
            sa.Column("idempotency_key", sa.String(120), nullable=False),
            sa.Column("external_ref_id", sa.String(150), nullable=False, server_default=""),
            sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"),
            sa.Column("status", sa.String(40), nullable=False, server_default="completed"),
            sa.Column("response_summary", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_ext_op_org_idemp"),
        )

    # PostgreSQL RLS Policies for all 9 new tenant-scoped tables
    if bind.dialect.name == "postgresql":
        for tbl in (
            "approval_policies",
            "approval_assignments",
            "approval_comments",
            "approval_history",
            "approval_delegations",
            "integration_credentials",
            "integration_executions",
            "webhook_events",
            "external_operation_records",
        ):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"CREATE POLICY {tbl}_tenant_isolation ON {tbl} "
                f"USING (organization_id::text = current_setting('app.current_org_id', true));"
            )


def downgrade() -> None:
    for tbl in (
        "external_operation_records",
        "webhook_events",
        "integration_executions",
        "integration_credentials",
        "approval_delegations",
        "approval_history",
        "approval_comments",
        "approval_assignments",
        "approval_policies",
    ):
        op.drop_table(tbl)
