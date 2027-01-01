"""phase4_enterprise_rag_and_pgvector

Revision ID: c7e2b9104a55
Revises: a9f3c2d81e40
Create Date: 2027-01-01 00:35:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c7e2b9104a55"
down_revision: Union[str, None] = "a9f3c2d81e40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. KnowledgeDocument Phase 4 columns
    op.add_column("knowledge_documents", sa.Column("mime_type", sa.String(120), nullable=False, server_default="application/pdf"))
    op.add_column("knowledge_documents", sa.Column("content_hash", sa.String(64), nullable=False, server_default=""))
    op.add_column("knowledge_documents", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("knowledge_documents", sa.Column("storage_path", sa.String(500), nullable=False, server_default=""))
    op.add_column("knowledge_documents", sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("knowledge_documents", sa.Column("embedding_model", sa.String(100), nullable=False, server_default="propertyops-dense-v1"))
    op.add_column("knowledge_documents", sa.Column("embedding_dimensions", sa.Integer(), nullable=False, server_default="384"))
    op.add_column("knowledge_documents", sa.Column("processing_error", sa.Text(), nullable=False, server_default=""))
    op.add_column("knowledge_documents", sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("knowledge_documents", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_kdocs_org_hash", "knowledge_documents", ["organization_id", "content_hash"])

    # 2. DocumentChunk Phase 4 columns
    op.add_column("document_chunks", sa.Column("section_title", sa.String(200), nullable=False, server_default=""))
    op.add_column("document_chunks", sa.Column("source_location", sa.String(200), nullable=False, server_default="Page 1"))
    op.add_column("document_chunks", sa.Column("content_hash", sa.String(64), nullable=False, server_default=""))
    op.add_column("document_chunks", sa.Column("embedding_model", sa.String(100), nullable=False, server_default="propertyops-dense-v1"))
    op.add_column("document_chunks", sa.Column("embedding_dimensions", sa.Integer(), nullable=False, server_default="384"))
    op.add_column("document_chunks", sa.Column("embedding_vector", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("document_chunks", sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"))

    # 3. AIMessage telemetry & feedback columns
    op.add_column("ai_messages", sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ai_messages", sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ai_messages", sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ai_messages", sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ai_messages", sa.Column("feedback", sa.String(20), nullable=True))

    # 4. PostgreSQL pgvector extension + native vector(384) column & HNSW index (when running on Postgres)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        op.execute("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS embedding_pgvector vector(384);")
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw "
            "ON document_chunks USING hnsw (embedding_pgvector vector_cosine_ops);"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw;")
        op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS embedding_pgvector;")

    for col in ("feedback", "latency_ms", "total_tokens", "completion_tokens", "prompt_tokens"):
        op.drop_column("ai_messages", col)
    for col in ("metadata_json", "embedding_vector", "embedding_dimensions", "embedding_model", "content_hash", "source_location", "section_title"):
        op.drop_column("document_chunks", col)
    op.drop_index("ix_kdocs_org_hash", table_name="knowledge_documents")
    for col in ("processed_at", "retry_count", "processing_error", "embedding_dimensions", "embedding_model", "metadata_json", "storage_path", "version", "content_hash", "mime_type"):
        op.drop_column("knowledge_documents", col)
