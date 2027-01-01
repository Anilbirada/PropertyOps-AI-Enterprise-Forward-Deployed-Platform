"""phase5_langgraph_agents_memory_checkpoints_usage

Revision ID: f2a8d4c19b77
Revises: c7e2b9104a55
Create Date: 2027-01-01 07:55:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f2a8d4c19b77"
down_revision: Union[str, None] = "c7e2b9104a55"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PHASE5_RLS_TABLES = [
    "agent_execution_steps",
    "agent_tool_calls",
    "agent_checkpoints",
    "conversation_memory",
    "llm_usage_records",
]


def upgrade() -> None:
    # 1. Extend ai_agents with provider/config/permissions metadata
    op.add_column("ai_agents", sa.Column("provider", sa.String(60), nullable=False, server_default="local_enterprise"))
    op.add_column("ai_agents", sa.Column("responsibilities", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("ai_agents", sa.Column("required_permissions", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("ai_agents", sa.Column("temperature", sa.Float(), nullable=False, server_default="0.1"))
    op.add_column("ai_agents", sa.Column("max_tokens", sa.Integer(), nullable=False, server_default="1024"))
    op.add_column("ai_agents", sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="20"))

    # 2. Extend agent_executions with telemetry, thread_id, category, error, and token/cost columns
    op.add_column("agent_executions", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("agent_executions", sa.Column("thread_id", sa.String(100), nullable=False, server_default=""))
    op.add_column("agent_executions", sa.Column("selected_agent_slug", sa.String(80), nullable=False, server_default=""))
    op.add_column("agent_executions", sa.Column("request_category", sa.String(80), nullable=False, server_default="general"))
    op.add_column("agent_executions", sa.Column("error_message", sa.Text(), nullable=False, server_default=""))
    op.add_column("agent_executions", sa.Column("provider", sa.String(60), nullable=False, server_default="local_enterprise"))
    op.add_column("agent_executions", sa.Column("model", sa.String(100), nullable=False, server_default="propertyops-grounded-v1"))
    op.add_column("agent_executions", sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("agent_executions", sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("agent_executions", sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("agent_executions", sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0.0"))
    op.create_index("ix_agent_executions_thread_id", "agent_executions", ["thread_id"])

    # 3. Create normalized Phase 5 runtime tables
    op.create_table(
        "agent_execution_steps",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("node_name", sa.String(120), nullable=False),
        sa.Column("agent_slug", sa.String(80), nullable=False, server_default=""),
        sa.Column("status", sa.String(40), nullable=False, server_default="completed"),
        sa.Column("input_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("output_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_steps_org_exec", "agent_execution_steps", ["organization_id", "execution_id"])

    op.create_table(
        "agent_tool_calls",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_slug", sa.String(80), nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=False),
        sa.Column("permission_checked", sa.String(80), nullable=False, server_default=""),
        sa.Column("input_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("output_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(40), nullable=False, server_default="success"),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_tools_org_exec", "agent_tool_calls", ["organization_id", "execution_id"])

    op.create_table(
        "agent_checkpoints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=True),
        sa.Column("thread_id", sa.String(100), nullable=False),
        sa.Column("checkpoint_id", sa.String(100), nullable=False, unique=True),
        sa.Column("node_name", sa.String(120), nullable=False),
        sa.Column("state_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_ckpt_org_thread", "agent_checkpoints", ["organization_id", "thread_id"])

    op.create_table(
        "conversation_memory",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("thread_id", sa.String(100), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("recent_turns_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("retention_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conv_mem_org_user_thread", "conversation_memory", ["organization_id", "user_id", "thread_id"])

    op.create_table(
        "llm_usage_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("execution_id", sa.Integer(), sa.ForeignKey("agent_executions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(60), nullable=False, server_default="local_enterprise"),
        sa.Column("model", sa.String(100), nullable=False, server_default="propertyops-grounded-v1"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(40), nullable=False, server_default="success"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_llm_usage_org_created", "llm_usage_records", ["organization_id", "created_at"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in PHASE5_RLS_TABLES:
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
        for tbl in PHASE5_RLS_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")
    for tbl in reversed(PHASE5_RLS_TABLES):
        op.drop_table(tbl)
    op.drop_index("ix_agent_executions_thread_id", table_name="agent_executions")
    for col in ("estimated_cost_usd", "total_tokens", "completion_tokens", "prompt_tokens", "model", "provider", "error_message", "request_category", "selected_agent_slug", "thread_id", "user_id"):
        op.drop_column("agent_executions", col)
    for col in ("timeout_seconds", "max_tokens", "temperature", "required_permissions", "responsibilities", "provider"):
        op.drop_column("ai_agents", col)
