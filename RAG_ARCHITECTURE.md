# RAG Architecture — PropertyOps AI (Phase 4)

## End-to-End Pipeline

```
Document Upload (PDF, DOCX, TXT, CSV, XLSX)
    ↓
File Validation (validator.py: ext allowlist, MIME, size <= 25MB, executable header block, SHA-256)
    ↓
Document Extraction (extractor.py: pypdf, python-docx, csv, openpyxl; tables + headers + pages)
    ↓
Text Cleaning & Normalization (null-byte strip, whitespace normalization, heading detection)
    ↓
Document Chunking (chunker.py: configurable chunk_size=650, overlap=100, sentence snapping)
    ↓
Embedding Generation (embeddings.py: batched 384-dim L2-normalized dense vectors + cache)
    ↓
PostgreSQL + pgvector Storage (knowledge_documents + document_chunks + HNSW index + RLS)
    ↓
User Question → Prompt Injection Guard (qa_engine.py)
    ↓
Hybrid Retrieval + Metadata Filtering + Reranking + Deduplication (retriever.py)
    ↓
Grounded Response Synthesis + Untrusted Chunk Sanitization + Source Citations + Telemetry
```

Every stage lives in an isolated, independently testable module under `backend/app/services/rag/`.
