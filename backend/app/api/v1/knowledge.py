from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import DocumentChunk, KnowledgeDocument, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import KnowledgeDocumentOut
from ...services.audit_service import record_user_audit
from ...services.rag_service import chunk_pages, extract_text_from_bytes, retrieve_relevant_chunks
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.get("/documents")
def list_documents(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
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

    result = paginate_query(q.order_by(KnowledgeDocument.created_at.desc()), page, page_size)
    result["items"] = [KnowledgeDocumentOut.model_validate(d) for d in result["items"]]
    return result


@router.post("/documents", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: str = Form(default="SOP & Operations"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.manage")),
):
    filename = file.filename or "enterprise_document.txt"
    content_bytes = await file.read()
    if not content_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    pages = extract_text_from_bytes(filename, content_bytes)
    chunks = chunk_pages(pages)
    first_snippet = chunks[0]["content"][:220] if chunks else f"Indexed document {filename}"

    doc = KnowledgeDocument(
        organization_id=current_user.organization_id,
        title=(title or filename.rsplit(".", 1)[0]).strip(),
        filename=filename,
        file_type=ext,
        file_size=len(content_bytes),
        category=category,
        status="indexed",
        chunk_count=len(chunks),
        uploaded_by=current_user.full_name,
        summary=first_snippet + ("..." if len(first_snippet) >= 220 else ""),
    )
    db.add(doc)
    db.flush()

    for ch in chunks:
        db.add(
            DocumentChunk(
                organization_id=current_user.organization_id,
                document_id=doc.id,
                chunk_index=ch["chunk_index"],
                content=ch["content"],
                page_number=ch["page_number"],
                token_count=ch["token_count"],
            )
        )

    record_user_audit(
        db,
        current_user,
        action="DOCUMENT_UPLOADED",
        resource=f"Knowledge Base ({doc.filename})",
        details=f"Indexed {len(chunks)} chunks ({category})",
    )
    db.commit()
    db.refresh(doc)
    return KnowledgeDocumentOut.model_validate(doc)


@router.get("/search")
def search_knowledge(
    query: str = Query(..., min_length=2),
    top_k: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("knowledge.view")),
):
    results = retrieve_relevant_chunks(db, current_user.organization_id, query, top_k=top_k)
    return {"query": query, "results": results, "count": len(results)}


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
    repo.delete(doc)
    record_user_audit(
        db,
        current_user,
        action="DOCUMENT_DELETED",
        resource=f"Knowledge Base ({name})",
        details="Deleted document and associated chunks",
    )
    db.commit()
    return {"message": "Document deleted", "id": doc_id}
