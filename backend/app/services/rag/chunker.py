import hashlib
import re
from typing import Any, List

from ...core.config import get_settings
from .extractor import ExtractedSegment

settings = get_settings()


def chunk_segments(
    segments: List[ExtractedSegment],
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> List[dict[str, Any]]:
    """Splits extracted document segments into overlapping chunks with full location metadata."""
    c_size = chunk_size or settings.RAG_CHUNK_SIZE
    c_overlap = min(overlap if overlap is not None else settings.RAG_CHUNK_OVERLAP, max(0, c_size // 3))

    chunks: List[dict[str, Any]] = []
    chunk_idx = 0

    for seg in segments:
        cleaned = re.sub(r"[ \t]+", " ", seg.text).strip()
        if not cleaned:
            continue

        start = 0
        while start < len(cleaned):
            end = min(len(cleaned), start + c_size)
            # Snap to sentence or word boundary when not at end of segment
            if end < len(cleaned):
                boundary = max(cleaned.rfind(". ", start, end), cleaned.rfind("\n", start, end))
                if boundary > start + int(c_size * 0.5):
                    end = boundary + 1

            slice_text = cleaned[start:end].strip()
            if slice_text:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "page_number": seg.page_number,
                        "section_title": seg.section_title,
                        "source_location": seg.source_location,
                        "content": slice_text,
                        "token_count": len(slice_text.split()),
                        "content_hash": hashlib.sha256(slice_text.encode("utf-8")).hexdigest(),
                        "metadata_json": dict(seg.metadata),
                    }
                )
                chunk_idx += 1

            if end >= len(cleaned):
                break
            start = max(start + 1, end - c_overlap)

    return chunks
