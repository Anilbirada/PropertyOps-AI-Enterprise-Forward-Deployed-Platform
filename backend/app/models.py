from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), default="operations_manager", nullable=False)  # admin, operations_manager, property_manager, analyst, support_agent
    department = Column(String(100), default="Operations")
    is_active = Column(Boolean, default=True)
    mfa_enabled = Column(Boolean, default=False)
    reset_token = Column(String(120), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(180), nullable=False, index=True)
    company = Column(String(180), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    phone = Column(String(50), default="")
    segment = Column(String(60), default="Enterprise")  # Enterprise, Commercial, Residential REIT, Institutional
    status = Column(String(40), default="active")  # active, onboarding, at_risk, inactive
    tier = Column(String(40), default="Platinum")  # Platinum, Gold, Standard
    portfolio_value = Column(Float, default=0.0)
    properties_count = Column(Integer, default=0)
    account_manager = Column(String(120), default="Sarah Jenkins")
    notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    properties = relationship("Property", back_populates="customer", cascade="all, delete-orphan")


class Property(Base):
    __tablename__ = "properties"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    name = Column(String(200), nullable=False, index=True)
    code = Column(String(50), unique=True, index=True, nullable=False)
    property_type = Column(String(80), default="Commercial Office")  # Commercial Office, Mixed-Use, Industrial, Residential Tower, Retail
    address = Column(String(300), nullable=False)
    city = Column(String(100), nullable=False)
    country = Column(String(100), default="United States")
    status = Column(String(40), default="occupied")  # occupied, available, under_maintenance, leasing
    units_total = Column(Integer, default=1)
    occupancy_rate = Column(Float, default=92.0)
    monthly_revenue = Column(Float, default=0.0)
    owner_name = Column(String(150), default="")
    owner_email = Column(String(200), default="")
    tenant_name = Column(String(150), default="")
    tenant_email = Column(String(200), default="")
    image_url = Column(String(500), default="")
    documents = Column(JSON, default=list)  # list of {name, type, uploaded_at, size}
    amenities = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    customer = relationship("Customer", back_populates="properties")
    tickets = relationship("MaintenanceTicket", back_populates="property", cascade="all, delete-orphan")


class MaintenanceTicket(Base):
    __tablename__ = "maintenance_tickets"

    id = Column(Integer, primary_key=True, index=True)
    ticket_number = Column(String(40), unique=True, index=True, nullable=False)
    property_id = Column(Integer, ForeignKey("properties.id"), nullable=True)
    property_name = Column(String(200), default="")
    customer_name = Column(String(180), default="")
    title = Column(String(250), nullable=False)
    description = Column(Text, default="")
    category = Column(String(80), default="HVAC")  # HVAC, Electrical, Plumbing, Security, Elevator, General
    priority = Column(String(40), default="medium")  # critical, high, medium, low
    status = Column(String(40), default="open")  # open, assigned, in_progress, pending_approval, resolved, closed
    assigned_to = Column(String(150), default="Unassigned")
    estimated_cost = Column(Float, default=0.0)
    sla_due = Column(String(60), default="24h")
    messages = Column(JSON, default=list)  # [{sender, role, text, timestamp}]
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    property = relationship("Property", back_populates="tickets")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(250), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(40), default="pdf")
    file_size = Column(Integer, default=0)
    category = Column(String(80), default="SOP & Operations")  # Lease Agreements, SOP & Operations, Compliance, Maintenance Manuals, Financial Policies
    status = Column(String(40), default="indexed")  # uploading, processing, indexed, failed
    chunk_count = Column(Integer, default=0)
    uploaded_by = Column(String(150), default="System")
    summary = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id"), nullable=False)
    chunk_index = Column(Integer, default=0)
    content = Column(Text, nullable=False)
    page_number = Column(Integer, default=1)
    token_count = Column(Integer, default=0)

    document = relationship("KnowledgeDocument", back_populates="chunks")


class AIConversation(Base):
    __tablename__ = "ai_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String(250), default="New Enterprise Inquiry")
    status = Column(String(40), default="active")  # active, escalated, resolved
    escalated_to = Column(String(150), nullable=True)
    escalation_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    messages = relationship("AIMessage", back_populates="conversation", cascade="all, delete-orphan")


