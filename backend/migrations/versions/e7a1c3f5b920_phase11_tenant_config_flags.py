"""phase11_tenant_config_flags

Revision ID: e7a1c3f5b920
Revises: d5e7a9b3c218
Create Date: 2027-01-01 12:35:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "e7a1c3f5b920"
down_revision = "d5e7a9b3c218"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "tenant_configurations" not in existing:
        op.create_table(
            "tenant_configurations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("brand_primary_color", sa.String(20), nullable=False, server_default="#2563eb"),
            sa.Column("brand_display_name", sa.String(150), nullable=False, server_default=""),
            sa.Column("terminology_json", sa.JSON(), nullable=False),
            sa.Column("dashboard_preferences_json", sa.JSON(), nullable=False),
            sa.Column("notification_preferences_json", sa.JSON(), nullable=False),
            sa.Column("llm_provider", sa.String(60), nullable=False, server_default="local_enterprise"),
            sa.Column("llm_model", sa.String(120), nullable=False, server_default="propertyops-enterprise-v1"),
            sa.Column("embedding_model", sa.String(120), nullable=False, server_default="propertyops-dense-v1"),
            sa.Column("rag_top_k", sa.Integer(), nullable=False, server_default="4"),
            sa.Column("rag_min_score", sa.String(20), nullable=False, server_default="0.25"),
            sa.Column("prompt_version", sa.String(40), nullable=False, server_default="v1"),
            sa.Column("custom_agent_instructions", sa.Text(), nullable=False, server_default=""),
            sa.Column("enabled_agents_json", sa.JSON(), nullable=False),
            sa.Column("eval_pass_threshold", sa.String(20), nullable=False, server_default="0.75"),
            sa.Column("monthly_token_budget", sa.Integer(), nullable=False, server_default="500000"),
            sa.Column("monthly_ai_request_limit", sa.Integer(), nullable=False, server_default="10000"),
            sa.Column("max_documents", sa.Integer(), nullable=False, server_default="500"),
            sa.Column("config_version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "feature_flags" not in existing:
        op.create_table(
            "feature_flags",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("flag_key", sa.String(80), nullable=False),
            sa.Column("display_name", sa.String(150), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("rollout_pct", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("history_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "flag_key", name="uq_feature_flag_org_key"),
        )

    if "support_operation_records" not in existing:
        op.create_table(
            "support_operation_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(220), nullable=False),
            sa.Column("classification", sa.String(60), nullable=False, server_default="technical_issue"),
            sa.Column("priority", sa.String(30), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("investigation_notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("resolution_summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("customer_update", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_by", sa.String(150), nullable=False, server_default="System"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if bind.dialect.name == "postgresql":
        for tbl in ("tenant_configurations", "feature_flags", "support_operation_records"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"CREATE POLICY {tbl}_tenant_isolation ON {tbl} "
                f"USING (organization_id::text = current_setting('app.current_org_id', true));"
            )


def downgrade() -> None:
    for tbl in ("support_operation_records", "feature_flags", "tenant_configurations"):
        op.drop_table(tbl)
