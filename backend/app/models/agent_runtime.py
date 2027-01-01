from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)

from ..database.base import Base, TimestampMixin


class AgentExecutionStep(Base, TimestampMixin):
    __tablename__ = "agent_execution_steps"
    __table_args__ = (
        Index("ix_agent_steps_org_exec", "organization_id", "execution_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id = Column(Integer, ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    step_order = Column(Integer, default=1, nullable=False)
    node_name = Column(String(120), nullable=False)
    agent_slug = Column(String(80), default="", nullable=False)
    status = Column(String(40), default="completed", nullable=False)
    input_summary = Column(Text, default="", nullable=False)
    output_summary = Column(Text, default="", nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, default="", nullable=False)


class AgentToolCall(Base, TimestampMixin):
    __tablename__ = "agent_tool_calls"
    __table_args__ = (
        Index("ix_agent_tools_org_exec", "organization_id", "execution_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id = Column(Integer, ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_slug = Column(String(80), nullable=False)
    tool_name = Column(String(100), nullable=False, index=True)
    permission_checked = Column(String(80), default="", nullable=False)
    input_json = Column(JSON, default=dict, nullable=False)
    output_json = Column(JSON, default=dict, nullable=False)
    status = Column(String(40), default="success", nullable=False)  # success, denied, timeout, error
    duration_ms = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, default="", nullable=False)


class AgentCheckpoint(Base, TimestampMixin):
    __tablename__ = "agent_checkpoints"
    __table_args__ = (
        Index("ix_agent_ckpt_org_thread", "organization_id", "thread_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id = Column(Integer, ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=True, index=True)
    thread_id = Column(String(100), nullable=False, index=True)
    checkpoint_id = Column(String(100), unique=True, nullable=False)
    node_name = Column(String(120), nullable=False)
    state_json = Column(JSON, default=dict, nullable=False)


class ConversationMemory(Base, TimestampMixin):
    __tablename__ = "conversation_memory"
    __table_args__ = (
        Index("ix_conv_mem_org_user_thread", "organization_id", "user_id", "thread_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    thread_id = Column(String(100), nullable=False, index=True)
    summary = Column(Text, default="", nullable=False)
    recent_turns_json = Column(JSON, default=list, nullable=False)
    retention_days = Column(Integer, default=30, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)


class LLMUsageRecord(Base, TimestampMixin):
    __tablename__ = "llm_usage_records"
    __table_args__ = (
        Index("ix_llm_usage_org_created", "organization_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    execution_id = Column(Integer, ForeignKey("agent_executions.id", ondelete="SET NULL"), nullable=True, index=True)
    provider = Column(String(60), default="local_enterprise", nullable=False)
    model = Column(String(100), default="propertyops-grounded-v1", nullable=False)
    prompt_tokens = Column(Integer, default=0, nullable=False)
    completion_tokens = Column(Integer, default=0, nullable=False)
    total_tokens = Column(Integer, default=0, nullable=False)
    estimated_cost_usd = Column(Float, default=0.0, nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    status = Column(String(40), default="success", nullable=False)
