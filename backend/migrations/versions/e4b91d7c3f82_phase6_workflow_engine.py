"""phase6_workflow_automation_engine

Revision ID: e4b91d7c3f82
Revises: f2a8d4c19b77
Create Date: 2027-01-01 08:20:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e4b91d7c3f82"
down_revision: Union[str, None] = "f2a8d4c19b77"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PHASE6_RLS_TABLES = [
    "workflow_versions",
    "workflow_nodes",
    "workflow_edges",
    "workflow_triggers",
    "workflow_execution_steps",
    "workflow_schedules",
    "workflow_events",
    "workflow_execution_logs",
]


def upgrade() -> None:
    # 1. Extend workflows
    op.add_column("workflows", sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("workflows", sa.Column("category", sa.String(80), nullable=False, server_default="Operations"))
    op.add_column("workflows", sa.Column("is_template", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("workflows", sa.Column("trigger_config", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("workflows", sa.Column("graph_json", sa.JSON(), nullable=False, server_default="{}"))

    # 2. Extend workflow_executions
    op.add_column("workflow_executions", sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("workflow_executions", sa.Column("trigger_type", sa.String(80), nullable=False, server_default="manual"))
    op.add_column("workflow_executions", sa.Column("event_key", sa.String(120), nullable=False, server_default=""))
    op.add_column("workflow_executions", sa.Column("idempotency_key", sa.String(120), nullable=False, server_default=""))
    op.add_column("workflow_executions", sa.Column("current_node_id", sa.String(80), nullable=False, server_default=""))
    op.add_column("workflow_executions", sa.Column("input_json", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("workflow_executions", sa.Column("output_json", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("workflow_executions", sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("workflow_executions", sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("workflow_executions", sa.Column("is_cancelled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("workflow_executions", sa.Column("error_message", sa.Text(), nullable=False, server_default=""))
    op.add_column("workflow_executions", sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_wf_exec_idempotency_key", "workflow_executions", ["idempotency_key"])

    # 3. Create normalized workflow engine tables
    op.create_table(
        "workflow_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("graph_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("trigger_config", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("change_notes", sa.String(300), nullable=False, server_default="Initial version"),
        sa.Column("created_by", sa.String(150), nullable=False, server_default="System"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workflow_id", "version_number", name="uq_workflow_version"),
    )
    op.create_index("ix_wf_versions_org_wf", "workflow_versions", ["organization_id", "workflow_id"])

    op.create_table(
        "workflow_nodes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("node_key", sa.String(80), nullable=False),
        sa.Column("node_type", sa.String(60), nullable=False),
        sa.Column("label", sa.String(150), nullable=False, server_default=""),
        sa.Column("config_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("position_x", sa.Float(), nullable=False, server_default="0"),
        sa.Column("position_y", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_nodes_org_wf", "workflow_nodes", ["organization_id", "workflow_id"])

    op.create_table(
        "workflow_edges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source_node_key", sa.String(80), nullable=False),
        sa.Column("target_node_key", sa.String(80), nullable=False),
        sa.Column("condition_label", sa.String(60), nullable=False, server_default="default"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_edges_org_wf", "workflow_edges", ["organization_id", "workflow_id"])

    op.create_table(
        "workflow_triggers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trigger_type", sa.String(80), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_triggers_org_type", "workflow_triggers", ["organization_id", "trigger_type"])

    op.create_table(
        "workflow_execution_steps",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("node_key", sa.String(80), nullable=False),
        sa.Column("node_type", sa.String(60), nullable=False),
        sa.Column("status", sa.String(40), nullable=False, server_default="completed"),
        sa.Column("input_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("output_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_attempt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("agent_execution_id", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_steps_org_exec", "workflow_execution_steps", ["organization_id", "execution_id"])

    op.create_table(
        "workflow_schedules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cron_expression", sa.String(80), nullable=False, server_default="0 9 * * *"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_sched_org_active", "workflow_schedules", ["organization_id", "is_active"])

    op.create_table(
        "workflow_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_id", sa.Integer(), sa.ForeignKey("workflows.id", ondelete="CASCADE"), nullable=True),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_key", sa.String(120), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(40), nullable=False, server_default="processed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "event_key", name="uq_wf_event_org_key"),
    )
    op.create_index("ix_wf_events_org_type", "workflow_events", ["organization_id", "event_type"])

    op.create_table(
        "workflow_execution_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.String(20), nullable=False, server_default="INFO"),
        sa.Column("node_key", sa.String(80), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wf_logs_org_exec", "workflow_execution_logs", ["organization_id", "execution_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in PHASE6_RLS_TABLES:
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
        for tbl in PHASE6_RLS_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")
    for tbl in reversed(PHASE6_RLS_TABLES):
        op.drop_table(tbl)
    op.drop_index("ix_wf_exec_idempotency_key", table_name="workflow_executions")
    for col in ("scheduled_for", "error_message", "is_cancelled", "retry_count", "duration_ms", "output_json", "input_json", "current_node_id", "idempotency_key", "event_key", "trigger_type", "version_number"):
        op.drop_column("workflow_executions", col)
    for col in ("graph_json", "trigger_config", "is_template", "category", "current_version"):
        op.drop_column("workflows", col)
