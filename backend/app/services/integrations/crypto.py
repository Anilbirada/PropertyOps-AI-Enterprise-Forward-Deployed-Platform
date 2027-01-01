"""
Enterprise Credential Vault Encryption & Masking.
Secrets are NEVER stored in plain text in the database and NEVER returned unmasked via API.
Uses authenticated HMAC-SHA256 + SHA-256 CTR stream encryption derived from server JWT_SECRET_KEY
(or CREDENTIAL_ENCRYPTION_KEY if configured).
"""
import base64
import hashlib
import hmac
import os
from ...core.config import get_settings


def _master_key() -> bytes:
    settings = get_settings()
    raw = os.getenv("CREDENTIAL_ENCRYPTION_KEY") or settings.JWT_SECRET_KEY
    return hashlib.sha256(f"propertyops-vault-v1:{raw}".encode("utf-8")).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_secret(plaintext: str) -> str:
    """Encrypts plaintext secret into authenticated base64 envelope: v1:<b64(nonce|ciphertext|mac)>."""
    key = _master_key()
    nonce = os.urandom(16)
    pt = plaintext.encode("utf-8")
    stream = _keystream(key, nonce, len(pt))
    ct = bytes(a ^ b for a, b in zip(pt, stream))
    mac = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(nonce + ct + mac).decode("ascii")
    return f"v1:{token}"


def decrypt_secret(envelope: str) -> str:
    """Verifies HMAC tag and decrypts a v1 secret envelope."""
    if not envelope.startswith("v1:"):
        raise ValueError("Invalid encrypted credential envelope")
    raw = base64.urlsafe_b64decode(envelope[3:].encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Corrupted encrypted credential envelope")
    nonce, ct, mac = raw[:16], raw[16:-32], raw[-32:]
    key = _master_key()
    expected_mac = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError("Credential integrity check failed")
    stream = _keystream(key, nonce, len(ct))
    pt = bytes(a ^ b for a, b in zip(ct, stream))
    return pt.decode("utf-8")


def mask_secret(plaintext: str) -> str:
    """Returns a non-reversible masked preview (e.g. '****9a3f')."""
    s = plaintext.strip()
    if len(s) <= 4:
        return "****"
    return f"****{s[-4:]}"
