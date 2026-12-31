from sqlalchemy import (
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

from ..database.base import Base, TimestampMixin


class KnowledgeDocument(Base, TimestampMixin):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("file_size >= 0", name="ck_kdoc_size_non_negative"),
        Index("ix_kdocs_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(250), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(40), default="pdf", nullable=False)
    file_size = Column(Integer, default=0, nullable=False)
    category = Column(String(80), default="SOP & Operations", nullable=False)
    status = Column(String(40), default="indexed", nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    uploaded_by = Column(String(150), default="System", nullable=False)
    summary = Column(Text, default="", nullable=False)

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base, TimestampMixin):
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index("ix_chunks_org_doc", "organization_id", "document_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, default=0, nullable=False)
    content = Column(Text, nullable=False)
    page_number = Column(Integer, default=1, nullable=False)
    token_count = Column(Integer, default=0, nullable=False)

    document = relationship("KnowledgeDocument", back_populates="chunks")


class AIConversation(Base, TimestampMixin):
    __tablename__ = "ai_conversations"
    __table_args__ = (
        Index("ix_aiconv_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(250), default="New Enterprise Inquiry", nullable=False)
    status = Column(String(40), default="active", nullable=False)
    escalated_to = Column(String(150), nullable=True)
    escalation_reason = Column(Text, nullable=True)

    messages = relationship("AIMessage", back_populates="conversation", cascade="all, delete-orphan")


class AIMessage(Base, TimestampMixin):
    __tablename__ = "ai_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(30), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSON, default=list, nullable=False)
    agent_used = Column(String(100), default="Knowledge Retrieval Agent", nullable=False)
    confidence = Column(Float, default=0.94, nullable=False)

    conversation = relationship("AIConversation", back_populates="messages")


class AIAgent(Base, TimestampMixin):
    __tablename__ = "ai_agents"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_agents_org_slug"),
        Index("ix_agents_org_status", "organization_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(150), nullable=False)
    agent_type = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(40), default="active", nullable=False)
    model = Column(String(80), default="LangGraph + Enterprise RAG", nullable=False)
    total_executions = Column(Integer, default=0, nullable=False)
    success_rate = Column(Float, default=98.5, nullable=False)
    avg_latency_ms = Column(Integer, default=640, nullable=False)
    capabilities = Column(JSON, default=list, nullable=False)
    last_run_at = Column(DateTime(timezone=True), nullable=True)

    executions = relationship("AgentExecution", back_populates="agent", cascade="all, delete-orphan")


class AgentExecution(Base, TimestampMixin):
    __tablename__ = "agent_executions"
    __table_args__ = (
        Index("ix_agent_exec_org_agent", "organization_id", "agent_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey("ai_agents.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(150), nullable=False)
    trigger_input = Column(Text, nullable=False)
    output_summary = Column(Text, nullable=False)
    steps_trace = Column(JSON, default=list, nullable=False)
    status = Column(String(40), default="completed", nullable=False)
    latency_ms = Column(Integer, default=520, nullable=False)
    triggered_by = Column(String(150), default="System", nullable=False)

    agent = relationship("AIAgent", back_populates="executions")
