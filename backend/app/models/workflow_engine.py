from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from ..database.base import Base, TimestampMixin


class WorkflowVersion(Base, TimestampMixin):
    __tablename__ = "workflow_versions"
    __table_args__ = (
        UniqueConstraint("workflow_id", "version_number", name="uq_workflow_version"),
        Index("ix_wf_versions_org_wf", "organization_id", "workflow_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, default=1, nullable=False)
    graph_json = Column(JSON, default=dict, nullable=False)
    trigger_config = Column(JSON, default=dict, nullable=False)
    change_notes = Column(String(300), default="Initial version", nullable=False)
    created_by = Column(String(150), default="System", nullable=False)


class WorkflowNode(Base, TimestampMixin):
    __tablename__ = "workflow_nodes"
    __table_args__ = (
        Index("ix_wf_nodes_org_wf", "organization_id", "workflow_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, default=1, nullable=False)
    node_key = Column(String(80), nullable=False)
    node_type = Column(String(60), nullable=False)
    label = Column(String(150), default="", nullable=False)
    config_json = Column(JSON, default=dict, nullable=False)
    position_x = Column(Float, default=0.0, nullable=False)
    position_y = Column(Float, default=0.0, nullable=False)


class WorkflowEdge(Base, TimestampMixin):
    __tablename__ = "workflow_edges"
    __table_args__ = (
        Index("ix_wf_edges_org_wf", "organization_id", "workflow_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, default=1, nullable=False)
    source_node_key = Column(String(80), nullable=False)
    target_node_key = Column(String(80), nullable=False)
    condition_label = Column(String(60), default="default", nullable=False)  # default, true, false


class WorkflowTrigger(Base, TimestampMixin):
    __tablename__ = "workflow_triggers"
    __table_args__ = (
        Index("ix_wf_triggers_org_type", "organization_id", "trigger_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    trigger_type = Column(String(80), nullable=False)
    config_json = Column(JSON, default=dict, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    last_triggered_at = Column(DateTime(timezone=True), nullable=True)


class WorkflowExecutionStep(Base, TimestampMixin):
    __tablename__ = "workflow_execution_steps"
    __table_args__ = (
        Index("ix_wf_steps_org_exec", "organization_id", "execution_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    step_order = Column(Integer, default=1, nullable=False)
    node_key = Column(String(80), nullable=False)
    node_type = Column(String(60), nullable=False)
    status = Column(String(40), default="completed", nullable=False)
    input_json = Column(JSON, default=dict, nullable=False)
    output_json = Column(JSON, default=dict, nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    retry_attempt = Column(Integer, default=0, nullable=False)
    agent_execution_id = Column(Integer, nullable=True)
    error_message = Column(Text, default="", nullable=False)


class WorkflowSchedule(Base, TimestampMixin):
    __tablename__ = "workflow_schedules"
    __table_args__ = (
        Index("ix_wf_sched_org_active", "organization_id", "is_active"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    cron_expression = Column(String(80), default="0 9 * * *", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    next_run_at = Column(DateTime(timezone=True), nullable=True)
    last_run_at = Column(DateTime(timezone=True), nullable=True)


class WorkflowEvent(Base, TimestampMixin):
    __tablename__ = "workflow_events"
    __table_args__ = (
        UniqueConstraint("organization_id", "event_key", name="uq_wf_event_org_key"),
        Index("ix_wf_events_org_type", "organization_id", "event_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=True, index=True)
    execution_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True)
    event_key = Column(String(120), nullable=False)
    event_type = Column(String(80), nullable=False)
    payload_json = Column(JSON, default=dict, nullable=False)
    status = Column(String(40), default="processed", nullable=False)


class WorkflowExecutionLog(Base, TimestampMixin):
    __tablename__ = "workflow_execution_logs"
    __table_args__ = (
        Index("ix_wf_logs_org_exec", "organization_id", "execution_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(String(20), default="INFO", nullable=False)
    node_key = Column(String(80), default="", nullable=False)
    message = Column(Text, nullable=False)
