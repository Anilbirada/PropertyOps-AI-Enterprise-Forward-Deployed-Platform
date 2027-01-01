import math
import re
from collections import Counter
from typing import Any, List, Optional

from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...models import DocumentChunk, KnowledgeDocument
from .embeddings import cosine_similarity, get_embedding_service

settings = get_settings()

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "when", "where", "who", "how",
    "can", "will", "would", "should", "could", "about", "into", "your", "our",
    "their", "there", "which", "been", "being", "also", "more", "than", "then",
    "they", "them", "these", "those", "does", "did", "all", "any", "per", "use",
}


def tokenize(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-zA-Z0-9]{2,}", text.lower()) if w not in STOPWORDS]


def hybrid_retrieve(
    db: Session,
    organization_id: int,
    query: str,
    top_k: int = 5,
    mode: str = "hybrid",  # hybrid | semantic | keyword
    category: Optional[str] = None,
    file_type: Optional[str] = None,
    document_id: Optional[int] = None,
    min_score: Optional[float] = None,
) -> List[dict[str, Any]]:
    """
    Organization-isolated Hybrid Retrieval + Reranking + Context Deduplication:
    - Semantic score: cosine similarity over stored 384-dim dense vectors
    - Keyword score: normalized BM25/TF-IDF lexical match
    - Reranker: boosts exact phrase & title/section alignment
    """
    threshold = min_score if min_score is not None else settings.RAG_MIN_SIMILARITY

    q = (
        db.query(DocumentChunk, KnowledgeDocument)
        .join(KnowledgeDocument, DocumentChunk.document_id == KnowledgeDocument.id)
        .filter(
            KnowledgeDocument.organization_id == organization_id,
            KnowledgeDocument.status == "indexed",
        )
    )
    if category and category != "all":
        q = q.filter(KnowledgeDocument.category == category)
    if file_type and file_type != "all":
        q = q.filter(KnowledgeDocument.file_type == file_type.lower())
    if document_id is not None:
        q = q.filter(KnowledgeDocument.id == document_id)

    rows = q.all()
    if not rows:
        return []

    embedder = get_embedding_service()
    query_vec = embedder.embed_query(query)
    q_tokens = tokenize(query)
    q_lower = query.lower().strip()

    # Build IDF corpus for keyword scoring
    N = len(rows)
    df: Counter = Counter()
    row_tokens = []
    for chunk, doc in rows:
        toks = tokenize(f"{doc.title} {chunk.section_title} {chunk.content}")
        row_tokens.append(toks)
        for t in set(toks):
            df[t] += 1

    candidates: List[dict[str, Any]] = []
    for (chunk, doc), toks in zip(rows, row_tokens):
        # 1. Semantic similarity
        chunk_vec = chunk.embedding_vector if isinstance(chunk.embedding_vector, list) else []
        if not chunk_vec or len(chunk_vec) != embedder.dimensions:
            chunk_vec = embedder.embed_query(chunk.content)
        sem_score = cosine_similarity(query_vec, chunk_vec)

        # 2. Keyword TF-IDF score normalized to [0, 1]
        kw_raw = 0.0
        matched_terms = 0
        if q_tokens and toks:
            tf = Counter(toks)
            for qt in q_tokens:
                if qt in tf:
                    matched_terms += 1
                    idf = math.log((N + 1) / (df[qt] + 1)) + 1.0
                    kw_raw += (1.0 + math.log(tf[qt])) * idf
                else:
                    for tok in tf:
                        if len(qt) >= 4 and (tok.startswith(qt) or qt.startswith(tok)):
                            matched_terms += 1
                            kw_raw += 0.4
                            break
        term_coverage = (matched_terms / len(q_tokens)) if q_tokens else 0.0
        kw_score = min(1.0, (kw_raw / (len(q_tokens) * 3.0 + 1.5)) * 0.65 + term_coverage * 0.35) if q_tokens else 0.0

        # 3. Combine by retrieval mode
        if mode == "semantic":
            combined = sem_score
        elif mode == "keyword":
            combined = kw_score
        else:
            combined = (0.55 * sem_score) + (0.45 * kw_score)

        # 4. Lightweight cross-signal reranker (title/section alignment + exact phrase boost)
        rerank_bonus = 0.0
        haystack_lower = f"{doc.title} {chunk.section_title} {chunk.content}".lower()
        if q_lower and len(q_lower) >= 6 and q_lower in haystack_lower:
            rerank_bonus += 0.14
        if q_tokens and any(qt in doc.title.lower() for qt in q_tokens):
            rerank_bonus += 0.05
        final_score = min(0.99, round(combined + rerank_bonus, 4))

        if final_score >= threshold:
            snippet = chunk.content[:280] + ("..." if len(chunk.content) > 280 else "")
            candidates.append(
                {
                    "chunk_id": chunk.id,
                    "doc_id": doc.id,
                    "title": doc.title,
                    "filename": doc.filename,
                    "file_type": doc.file_type,
                    "category": doc.category,
                    "page": chunk.page_number,
                    "section": chunk.section_title,
                    "source_location": chunk.source_location or f"Page {chunk.page_number}",
                    "snippet": snippet,
                    "full_content": chunk.content,
                    "semantic_score": round(sem_score, 4),
                    "keyword_score": round(kw_score, 4),
                    "score": final_score,
                    "content_hash": chunk.content_hash,
                }
            )

    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Context deduplication (remove duplicate chunk content hashes)
    deduped: List[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    for item in candidates:
        h = item["content_hash"] or item["snippet"][:100]
        if h in seen_hashes:
            continue
        seen_hashes.add(h)
        deduped.append(item)
        if len(deduped) >= top_k:
            break

    return deduped
