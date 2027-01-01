import os
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import DocumentChunk, KnowledgeDocument, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import KnowledgeDocumentOut
from ...services.audit_service import record_user_audit
from ...services.rag.processor import process_document_background, process_document_sync
from ...services.rag.retriever import hybrid_retrieve
from ...services.rag.validator import FileValidationError, save_uploaded_bytes, validate_uploaded_file
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base & RAG"])


@router.get("/stats")
def knowledge_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    org_id = current_user.organization_id
    base = db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id)
    total = base.count()
    processed = base.filter(KnowledgeDocument.status == "indexed").count()
    processing = base.filter(KnowledgeDocument.status.in_(["queued", "processing"])).count()
    failed = base.filter(KnowledgeDocument.status == "failed").count()
    storage_bytes = (
        db.query(func.coalesce(func.sum(KnowledgeDocument.file_size), 0))
        .filter(KnowledgeDocument.organization_id == org_id)
        .scalar()
        or 0
    )
    total_chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.organization_id == org_id)
        .count()
    )
    return {
        "total_documents": total,
        "processed_documents": processed,
        "processing_documents": processing,
        "failed_documents": failed,
        "storage_bytes": int(storage_bytes),
        "total_chunks": total_chunks,
    }


@router.get("/documents")
def list_documents(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    file_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    repo = TenantRepository(db, KnowledgeDocument, current_user.organization_id)
    q = repo.base_query()
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                KnowledgeDocument.title.ilike(term),
                KnowledgeDocument.filename.ilike(term),
                KnowledgeDocument.summary.ilike(term),
            )
        )
    if category and category != "all":
        q = q.filter(KnowledgeDocument.category == category)
    if file_type and file_type != "all":
        q = q.filter(KnowledgeDocument.file_type == file_type.lower())
    if status_filter and status_filter != "all":
        q = q.filter(KnowledgeDocument.status == status_filter.lower())

    result = paginate_query(q.order_by(KnowledgeDocument.created_at.desc()), page, page_size)
    result["items"] = [KnowledgeDocumentOut.model_validate(d) for d in result["items"]]
    return result


