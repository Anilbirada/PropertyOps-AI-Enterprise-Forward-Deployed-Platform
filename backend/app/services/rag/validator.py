import hashlib
import os
import re
import uuid
from dataclasses import dataclass

from ...core.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "csv", "xlsx"}

ALLOWED_MIME_BY_EXT = {
    "pdf": {"application/pdf", "application/octet-stream"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
        "application/zip",
    },
    "txt": {"text/plain", "text/markdown", "application/octet-stream"},
    "csv": {"text/csv", "text/plain", "application/csv", "application/vnd.ms-excel", "application/octet-stream"},
    "xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
        "application/zip",
    },
}


class FileValidationError(ValueError):
    """Raised when an uploaded document violates security, type, or size policy."""


@dataclass
class ValidatedUpload:
    safe_filename: str
    file_type: str
    mime_type: str
    file_size: int
    content_hash: str


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "document.txt")
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("._")
    return safe or "document.txt"


def validate_uploaded_file(
    filename: str,
    content_bytes: bytes,
    content_type: str | None = None,
    max_mb: int | None = None,
) -> ValidatedUpload:
    if not content_bytes:
        raise FileValidationError("Uploaded file is empty.")

    safe_name = sanitize_filename(filename)
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file type '.{ext}'. Allowed formats: PDF, DOCX, TXT, CSV, XLSX."
        )

    limit_mb = max_mb if max_mb is not None else settings.RAG_MAX_UPLOAD_MB
    max_bytes = limit_mb * 1024 * 1024
    if len(content_bytes) > max_bytes:
        raise FileValidationError(
            f"File exceeds maximum allowed size of {limit_mb} MB."
        )

    mime = (content_type or "application/octet-stream").split(";")[0].strip().lower()
    if mime not in ALLOWED_MIME_BY_EXT[ext]:
        raise FileValidationError(
            f"MIME type '{mime}' does not match file extension '.{ext}'."
        )

    # Reject executable headers disguised as documents
    if content_bytes[:2] == b"MZ" or content_bytes[:4] == b"\x7fELF":
        raise FileValidationError("Executable binary content is strictly prohibited.")

    content_hash = hashlib.sha256(content_bytes).hexdigest()
    return ValidatedUpload(
        safe_filename=safe_name,
        file_type=ext,
        mime_type=mime,
        file_size=len(content_bytes),
        content_hash=content_hash,
    )


def save_uploaded_bytes(organization_id: int, safe_filename: str, content_bytes: bytes) -> str:
    """Persists uploaded bytes in an isolated per-organization storage directory (never executed)."""
    org_dir = os.path.join(settings.RAG_UPLOAD_DIR, f"org_{organization_id}")
    os.makedirs(org_dir, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex[:12]}_{safe_filename}"
    full_path = os.path.join(org_dir, stored_name)
    with open(full_path, "wb") as f:
        f.write(content_bytes)
    return full_path
