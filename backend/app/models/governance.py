from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
from sqlalchemy.orm import relationship

from ..database.base import Base, TimestampMixin, utcnow


class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"
    __table_args__ = (
        Index("ix_workflows_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="", nullable=False)
    trigger_type = Column(String(80), default="event", nullable=False)
    assigned_role = Column(String(100), default="Operations Manager", nullable=False)
    requires_approval = Column(Boolean, default=True, nullable=False)
    status = Column(String(40), default="active", nullable=False)  # draft, active, inactive, paused
    current_version = Column(Integer, default=1, nullable=False)
    category = Column(String(80), default="Operations", nullable=False)
    is_template = Column(Boolean, default=False, nullable=False)
    trigger_config = Column(JSON, default=dict, nullable=False)
    graph_json = Column(JSON, default=dict, nullable=False)
    steps = Column(JSON, default=list, nullable=False)
    run_count = Column(Integer, default=0, nullable=False)
    success_rate = Column(Float, default=97.0, nullable=False)
    created_by = Column(String(150), default="System", nullable=False)

    executions = relationship("WorkflowExecution", back_populates="workflow", cascade="all, delete-orphan")


class WorkflowExecution(Base, TimestampMixin):
    __tablename__ = "workflow_executions"
    __table_args__ = (
        Index("ix_wf_exec_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_name = Column(String(200), nullable=False)
    version_number = Column(Integer, default=1, nullable=False)
    trigger_type = Column(String(80), default="manual", nullable=False)
    event_key = Column(String(120), default="", nullable=False)
    idempotency_key = Column(String(120), default="", nullable=False, index=True)
    current_node_id = Column(String(80), default="", nullable=False)
    status = Column(String(40), default="completed", nullable=False)
    triggered_by = Column(String(150), default="System", nullable=False)
    assigned_to = Column(String(150), default="Operations Team", nullable=False)
    context_summary = Column(Text, default="", nullable=False)
    input_json = Column(JSON, default=dict, nullable=False)
    output_json = Column(JSON, default=dict, nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    is_cancelled = Column(Boolean, default=False, nullable=False)
    error_message = Column(Text, default="", nullable=False)
    scheduled_for = Column(DateTime(timezone=True), nullable=True)
    approval_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    workflow = relationship("Workflow", back_populates="executions")


class ApprovalRequest(Base, TimestampMixin):
    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_approvals_amount_non_negative"),
        Index("ix_approvals_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(250), nullable=False)
    category = Column(String(80), default="maintenance_work_orders", nullable=False)
    description = Column(Text, default="", nullable=False)
    requested_by = Column(String(150), nullable=False)
    requested_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_approver_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    reviewer_name = Column(String(150), default="Pending Review", nullable=False)
    priority = Column(String(40), default="high", nullable=False)
    risk_level = Column(String(30), default="medium", nullable=False)  # low, medium, high, critical
    amount = Column(Float, default=0.0, nullable=False)
    status = Column(String(40), default="pending", nullable=False)  # pending, approved, rejected, expired, info_requested
    proposed_action = Column(JSON, default=dict, nullable=False)
    ai_explanation = Column(Text, default="", nullable=False)
    supporting_documents = Column(JSON, default=list, nullable=False)
    business_impact = Column(Text, default="", nullable=False)
    workflow_execution_id = Column(Integer, nullable=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    escalated_to = Column(String(150), default="", nullable=False)
    execution_verified = Column(Boolean, default=False, nullable=False)
    external_operation_id = Column(String(150), default="", nullable=False)
    decision_notes = Column(Text, default="", nullable=False)
    audit_trail = Column(JSON, default=list, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class Integration(Base, TimestampMixin):
    __tablename__ = "integrations"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_integrations_org_slug"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(150), nullable=False)
    category = Column(String(60), nullable=False)
    provider = Column(String(100), nullable=False)
    description = Column(Text, default="", nullable=False)
    status = Column(String(40), default="disconnected", nullable=False)
    mode = Column(String(20), default="sandbox", nullable=False)  # sandbox, live
    auth_type = Column(String(40), default="api_key", nullable=False)
    auth_status = Column(String(40), default="unconfigured", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    endpoint_url = Column(String(300), default="", nullable=False)
    sync_frequency = Column(String(60), default="Every 15 mins", nullable=False)
    records_synced = Column(Integer, default=0, nullable=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, default="", nullable=False)
    capabilities = Column(JSON, default=list, nullable=False)
    permissions_scope = Column(JSON, default=list, nullable=False)
    config = Column(JSON, default=dict, nullable=False)


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_org_user_read", "organization_id", "user_id", "is_read"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(30), default="info", nullable=False)  # info, warning, critical, success
    is_read = Column(Boolean, default=False, nullable=False)
    link_path = Column(String(200), default="", nullable=False)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_org_created", "organization_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    actor = Column(String(150), nullable=False)
    actor_role = Column(String(60), default="admin", nullable=False)
    action = Column(String(120), nullable=False, index=True)
    resource = Column(String(180), nullable=False)
    details = Column(Text, default="", nullable=False)
    ip_address = Column(String(60), default="127.0.0.1", nullable=False)
    status = Column(String(40), default="success", nullable=False)
