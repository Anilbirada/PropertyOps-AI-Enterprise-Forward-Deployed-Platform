"""phase8_observability_evaluation

Revision ID: d5e7a9b3c218
Revises: c9d4e8a2b105
Create Date: 2027-01-01 08:45:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "d5e7a9b3c218"
down_revision = "c9d4e8a2b105"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "ai_evaluation_datasets" not in existing:
        op.create_table(
            "ai_evaluation_datasets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("slug", sa.String(80), nullable=False),
            sa.Column("name", sa.String(180), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("cases_json", sa.JSON(), nullable=False),
            sa.Column("created_by", sa.String(150), nullable=False, server_default="System"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "slug", name="uq_eval_dataset_org_slug"),
        )

    if "ai_evaluation_runs" not in existing:
        op.create_table(
            "ai_evaluation_runs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("ai_evaluation_datasets.id", ondelete="SET NULL"), nullable=True),
            sa.Column("run_type", sa.String(40), nullable=False, server_default="rag"),
            sa.Column("status", sa.String(40), nullable=False, server_default="completed"),
            sa.Column("total_cases", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("passed_cases", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("avg_context_precision", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_context_recall", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_citation_accuracy", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_groundedness", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_relevance", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_latency_ms", sa.Float(), nullable=False, server_default="0"),
            sa.Column("report_json", sa.JSON(), nullable=False),
            sa.Column("triggered_by", sa.String(150), nullable=False, server_default="System"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "ai_evaluation_results" not in existing:
        op.create_table(
            "ai_evaluation_results",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("ai_evaluation_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("case_key", sa.String(80), nullable=False),
            sa.Column("category", sa.String(60), nullable=False, server_default="standard"),
            sa.Column("question", sa.Text(), nullable=False),
            sa.Column("expected_docs", sa.JSON(), nullable=False),
            sa.Column("retrieved_docs", sa.JSON(), nullable=False),
            sa.Column("answer_excerpt", sa.Text(), nullable=False, server_default=""),
            sa.Column("context_precision", sa.Float(), nullable=False, server_default="0"),
            sa.Column("context_recall", sa.Float(), nullable=False, server_default="0"),
            sa.Column("citation_accuracy", sa.Float(), nullable=False, server_default="0"),
            sa.Column("groundedness", sa.Float(), nullable=False, server_default="0"),
            sa.Column("relevance", sa.Float(), nullable=False, server_default="0"),
            sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "ai_human_feedback" not in existing:
        op.create_table(
            "ai_human_feedback",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("user_name", sa.String(150), nullable=False, server_default="User"),
            sa.Column("trace_id", sa.String(120), nullable=False, server_default=""),
            sa.Column("conversation_id", sa.Integer(), nullable=True),
            sa.Column("agent_execution_id", sa.Integer(), nullable=True),
            sa.Column("rating", sa.String(40), nullable=False),
            sa.Column("comment", sa.Text(), nullable=False, server_default=""),
            sa.Column("authorized_for_training", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "ai_cost_pricing_configs" not in existing:
        op.create_table(
            "ai_cost_pricing_configs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("provider", sa.String(60), nullable=False),
            sa.Column("model_name", sa.String(120), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("input_cost_per_1k_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("output_cost_per_1k_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("embedding_cost_per_1k_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("is_estimated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("monthly_warning_usd", sa.Float(), nullable=False, server_default="250"),
            sa.Column("monthly_budget_usd", sa.Float(), nullable=False, server_default="500"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "provider", "model_name", "version", name="uq_pricing_org_model_ver"),
        )

    if "application_alerts" not in existing:
        op.create_table(
            "application_alerts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("fingerprint", sa.String(160), nullable=False),
            sa.Column("severity", sa.String(30), nullable=False, server_default="warning"),
            sa.Column("category", sa.String(80), nullable=False),
            sa.Column("service", sa.String(80), nullable=False, server_default="backend-api"),
            sa.Column("trace_id", sa.String(120), nullable=False, server_default=""),
            sa.Column("title", sa.String(220), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("acknowledged_by", sa.String(150), nullable=False, server_default=""),
            sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resolution_notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "incident_records" not in existing:
        op.create_table(
            "incident_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("alert_id", sa.Integer(), sa.ForeignKey("application_alerts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(220), nullable=False),
            sa.Column("severity", sa.String(30), nullable=False, server_default="high"),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("root_cause", sa.Text(), nullable=False, server_default=""),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "monitoring_traces" not in existing:
        op.create_table(
            "monitoring_traces",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("trace_id", sa.String(120), nullable=False),
            sa.Column("parent_span_id", sa.String(120), nullable=False, server_default=""),
            sa.Column("span_type", sa.String(40), nullable=False),
            sa.Column("service", sa.String(80), nullable=False, server_default="propertyops-backend"),
            sa.Column("name", sa.String(180), nullable=False),
            sa.Column("agent_slug", sa.String(80), nullable=False, server_default=""),
            sa.Column("provider", sa.String(60), nullable=False, server_default=""),
            sa.Column("model_name", sa.String(120), nullable=False, server_default=""),
            sa.Column("prompt_version", sa.String(40), nullable=False, server_default="v1"),
            sa.Column("status", sa.String(30), nullable=False, server_default="ok"),
            sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("masked_metadata", sa.JSON(), nullable=False),
            sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if bind.dialect.name == "postgresql":
        for tbl in (
            "ai_evaluation_datasets",
            "ai_evaluation_runs",
            "ai_evaluation_results",
            "ai_human_feedback",
            "ai_cost_pricing_configs",
            "application_alerts",
            "incident_records",
            "monitoring_traces",
        ):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"CREATE POLICY {tbl}_tenant_isolation ON {tbl} "
                f"USING (organization_id::text = current_setting('app.current_org_id', true));"
            )


def downgrade() -> None:
    for tbl in (
        "monitoring_traces",
        "incident_records",
        "application_alerts",
        "ai_cost_pricing_configs",
        "ai_human_feedback",
        "ai_evaluation_results",
        "ai_evaluation_runs",
        "ai_evaluation_datasets",
    ):
        op.drop_table(tbl)
