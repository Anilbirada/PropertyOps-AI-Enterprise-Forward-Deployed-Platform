"""
Phase 11 Normalized Multi-Tenant Customization, AI Configuration, Feature Flags,
and Enterprise Support Operations Models.
"""
from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from ..database.base import Base, TimestampMixin


class TenantConfiguration(Base, TimestampMixin):
    """Per-organization validated customization, AI configuration, branding & usage limits."""

    __tablename__ = "tenant_configurations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    brand_primary_color = Column(String(20), default="#2563eb", nullable=False)
    brand_display_name = Column(String(150), default="", nullable=False)
    terminology_json = Column(JSON, default=dict, nullable=False)
    dashboard_preferences_json = Column(JSON, default=dict, nullable=False)
    notification_preferences_json = Column(JSON, default=dict, nullable=False)

    # AI Configuration (no API keys stored here — secrets remain in env / Secrets Manager)
    llm_provider = Column(String(60), default="local_enterprise", nullable=False)
    llm_model = Column(String(120), default="propertyops-enterprise-v1", nullable=False)
    embedding_model = Column(String(120), default="propertyops-dense-v1", nullable=False)
    rag_top_k = Column(Integer, default=4, nullable=False)
    rag_min_score = Column(String(20), default="0.25", nullable=False)
    prompt_version = Column(String(40), default="v1", nullable=False)
    custom_agent_instructions = Column(Text, default="", nullable=False)
    enabled_agents_json = Column(JSON, default=list, nullable=False)
    eval_pass_threshold = Column(String(20), default="0.75", nullable=False)

    # Quotas & Usage Limits
    monthly_token_budget = Column(Integer, default=500000, nullable=False)
    monthly_ai_request_limit = Column(Integer, default=10000, nullable=False)
    max_documents = Column(Integer, default=500, nullable=False)
    config_version = Column(Integer, default=1, nullable=False)


class FeatureFlag(Base, TimestampMixin):
    """Organization-scoped feature rollout flag with versioned change history."""

    __tablename__ = "feature_flags"
    __table_args__ = (
        UniqueConstraint("organization_id", "flag_key", name="uq_feature_flag_org_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    flag_key = Column(String(80), nullable=False)
    display_name = Column(String(150), nullable=False)
    description = Column(Text, default="", nullable=False)
    is_enabled = Column(Boolean, default=False, nullable=False)
    rollout_pct = Column(Integer, default=0, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    history_json = Column(JSON, default=list, nullable=False)


class SupportOperationRecord(Base, TimestampMixin):
    """Enterprise customer support & incident investigation tracking."""

    __tablename__ = "support_operation_records"
    __table_args__ = (
        Index("ix_support_ops_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    classification = Column(String(60), default="technical_issue", nullable=False)
    priority = Column(String(30), default="medium", nullable=False)  # low, medium, high, critical
    status = Column(String(30), default="open", nullable=False)  # open, investigating, resolved
    investigation_notes = Column(Text, default="", nullable=False)
    resolution_summary = Column(Text, default="", nullable=False)
    customer_update = Column(Text, default="", nullable=False)
    created_by = Column(String(150), default="System", nullable=False)
