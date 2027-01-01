"""
Sensitive-Data Masking for Traces, Logs, and Observability Payloads.
Never logs passwords, API keys, JWTs, authorization headers, or raw secrets.
"""
import re
from typing import Any

SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "authorization",
    "cookie",
    "x-api-key",
    "client_secret",
    "private_key",
    "token",
    "ssn",
    "credit_card",
}

_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_SK_RE = re.compile(r"\b(sk-[A-Za-z0-9_\-]{8,}|pk_[A-Za-z0-9_\-]{8,}|lf_[A-Za-z0-9_\-]{8,})\b")
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]{2})[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def mask_string(value: str) -> str:
    s = _BEARER_RE.sub("Bearer [REDACTED]", value)
    s = _SK_RE.sub("[REDACTED_KEY]", s)
    s = _EMAIL_RE.sub(r"\1***@\2", s)
    return s


def mask_sensitive_data(obj: Any) -> Any:
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if str(k).lower().strip() in SENSITIVE_KEYS:
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = mask_sensitive_data(v)
        return cleaned
    if isinstance(obj, list):
        return [mask_sensitive_data(x) for x in obj]
    if isinstance(obj, str):
        return mask_string(obj)
    return obj
