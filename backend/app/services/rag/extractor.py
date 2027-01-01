import csv
import io
import re
from dataclasses import dataclass, field
from typing import Any, List


@dataclass
class ExtractedSegment:
    page_number: int
    section_title: str
    source_location: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def clean_text(raw: str) -> str:
    """Normalizes whitespace, removes null bytes and non-printable control characters."""
    cleaned = raw.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def detect_section_heading(text: str, fallback: str = "General") -> str:
    for line in text.split("\n")[:5]:
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            return s.lstrip("#").strip()[:180]
        if len(s) <= 90 and (s.isupper() or s.endswith(":") or re.match(r"^(Section|Article|Clause|\d+\.)\s+", s, re.I)):
            return s.rstrip(":")[:180]
    return fallback


def _extract_pdf(content_bytes: bytes) -> List[ExtractedSegment]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content_bytes))
    segments: List[ExtractedSegment] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = clean_text(page.extract_text() or "")
        if txt:
            sec = detect_section_heading(txt, fallback=f"Page {idx}")
            segments.append(
                ExtractedSegment(
                    page_number=idx,
                    section_title=sec,
                    source_location=f"Page {idx}",
                    text=txt,
                    metadata={"format": "pdf", "page": idx},
                )
            )
    if not segments:
        # Fallback if a minimal/text-encoded PDF stream was provided
        decoded = clean_text(content_bytes.decode("utf-8", errors="ignore"))
        if decoded:
            segments.append(
                ExtractedSegment(1, "Document Body", "Page 1", decoded, {"format": "pdf", "page": 1})
            )
    return segments


def _extract_docx(content_bytes: bytes) -> List[ExtractedSegment]:
    from docx import Document

    doc = Document(io.BytesIO(content_bytes))
    segments: List[ExtractedSegment] = []
    current_heading = "Overview"
    buffer: List[str] = []
    section_idx = 1

    def flush_buf():
        nonlocal section_idx
        joined = clean_text("\n".join(buffer))
        if joined:
            segments.append(
                ExtractedSegment(
                    page_number=section_idx,
                    section_title=current_heading,
                    source_location=f"Section {section_idx}: {current_heading}",
                    text=joined,
                    metadata={"format": "docx", "section": current_heading},
                )
            )
            section_idx += 1
        buffer.clear()

    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading" in style_name:
            flush_buf()
            current_heading = txt[:180]
        else:
            buffer.append(txt)
    flush_buf()

    # Extract tables
    for t_idx, table in enumerate(doc.tables, start=1):
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            segments.append(
                ExtractedSegment(
                    page_number=section_idx,
                    section_title=f"Table {t_idx}",
                    source_location=f"DOCX Table {t_idx}",
                    text=clean_text("\n".join(rows_txt)),
                    metadata={"format": "docx", "table_index": t_idx},
                )
            )
            section_idx += 1

    return segments


def _extract_csv(content_bytes: bytes) -> List[ExtractedSegment]:
    text = content_bytes.decode("utf-8", errors="replace")
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        return []
    headers = [h.strip() for h in reader[0]]
    rows = reader[1:]
    segments: List[ExtractedSegment] = []
    batch_size = 20
    for start in range(0, max(1, len(rows)), batch_size):
        batch = rows[start : start + batch_size]
        lines = []
        for r_offset, row in enumerate(batch, start=start + 1):
            pairs = [
                f"{headers[i] if i < len(headers) else f'Col{i+1}'}: {val.strip()}"
                for i, val in enumerate(row)
                if val.strip()
            ]
            if pairs:
                lines.append(f"Row {r_offset} — " + "; ".join(pairs))
        if lines:
            page_idx = (start // batch_size) + 1
            segments.append(
                ExtractedSegment(
                    page_number=page_idx,
                    section_title=f"CSV Rows {start + 1}-{start + len(batch)}",
                    source_location=f"CSV Rows {start + 1}-{start + len(batch)}",
                    text=clean_text("\n".join(lines)),
                    metadata={"format": "csv", "row_start": start + 1, "row_end": start + len(batch)},
                )
            )
    return segments


def _extract_xlsx(content_bytes: bytes) -> List[ExtractedSegment]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(content_bytes), data_only=True, read_only=True)
    segments: List[ExtractedSegment] = []
    page_idx = 1
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        all_rows = list(ws.iter_rows(values_only=True))
        if not all_rows:
            continue
        headers = [str(h).strip() if h is not None else f"Col{i+1}" for i, h in enumerate(all_rows[0])]
        lines = []
        for r_num, row in enumerate(all_rows[1:], start=2):
            pairs = [
                f"{headers[i] if i < len(headers) else f'Col{i+1}'}: {str(val).strip()}"
                for i, val in enumerate(row)
                if val is not None and str(val).strip()
            ]
            if pairs:
                lines.append(f"Row {r_num} — " + "; ".join(pairs))
        if lines:
            segments.append(
                ExtractedSegment(
                    page_number=page_idx,
                    section_title=f"Sheet: {sheet_name}",
                    source_location=f"Sheet '{sheet_name}'",
                    text=clean_text("\n".join(lines)),
                    metadata={"format": "xlsx", "sheet": sheet_name, "row_count": len(lines)},
                )
            )
            page_idx += 1
    wb.close()
    return segments


def _extract_txt(content_bytes: bytes) -> List[ExtractedSegment]:
    raw = clean_text(content_bytes.decode("utf-8", errors="replace"))
    if not raw:
        return []
    sec = detect_section_heading(raw, fallback="Document Body")
    return [
        ExtractedSegment(
            page_number=1,
            section_title=sec,
            source_location="Page 1",
            text=raw,
            metadata={"format": "txt", "page": 1},
        )
    ]


def extract_document_segments(file_type: str, content_bytes: bytes) -> List[ExtractedSegment]:
    ft = file_type.lower().strip(".")
    if ft == "pdf":
        return _extract_pdf(content_bytes)
    if ft == "docx":
        return _extract_docx(content_bytes)
    if ft == "csv":
        return _extract_csv(content_bytes)
    if ft == "xlsx":
        return _extract_xlsx(content_bytes)
    return _extract_txt(content_bytes)
