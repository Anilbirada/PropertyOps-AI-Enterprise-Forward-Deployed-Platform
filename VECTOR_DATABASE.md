# Vector Database Design — PostgreSQL + pgvector

## Schema & Indexing (`c7e2b9104a55_phase4_rag_pgvector.py`)
- **`knowledge_documents`**: Tracks `organization_id`, `title`, `filename`, `file_type`, `mime_type`, `file_size`, `content_hash`, `version`, `storage_path`, `category`, `status`, `chunk_count`, `embedding_model`, `embedding_dimensions`, `processing_error`, `retry_count`, and `processed_at`.
- **`document_chunks`**: Tracks `organization_id`, `document_id` (`ON DELETE CASCADE`), `chunk_index`, `content`, `section_title`, `page_number`, `source_location`, `token_count`, `content_hash`, `embedding_model`, `embedding_dimensions`, `embedding_vector` (JSON float array for portable SQLite/Postgres operation), and `metadata_json`.
- **Native pgvector on PostgreSQL**: When migrating against PostgreSQL, Alembic automatically runs:
  - `CREATE EXTENSION IF NOT EXISTS vector;`
  - `ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS embedding_pgvector vector(384);`
  - `CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding_pgvector vector_cosine_ops);`
- **Multi-Tenant Isolation**: Both tables enforce `organization_id` foreign keys, composite indexes, `TenantRepository` query scoping, and PostgreSQL Row-Level Security (`tenant_isolation_knowledge_documents`, `tenant_isolation_document_chunks`).
