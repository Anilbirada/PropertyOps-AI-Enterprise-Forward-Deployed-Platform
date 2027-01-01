"""
Phase 7 Normalized Database Models:
Human-in-the-Loop Governance (Policies, Assignments, Comments, History, Delegations)
and Enterprise Integrations (Encrypted Credentials, Executions, Webhooks, External Operations).
"""
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from ..database.base import Base, TimestampMixin


class ApprovalPolicy(Base, TimestampMixin):
    __tablename__ = "approval_policies"
    __table_args__ = (
        UniqueConstraint("organization_id", "category", name="uq_approval_policy_org_cat"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(80), nullable=False)
    display_name = Column(String(150), nullable=False)
    default_risk_level = Column(String(30), default="medium", nullable=False)  # low, medium, high, critical
    allowed_roles = Column(JSON, default=list, nullable=False)
    prevent_self_approval = Column(Boolean, default=True, nullable=False)
    require_confirmation = Column(Boolean, default=True, nullable=False)
    expiry_hours = Column(Integer, default=48, nullable=False)
    escalation_role = Column(String(80), default="org_admin", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class ApprovalAssignment(Base, TimestampMixin):
    __tablename__ = "approval_assignments"
    __table_args__ = (
        Index("ix_appr_assign_org_req", "organization_id", "approval_request_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_request_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    assignee_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assignee_role = Column(String(80), default="org_admin", nullable=False)
    status = Column(String(40), default="assigned", nullable=False)  # assigned, completed, escalated


class ApprovalComment(Base, TimestampMixin):
    __tablename__ = "approval_comments"
    __table_args__ = (
        Index("ix_appr_comm_org_req", "organization_id", "approval_request_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_request_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_name = Column(String(150), nullable=False)
    comment_type = Column(String(40), default="comment", nullable=False)  # comment, info_request, decision
    body = Column(Text, nullable=False)


class ApprovalHistory(Base, TimestampMixin):
    __tablename__ = "approval_history"
    __table_args__ = (
        Index("ix_appr_hist_org_req", "organization_id", "approval_request_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_request_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name = Column(String(150), nullable=False)
    actor_role = Column(String(60), default="org_admin", nullable=False)
    action = Column(String(60), nullable=False)  # created, assigned, info_requested, approved, rejected, expired, escalated, executed
    details = Column(Text, default="", nullable=False)
    metadata_json = Column(JSON, default=dict, nullable=False)


class ApprovalDelegation(Base, TimestampMixin):
    __tablename__ = "approval_delegations"
    __table_args__ = (
        Index("ix_appr_deleg_org_active", "organization_id", "is_active"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    delegator_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    delegate_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category = Column(String(80), default="all", nullable=False)
    starts_at = Column(DateTime(timezone=True), nullable=True)
    ends_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)


class IntegrationCredential(Base, TimestampMixin):
    """Stores ONLY encrypted secret material + masked preview. Never stores plain-text secrets."""

    __tablename__ = "integration_credentials"
    __table_args__ = (
        UniqueConstraint("organization_id", "integration_id", "key_name", name="uq_integ_cred_org_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_id = Column(Integer, ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True)
    key_name = Column(String(80), nullable=False)
    encrypted_value = Column(Text, nullable=False)
    masked_preview = Column(String(40), default="****", nullable=False)
    key_version = Column(Integer, default=1, nullable=False)
    created_by = Column(String(150), default="System", nullable=False)


class IntegrationExecution(Base, TimestampMixin):
    __tablename__ = "integration_executions"
    __table_args__ = (
        Index("ix_integ_exec_org_integ", "organization_id", "integration_id"),
        Index("ix_integ_exec_org_idemp", "organization_id", "idempotency_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_id = Column(Integer, ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True)
    workflow_execution_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True)
    operation = Column(String(100), nullable=False)
    mode = Column(String(20), default="sandbox", nullable=False)  # sandbox, live
    idempotency_key = Column(String(120), default="", nullable=False)
    status = Column(String(40), default="completed", nullable=False)  # completed, failed, retried
    request_payload = Column(JSON, default=dict, nullable=False)
    response_payload = Column(JSON, default=dict, nullable=False)
    external_ref_id = Column(String(150), default="", nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, default="", nullable=False)


class WebhookEvent(Base, TimestampMixin):
    __tablename__ = "webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_webhook_provider_event_id"),
        Index("ix_webhook_org_provider", "organization_id", "provider"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    provider = Column(String(60), nullable=False, index=True)
    event_id = Column(String(150), nullable=False)
    event_type = Column(String(100), default="event", nullable=False)
    signature_valid = Column(Boolean, default=False, nullable=False)
    payload_json = Column(JSON, default=dict, nullable=False)
    status = Column(String(40), default="processed", nullable=False)
    error_message = Column(Text, default="", nullable=False)


class ExternalOperationRecord(Base, TimestampMixin):
    __tablename__ = "external_operation_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_ext_op_org_idemp"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_id = Column(Integer, ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_execution_id = Column(Integer, ForeignKey("workflow_executions.id", ondelete="SET NULL"), nullable=True)
    integration_id = Column(Integer, ForeignKey("integrations.id", ondelete="SET NULL"), nullable=True)
    operation = Column(String(100), nullable=False)
    idempotency_key = Column(String(120), nullable=False)
    external_ref_id = Column(String(150), default="", nullable=False)
    mode = Column(String(20), default="sandbox", nullable=False)
    status = Column(String(40), default="completed", nullable=False)
    response_summary = Column(JSON, default=dict, nullable=False)