class AIMessage(Base):
    __tablename__ = "ai_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("ai_conversations.id"), nullable=False)
    role = Column(String(30), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    citations = Column(JSON, default=list)  # [{doc_id, title, page, snippet, score}]
    agent_used = Column(String(100), default="Knowledge Retrieval Agent")
    confidence = Column(Float, default=0.94)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    conversation = relationship("AIConversation", back_populates="messages")


class AIAgent(Base):
    __tablename__ = "ai_agents"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(80), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    agent_type = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(40), default="active")  # active, paused, running
    model = Column(String(80), default="LangGraph + RAG Engine")
    total_executions = Column(Integer, default=0)
    success_rate = Column(Float, default=98.5)
    avg_latency_ms = Column(Integer, default=640)
    capabilities = Column(JSON, default=list)
    last_run_at = Column(DateTime(timezone=True), nullable=True)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("ai_agents.id"), nullable=False)
    agent_name = Column(String(150), nullable=False)
    trigger_input = Column(Text, nullable=False)
    output_summary = Column(Text, nullable=False)
    steps_trace = Column(JSON, default=list)  # LangGraph node trace
    status = Column(String(40), default="completed")  # running, completed, failed, escalated
    latency_ms = Column(Integer, default=520)
    triggered_by = Column(String(150), default="System")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    trigger_type = Column(String(80), default="event")  # event, schedule, manual, webhook
    assigned_role = Column(String(100), default="Operations Manager")
    requires_approval = Column(Boolean, default=True)
    status = Column(String(40), default="active")  # active, paused, draft
    steps = Column(JSON, default=list)  # [{step, action, agent}]
    run_count = Column(Integer, default=0)
    success_rate = Column(Float, default=97.0)
    created_by = Column(String(150), default="System")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)
    workflow_name = Column(String(200), nullable=False)
    status = Column(String(40), default="completed")  # running, awaiting_approval, completed, rejected, failed
    triggered_by = Column(String(150), default="System")
    assigned_to = Column(String(150), default="Operations Team")
    context_summary = Column(Text, default="")
    approval_id = Column(Integer, nullable=True)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(250), nullable=False)
    category = Column(String(80), default="Maintenance Spend")  # Maintenance Spend, Lease Renewal, Workflow Action, Vendor Contract, AI Escalation
    description = Column(Text, default="")
    requested_by = Column(String(150), nullable=False)
    reviewer_name = Column(String(150), default="Pending Review")
    priority = Column(String(40), default="high")
    amount = Column(Float, default=0.0)
    status = Column(String(40), default="pending")  # pending, approved, rejected
    decision_notes = Column(Text, default="")
    workflow_run_id = Column(Integer, nullable=True)
    audit_trail = Column(JSON, default=list)  # [{action, actor, note, timestamp}]
    created_at = Column(DateTime(timezone=True), default=utcnow)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class Integration(Base):
    __tablename__ = "integrations"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(80), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    category = Column(String(60), nullable=False)  # CRM, ERP, Email, WhatsApp, Document Storage, External API
    provider = Column(String(100), nullable=False)
    description = Column(Text, default="")
    status = Column(String(40), default="connected")  # connected, disconnected, degraded
    endpoint_url = Column(String(300), default="")
    sync_frequency = Column(String(60), default="Every 15 mins")
    records_synced = Column(Integer, default=0)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    config = Column(JSON, default=dict)


class OrganizationSettings(Base):
    __tablename__ = "organization_settings"

    id = Column(Integer, primary_key=True, index=True)
    org_name = Column(String(200), default="PropertyOps Enterprise Holdings")
    domain = Column(String(150), default="propertyops.ai")
    timezone = Column(String(80), default="America/New_York")
    support_email = Column(String(200), default="ops@propertyops.ai")
    sso_enabled = Column(Boolean, default=True)
    mfa_required = Column(Boolean, default=True)
    session_timeout_mins = Column(Integer, default=480)
    ai_auto_approve_threshold = Column(Float, default=1500.0)
    data_retention_days = Column(Integer, default=365)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String(150), nullable=False)
    actor_role = Column(String(60), default="admin")
    action = Column(String(120), nullable=False)
    resource = Column(String(120), nullable=False)
    details = Column(Text, default="")
    ip_address = Column(String(60), default="127.0.0.1")
    status = Column(String(40), default="success")
    created_at = Column(DateTime(timezone=True), default=utcnow)
