from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session

from ...database.session import SessionLocal
from ...models import DocumentChunk, KnowledgeDocument
from .chunker import chunk_segments
from .embeddings import get_embedding_service
from .extractor import extract_document_segments


def process_document_sync(
    db: Session,
    doc: KnowledgeDocument,
    content_bytes: bytes,
    max_retries: int = 2,
) -> KnowledgeDocument:
    """
    Idempotent document processing pipeline:
    1. Marks status = 'processing'
    2. Extracts text/tables/sections (PDF, DOCX, TXT, CSV, XLSX)
    3. Chunks with configurable size & overlap
    4. Generates batched 384-dim embeddings
    5. Atomically replaces existing chunks (preventing duplicates on reprocess/retry)
    6. Updates status = 'indexed' (or 'failed' with error details after retries)
    """
    embedder = get_embedding_service()
    last_err = ""

    for attempt in range(1, max_retries + 2):
        try:
            doc.status = "processing"
            doc.processing_error = ""
            db.flush()

            segments = extract_document_segments(doc.file_type, content_bytes)
            chunks = chunk_segments(segments)
            if not chunks:
                raise ValueError("No extractable text content found in document.")

            vectors = embedder.embed_texts([c["content"] for c in chunks])

            # Idempotent replacement: delete old chunks for this document before inserting fresh ones
            db.query(DocumentChunk).filter(
                DocumentChunk.document_id == doc.id,
                DocumentChunk.organization_id == doc.organization_id,
            ).delete(synchronize_session=False)

            new_chunk_models = []
            for ch, vec in zip(chunks, vectors):
                cm = DocumentChunk(
                    organization_id=doc.organization_id,
                    document_id=doc.id,
                    chunk_index=ch["chunk_index"],
                    content=ch["content"],
                    section_title=ch["section_title"],
                    page_number=ch["page_number"],
                    source_location=ch["source_location"],
                    token_count=ch["token_count"],
                    content_hash=ch["content_hash"],
                    embedding_model=embedder.model,
                    embedding_dimensions=embedder.dimensions,
                    embedding_vector=vec,
                    metadata_json=ch["metadata_json"],
                )
                db.add(cm)
                new_chunk_models.append((cm, vec))

            db.flush()

            # Sync native pgvector column when running on PostgreSQL
            if db.bind and db.bind.dialect.name == "postgresql":
                for cm, vec in new_chunk_models:
                    vec_literal = "[" + ",".join(str(v) for v in vec) + "]"
                    db.execute(
                        text("UPDATE document_chunks SET embedding_pgvector = :v::vector WHERE id = :cid"),
                        {"v": vec_literal, "cid": cm.id},
                    )

            first_text = chunks[0]["content"]
            doc.chunk_count = len(chunks)
            doc.summary = first_text[:240] + ("..." if len(first_text) > 240 else "")
            doc.embedding_model = embedder.model
            doc.embedding_dimensions = embedder.dimensions
            doc.status = "indexed"
            doc.processing_error = ""
            doc.processed_at = datetime.now(timezone.utc)
            doc.metadata_json = {
                **(doc.metadata_json or {}),
                "segment_count": len(segments),
                "total_tokens": sum(c["token_count"] for c in chunks),
            }
            db.commit()
            db.refresh(doc)
            return doc

        except Exception as exc:
            last_err = str(exc)
            doc.retry_count = attempt
            if attempt > max_retries:
                doc.status = "failed"
                doc.processing_error = last_err[:500]
                db.commit()
                db.refresh(doc)
                return doc

    return doc


def process_document_background(doc_id: int, content_bytes: bytes) -> None:
    """BackgroundTasks worker entry point with isolated DB session."""
    db = SessionLocal()
    try:
        doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == doc_id).first()
        if not doc:
            return
        process_document_sync(db, doc, content_bytes)
    finally:
        db.close()