@router.post("/documents", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: str = Form(default="SOP & Operations"),
    async_mode: bool = Form(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.manage")),
):
    content_bytes = await file.read()
    try:
        validated = validate_uploaded_file(
            filename=file.filename or "document.txt",
            content_bytes=content_bytes,
            content_type=file.content_type,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    org_id = current_user.organization_id
    repo = TenantRepository(db, KnowledgeDocument, org_id)

    # Duplicate content detection & automatic versioning
    existing_same_hash = (
        repo.base_query()
        .filter(KnowledgeDocument.content_hash == validated.content_hash)
        .order_by(KnowledgeDocument.version.desc())
        .first()
    )
    if existing_same_hash and existing_same_hash.status == "indexed":
        # Return existing indexed document with duplicate metadata flag (no duplicate chunks created)
        return KnowledgeDocumentOut.model_validate(existing_same_hash)

    existing_same_name = (
        repo.base_query()
        .filter(KnowledgeDocument.filename == validated.safe_filename)
        .order_by(KnowledgeDocument.version.desc())
        .first()
    )
    next_version = (existing_same_name.version + 1) if existing_same_name else 1
    storage_path = save_uploaded_bytes(org_id, validated.safe_filename, content_bytes)

    doc = KnowledgeDocument(
        organization_id=org_id,
        title=(title or validated.safe_filename.rsplit(".", 1)[0]).strip(),
        filename=validated.safe_filename,
        file_type=validated.file_type,
        mime_type=validated.mime_type,
        file_size=validated.file_size,
        content_hash=validated.content_hash,
        version=next_version,
        storage_path=storage_path,
        category=category,
        status="queued",
        chunk_count=0,
        uploaded_by=current_user.full_name,
        summary="Queued for extraction and vector indexing...",
        metadata_json={"original_filename": file.filename or validated.safe_filename},
    )
    db.add(doc)
    db.flush()

    record_user_audit(
        db,
        current_user,
        action="DOCUMENT_UPLOADED",
        resource=f"Knowledge Base ({doc.filename} v{doc.version})",
        details=f"Type={doc.file_type}, Size={doc.file_size}B, Category={category}",
    )
    db.commit()
    db.refresh(doc)

    if async_mode:
        background_tasks.add_task(process_document_background, doc.id, content_bytes)
        return KnowledgeDocumentOut.model_validate(doc)

    processed = process_document_sync(db, doc, content_bytes)
    return KnowledgeDocumentOut.model_validate(processed)


@router.get("/documents/{doc_id}")
def get_document_details(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    repo = TenantRepository(db, KnowledgeDocument, current_user.organization_id)
    doc = repo.get_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    chunks = (
        db.query(DocumentChunk)
        .filter(
            DocumentChunk.document_id == doc.id,
            DocumentChunk.organization_id == current_user.organization_id,
        )
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(20)
        .all()
    )
    return {
        "document": KnowledgeDocumentOut.model_validate(doc),
        "chunks": [
            {
                "id": c.id,
                "chunk_index": c.chunk_index,
                "page_number": c.page_number,
                "section_title": c.section_title,
                "source_location": c.source_location,
                "token_count": c.token_count,
                "embedding_model": c.embedding_model,
                "embedding_dimensions": c.embedding_dimensions,
                "content": c.content,
            }
            for c in chunks
        ],
    }


@router.get("/documents/{doc_id}/status")
def get_document_status(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    repo = TenantRepository(db, KnowledgeDocument, current_user.organization_id)
    doc = repo.get_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "status": doc.status,
        "version": doc.version,
        "chunk_count": doc.chunk_count,
        "embedding_model": doc.embedding_model,
        "embedding_dimensions": doc.embedding_dimensions,
        "processing_error": doc.processing_error,
        "retry_count": doc.retry_count,
        "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
    }


@router.post("/documents/{doc_id}/reprocess", response_model=KnowledgeDocumentOut)
def reprocess_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.manage")),
):
    repo = TenantRepository(db, KnowledgeDocument, current_user.organization_id)
    doc = repo.get_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.storage_path and os.path.exists(doc.storage_path):
        with open(doc.storage_path, "rb") as f:
            content_bytes = f.read()
    else:
        # Re-synthesize text bytes from existing chunks (e.g., seeded dev documents)
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        )
        combined = "\n\n".join(c.content for c in chunks) or doc.summary
        content_bytes = combined.encode("utf-8")
        doc.file_type = "txt"

    doc.version += 1
    processed = process_document_sync(db, doc, content_bytes)
    record_user_audit(
        db,
        current_user,
        action="DOCUMENT_REPROCESSED",
        resource=f"Knowledge Base ({doc.filename} v{doc.version})",
        details=f"Re-chunked and re-embedded ({processed.chunk_count} chunks)",
    )
    db.commit()
    return KnowledgeDocumentOut.model_validate(processed)


@router.get("/search")
def search_knowledge(
    query: str = Query(..., min_length=2),
    mode: str = Query(default="hybrid", pattern="^(hybrid|semantic|keyword)$"),
    category: Optional[str] = Query(default=None),
    file_type: Optional[str] = Query(default=None),
    top_k: int = Query(default=5, ge=1, le=20),
    min_score: float = Query(default=0.22, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    results = hybrid_retrieve(
        db=db,
        organization_id=current_user.organization_id,
        query=query,
        top_k=top_k,
        mode=mode,
        category=category,
        file_type=file_type,
        min_score=min_score,
    )
    return {
        "query": query,
        "mode": mode,
        "results": results,
        "count": len(results),
    }


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.manage")),
):
    repo = TenantRepository(db, KnowledgeDocument, current_user.organization_id)
    doc = repo.get_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    name = doc.filename
    storage_path = doc.storage_path
    repo.delete(doc)
    record_user_audit(
        db,
        current_user,
        action="DOCUMENT_DELETED",
        resource=f"Knowledge Base ({name})",
        details="Deleted document, vector chunks, and stored file",
    )
    db.commit()
    if storage_path and os.path.exists(storage_path):
        try:
            os.remove(storage_path)
        except OSError:
            pass
    return {"message": "Document deleted", "id": doc_id}
