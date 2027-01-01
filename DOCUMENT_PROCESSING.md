# Document Processing Engine — PropertyOps AI

## Supported Formats & Extractors (`backend/app/services/rag/extractor.py`)
- **PDF** (`pypdf`): Page-by-page extraction with page numbers and heading detection.
- **DOCX** (`python-docx`): Heading-aware section segmentation plus structured table row extraction (`cell1 | cell2`).
- **TXT**: Normalized UTF-8 text with heading detection.
- **CSV** (`csv.reader`): Batched 20-row structured `Header: Value` segments preserving exact row ranges.
- **XLSX** (`openpyxl`): Multi-sheet extraction preserving sheet names and row numbers.

## Validation, Versioning & Background Processing
- `validator.py`: Enforces allowlisted extensions (`pdf`, `docx`, `txt`, `csv`, `xlsx`), matching MIME types, 25 MB max size (`RAG_MAX_UPLOAD_MB`), filename sanitization, and blocks `MZ`/`\x7fELF` executables.
- **Duplicate Detection & Versioning**: SHA-256 `content_hash` prevents duplicate indexing of identical files; re-uploading a modified file with the same name or calling `POST /api/v1/knowledge/documents/{id}/reprocess` increments `version` and atomically replaces chunks (zero duplicate chunks).
- **Idempotent Background Processing (`processor.py`)**: Supports both synchronous and FastAPI `BackgroundTasks` async ingestion (`async_mode=true`) with retry counters and failure status capture (`queued -> processing -> indexed | failed`).
