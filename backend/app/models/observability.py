"""
Phase 8 Normalized Database Models:
AI Evaluation Datasets/Runs/Results, Human Feedback, Versioned AI Pricing,
Application Alerts & Incidents, and Correlated Monitoring Traces.
"""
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


class AIEvaluationDataset(Base, TimestampMixin):
    __tablename__ = "ai_evaluation_datasets"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_eval_dataset_org_slug"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(180), nullable=False)
    description = Column(Text, default="", nullable=False)
    version = Column(Integer, default=1, nullable=False)
    cases_json = Column(JSON, default=list, nullable=False)
    created_by = Column(String(150), default="System", nullable=False)


class AIEvaluationRun(Base, TimestampMixin):
    __tablename__ = "ai_evaluation_runs"
    __table_args__ = (
        Index("ix_eval_run_org_created", "organization_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(Integer, ForeignKey("ai_evaluation_datasets.id", ondelete="SET NULL"), nullable=True)
    run_type = Column(String(40), default="rag", nullable=False)  # rag, quality, agent
    status = Column(String(40), default="completed", nullable=False)
    total_cases = Column(Integer, default=0, nullable=False)
    passed_cases = Column(Integer, default=0, nullable=False)
    avg_context_precision = Column(Float, default=0.0, nullable=False)
    avg_context_recall = Column(Float, default=0.0, nullable=False)
    avg_citation_accuracy = Column(Float, default=0.0, nullable=False)
    avg_groundedness = Column(Float, default=0.0, nullable=False)
    avg_relevance = Column(Float, default=0.0, nullable=False)
    avg_latency_ms = Column(Float, default=0.0, nullable=False)
    report_json = Column(JSON, default=dict, nullable=False)
    triggered_by = Column(String(150), default="System", nullable=False)


class AIEvaluationResult(Base, TimestampMixin):
    __tablename__ = "ai_evaluation_results"
    __table_args__ = (
        Index("ix_eval_res_org_run", "organization_id", "run_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    run_id = Column(Integer, ForeignKey("ai_evaluation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    case_key = Column(String(80), nullable=False)
    category = Column(String(60), default="standard", nullable=False)
    question = Column(Text, nullable=False)
    expected_docs = Column(JSON, default=list, nullable=False)
    retrieved_docs = Column(JSON, default=list, nullable=False)
    answer_excerpt = Column(Text, default="", nullable=False)
    context_precision = Column(Float, default=0.0, nullable=False)
    context_recall = Column(Float, default=0.0, nullable=False)
    citation_accuracy = Column(Float, default=0.0, nullable=False)
    groundedness = Column(Float, default=0.0, nullable=False)
    relevance = Column(Float, default=0.0, nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    passed = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, default="", nullable=False)


class AIHumanFeedback(Base, TimestampMixin):
    __tablename__ = "ai_human_feedback"
    __table_args__ = (
        Index("ix_ai_fb_org_rating", "organization_id", "rating"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_name = Column(String(150), default="User", nullable=False)
    trace_id = Column(String(120), default="", nullable=False, index=True)
    conversation_id = Column(Integer, nullable=True)
    agent_execution_id = Column(Integer, nullable=True)
    rating = Column(String(40), nullable=False)  # helpful, not_helpful, incorrect, incomplete, incorrect_citation, escalation_required
    comment = Column(Text, default="", nullable=False)
    authorized_for_training = Column(Boolean, default=False, nullable=False)


class AICostPricingConfig(Base, TimestampMixin):
    __tablename__ = "ai_cost_pricing_configs"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider", "model_name", "version", name="uq_pricing_org_model_ver"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(60), nullable=False)
    model_name = Column(String(120), nullable=False)
    version = Column(Integer, default=1, nullable=False)
    input_cost_per_1k_usd = Column(Float, default=0.0, nullable=False)
    output_cost_per_1k_usd = Column(Float, default=0.0, nullable=False)
    embedding_cost_per_1k_usd = Column(Float, default=0.0, nullable=False)
    is_estimated = Column(Boolean, default=True, nullable=False)
    monthly_warning_usd = Column(Float, default=250.0, nullable=False)
    monthly_budget_usd = Column(Float, default=500.0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class ApplicationAlert(Base, TimestampMixin):
    __tablename__ = "application_alerts"
    __table_args__ = (
        Index("ix_alerts_org_status", "organization_id", "status"),
        Index("ix_alerts_org_fp", "organization_id", "fingerprint"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    fingerprint = Column(String(160), nullable=False)
    severity = Column(String(30), default="warning", nullable=False)  # info, warning, high, critical
    category = Column(String(80), nullable=False)
    service = Column(String(80), default="backend-api", nullable=False)
    trace_id = Column(String(120), default="", nullable=False)
    title = Column(String(220), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(30), default="open", nullable=False)  # open, acknowledged, resolved
    occurrence_count = Column(Integer, default=1, nullable=False)
    acknowledged_by = Column(String(150), default="", nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolution_notes = Column(Text, default="", nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class IncidentRecord(Base, TimestampMixin):
    __tablename__ = "incident_records"
    __table_args__ = (
        Index("ix_incidents_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_id = Column(Integer, ForeignKey("application_alerts.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(220), nullable=False)
    severity = Column(String(30), default="high", nullable=False)
    status = Column(String(30), default="open", nullable=False)  # open, mitigating, resolved
    summary = Column(Text, default="", nullable=False)
    root_cause = Column(Text, default="", nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class MonitoringTrace(Base, TimestampMixin):
    __tablename__ = "monitoring_traces"
    __table_args__ = (
        Index("ix_traces_org_trace_id", "organization_id", "trace_id"),
        Index("ix_traces_org_span", "organization_id", "span_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    trace_id = Column(String(120), nullable=False, index=True)
    parent_span_id = Column(String(120), default="", nullable=False)
    span_type = Column(String(40), nullable=False)  # api, llm, langgraph, rag, workflow, integration
    service = Column(String(80), default="propertyops-backend", nullable=False)
    name = Column(String(180), nullable=False)
    agent_slug = Column(String(80), default="", nullable=False)
    provider = Column(String(60), default="", nullable=False)
    model_name = Column(String(120), default="", nullable=False)
    prompt_version = Column(String(40), default="v1", nullable=False)
    status = Column(String(30), default="ok", nullable=False)  # ok, error
    duration_ms = Column(Integer, default=0, nullable=False)
    input_tokens = Column(Integer, default=0, nullable=False)
    output_tokens = Column(Integer, default=0, nullable=False)
    estimated_cost_usd = Column(Float, default=0.0, nullable=False)
    masked_metadata = Column(JSON, default=dict, nullable=False)
    error_message = Column(Text, default="", nullable=False)
