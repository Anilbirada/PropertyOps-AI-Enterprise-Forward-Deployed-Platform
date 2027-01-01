"""
Enterprise Webhook Security:
HMAC-SHA256 signature verification, provider validation, and event_id replay protection.
"""
import hashlib
import hmac
import os
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...models import WebhookEvent

SUPPORTED_WEBHOOK_PROVIDERS = {
    "whatsapp",
    "email",
    "crm",
    "erp",
    "document_storage",
    "calendar",
    "ticketing",
}


def get_webhook_secret(provider: str) -> str:
    env_key = f"WEBHOOK_SECRET_{provider.upper()}"
    return os.getenv(env_key) or get_settings().JWT_SECRET_KEY


def compute_webhook_signature(provider: str, raw_body: bytes, secret_override: Optional[str] = None) -> str:
    secret = (secret_override or get_webhook_secret(provider)).encode("utf-8")
    digest = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_and_record_webhook(
    db: Session,
    provider: str,
    raw_body: bytes,
    payload: Dict[str, Any],
    signature_header: str,
    organization_id: Optional[int] = None,
) -> Dict[str, Any]:
    provider_clean = provider.strip().lower()
    if provider_clean not in SUPPORTED_WEBHOOK_PROVIDERS:
        raise ValueError(f"Unsupported webhook provider '{provider_clean}'")

    expected_sig = compute_webhook_signature(provider_clean, raw_body)
    sig_valid = bool(signature_header) and hmac.compare_digest(signature_header.strip(), expected_sig)
    if not sig_valid:
        raise PermissionError("Invalid webhook HMAC-SHA256 signature")

    event_id = str(payload.get("event_id") or payload.get("id") or "").strip()
    if not event_id:
        raise ValueError("Webhook payload must include a non-empty 'event_id'")

    # Replay protection
    existing = (
        db.query(WebhookEvent)
        .filter(WebhookEvent.provider == provider_clean, WebhookEvent.event_id == event_id)
        .first()
    )
    if existing:
        raise LookupError(f"Replay detected: webhook event '{event_id}' for '{provider_clean}' was already processed.")

    evt = WebhookEvent(
        organization_id=organization_id,
        provider=provider_clean,
        event_id=event_id,
        event_type=str(payload.get("event_type") or "delivery_update"),
        signature_valid=True,
        payload_json=payload,
        status="processed",
    )
    db.add(evt)
    db.commit()
    db.refresh(evt)
    return {
        "id": evt.id,
        "provider": evt.provider,
        "event_id": evt.event_id,
        "event_type": evt.event_type,
        "signature_valid": True,
        "status": "processed",
    }
