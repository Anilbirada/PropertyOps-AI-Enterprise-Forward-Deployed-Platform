"""Backwards-compatible facade re-exporting Phase 4 RAG services."""
from .rag.chunker import chunk_segments
from .rag.embeddings import get_embedding_service
from .rag.extractor import ExtractedSegment, extract_document_segments
from .rag.retriever import hybrid_retrieve


def chunk_pages(pages, chunk_size: int = 650, overlap: int = 100):
    segs = [
        ExtractedSegment(
            page_number=p_num,
            section_title=f"Page {p_num}",
            source_location=f"Page {p_num}",
            text=txt,
            metadata={"page": p_num},
        )
        for p_num, txt in pages
    ]
    return chunk_segments(segs, chunk_size=chunk_size, overlap=overlap)


def retrieve_relevant_chunks(db, organization_id: int, query: str, top_k: int = 4):
    return hybrid_retrieve(db, organization_id, query, top_k=top_k, mode="hybrid")
