import io
import math
import re
from collections import Counter
from typing import Any, List, Tuple

from sqlalchemy.orm import Session

from ..models import DocumentChunk, KnowledgeDocument


STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "when", "where", "who", "how",
    "can", "will", "would", "should", "could", "about", "into", "your", "our",
    "their", "there", "which", "been", "being", "also", "more", "than", "then",
    "they", "them", "these", "those", "does", "did", "all", "any", "per", "use",
}


def tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z0-9]{2,}", text.lower())
    return [w for w in words if w not in STOPWORDS]


def extract_text_from_bytes(filename: str, content_bytes: bytes) -> List[Tuple[int, str]]:
    """Returns list of (page_number, page_text)."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    if ext == "pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content_bytes))
            pages = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((idx, txt))
            if pages:
                return pages
        except Exception:
            pass
    # Fallback plain text decoding
    try:
        decoded = content_bytes.decode("utf-8", errors="replace").strip()
    except Exception:
        decoded = ""
    if not decoded:
        decoded = f"Uploaded enterprise document: {filename}. Indexed for operational retrieval."
    return [(1, decoded)]


def chunk_pages(pages: List[Tuple[int, str]], chunk_size: int = 650, overlap: int = 100) -> List[dict[str, Any]]:
    chunks: List[dict[str, Any]] = []
    chunk_idx = 0
    for page_num, text in pages:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            continue
        start = 0
        while start < len(cleaned):
            end = min(len(cleaned), start + chunk_size)
            slice_text = cleaned[start:end].strip()
            if slice_text:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "page_number": page_num,
                        "content": slice_text,
                        "token_count": len(slice_text.split()),
                    }
                )
                chunk_idx += 1
            if end >= len(cleaned):
                break
            start = max(0, end - overlap)
    return chunks


def retrieve_relevant_chunks(db: Session, query: str, top_k: int = 4) -> List[dict[str, Any]]:
    """TF-IDF cosine-like retrieval across indexed KnowledgeDocument chunks."""
    q_tokens = tokenize(query)
    all_chunks = (
        db.query(DocumentChunk, KnowledgeDocument)
        .join(KnowledgeDocument, DocumentChunk.document_id == KnowledgeDocument.id)
        .filter(KnowledgeDocument.status == "indexed")
        .all()
    )
    if not all_chunks:
        return []

    # Compute document frequency
    N = len(all_chunks)
    df: Counter = Counter()
    chunk_tokens_list = []
    for chunk, doc in all_chunks:
        tokens = tokenize(f"{doc.title} {doc.category} {chunk.content}")
        chunk_tokens_list.append(tokens)
        for t in set(tokens):
            df[t] += 1

    scored = []
    for (chunk, doc), tokens in zip(all_chunks, chunk_tokens_list):
        if not tokens:
            continue
        tf = Counter(tokens)
        score = 0.0
        for qt in q_tokens:
            if qt in tf:
                idf = math.log((N + 1) / (df[qt] + 1)) + 1.0
                score += (1 + math.log(tf[qt])) * idf
            else:
                # Partial prefix bonus for enterprise terms (e.g. "lease" matching "leasing")
                for tok in tf:
                    if tok.startswith(qt) or qt.startswith(tok):
                        score += 0.35
                        break
        if score > 0:
            normalized = min(0.99, round(0.55 + (score / (len(q_tokens) * 4.0 + 3.0)) * 0.44, 2))
            snippet = chunk.content[:260] + ("..." if len(chunk.content) > 260 else "")
            scored.append(
                {
                    "doc_id": doc.id,
                    "title": doc.title,
                    "category": doc.category,
                    "page": chunk.page_number,
                    "snippet": snippet,
                    "full_content": chunk.content,
                    "score": normalized,
                }
            )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
