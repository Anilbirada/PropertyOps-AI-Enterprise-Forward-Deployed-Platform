from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..ai.rag import chunk_pages, extract_text_from_bytes, retrieve_relevant_chunks
from ..auth import get_current_user
from ..database import get_db
from ..models import AuditLog, DocumentChunk, KnowledgeDocument, User
from ..schemas import KnowledgeDocumentOut

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.get("")
def list_documents(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(KnowledgeDocument)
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

    total = q.count()
    items = (
        q.order_by(KnowledgeDocument.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [KnowledgeDocumentOut.model_validate(d) for d in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/upload", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: str = Form(default="SOP & Operations"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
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
                document_id=doc.id,
                chunk_index=ch["chunk_index"],
                content=ch["content"],
                page_number=ch["page_number"],
                token_count=ch["token_count"],
            )
        )

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="DOCUMENT_UPLOADED",
            resource=f"Knowledge Base ({doc.filename})",
            details=f"Extracted and indexed {len(chunks)} RAG chunks ({category})",
        )
    )
    db.commit()
    db.refresh(doc)
    return KnowledgeDocumentOut.model_validate(doc)


@router.get("/search")
def search_knowledge(
    query: str = Query(..., min_length=2),
    top_k: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = retrieve_relevant_chunks(db, query, top_k=top_k)
    return {"query": query, "results": results, "count": len(results)}


@router.delete("/{doc_id}")
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    name = doc.filename
    db.delete(doc)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="DOCUMENT_DELETED",
            resource=f"Knowledge Base ({name})",
            details="Removed document and associated RAG chunks",
        )
    )
    db.commit()
    return {"message": "Document deleted", "id": doc_id}
