# PropertyOps AI — Enterprise Integration Architecture (Phase 7)

## Architecture
- **Connector Engine:** `backend/app/services/integrations/connectors.py`
- **Encrypted Credential Vault:** `backend/app/services/integrations/crypto.py`
  - Secrets are encrypted before database storage into authenticated `v1:<base64(nonce|ciphertext|hmac_sha256)>` envelopes using `CREDENTIAL_ENCRYPTION_KEY` (or server `JWT_SECRET_KEY`).
  - Plain-text secrets are NEVER stored in the database and NEVER returned in API responses (only `masked_preview`, e.g. `****4321`).
- **Idempotency & Zero Duplicate Operations:** Every authorized external execution is keyed by `(organization_id, idempotency_key)` in `external_operation_records`. Re-running with the same key returns the existing `external_ref_id` with `duplicate_prevented: true`.
- **Retries & Error Handling:** Configurable `max_retries` (0–5) handles transient 503 failures and records `retry_count`, `duration_ms`, and `error_message` in `integration_executions`.

## Live vs. Sandbox Transparency
- All 7 connectors ship with explicit `mode: "sandbox" | "live"` and `simulated: boolean` flags.
- Because external SaaS API credentials are not present in local dev/CI, connectors default to **`sandbox` (simulated)** mode and clearly label every UI badge and API response.
- Switching a connector to `live` without valid credentials and `endpoint_url` fails connection testing honestly (`ok: false`) rather than fabricating live success.
