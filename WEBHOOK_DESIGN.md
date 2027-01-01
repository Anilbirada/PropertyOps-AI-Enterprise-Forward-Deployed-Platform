# PropertyOps AI — Webhook Security & Replay Protection Design (Phase 7)

## Endpoint
`POST /api/v1/webhooks/{provider}`

Supported providers: `whatsapp`, `email`, `crm`, `erp`, `document_storage`, `calendar`, `ticketing`.

## Verification Pipeline (`backend/app/services/integrations/webhooks.py`)
1. **Provider Allow-List:** Rejects unknown providers (`400 Bad Request`).
2. **HMAC-SHA256 Signature Verification:** Computes `sha256=<hex>` over the exact raw request body using `WEBHOOK_SECRET_<PROVIDER>` and compares via constant-time `hmac.compare_digest` against the `X-Webhook-Signature` header (`401 Unauthorized` on mismatch).
3. **Replay Protection:** Enforces `UniqueConstraint("provider", "event_id")` on `webhook_events`. Replaying a previously processed `event_id` returns `409 Conflict`.
4. **Audit Persistence:** Stores `organization_id`, `provider`, `event_id`, `event_type`, `signature_valid`, `payload_json`, and `status` in `webhook_events`.
