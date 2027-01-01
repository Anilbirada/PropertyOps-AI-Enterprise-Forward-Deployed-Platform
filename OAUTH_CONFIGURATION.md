# PropertyOps AI — OAuth & Credential Vault Configuration (Phase 7)

## Environment Variables
Configure the following environment variables in `backend/.env` (never commit secrets to Git):

```env
# Dedicated vault key (falls back to JWT_SECRET_KEY if unset)
CREDENTIAL_ENCRYPTION_KEY=<64-char-random-hex>

# Provider Webhook HMAC Secrets
WEBHOOK_SECRET_WHATSAPP=<provider-webhook-secret>
WEBHOOK_SECRET_EMAIL=<provider-webhook-secret>
WEBHOOK_SECRET_CRM=<provider-webhook-secret>
WEBHOOK_SECRET_ERP=<provider-webhook-secret>
WEBHOOK_SECRET_TICKETING=<provider-webhook-secret>
```

## OAuth2 Connectors (CRM, Document Storage, Calendar)
- Store `client_id`, `client_secret`, `access_token`, and `refresh_token` per organization via `PUT /api/v1/integrations/{id}` under `credentials`.
- Each key is encrypted individually in `integration_credentials` (`encrypted_value`, `key_version`, `masked_preview`).
- Re-uploading a credential increments `key_version` without exposing prior secret material.
