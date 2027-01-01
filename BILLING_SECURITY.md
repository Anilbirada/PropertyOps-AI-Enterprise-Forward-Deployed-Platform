# PropertyOps AI — Billing & Payment Security (Phase 12)

1. **Backend-Only Entitlement Enforcement:** Frontend upgrade badges are advisory; entitlement decisions are computed server-side from PostgreSQL.
2. **Payment Idempotency:** `UniqueConstraint("organization_id", "idempotency_key")` and unique `provider_tx_id` prevent double charging.
3. **Webhook Signature & Replay Defense:** Constant-time HMAC-SHA256 verification (`401`) and `UniqueConstraint("provider", "event_id")` (`409`).
4. **Cross-Tenant Billing Isolation:** All invoices, payments, subscriptions, and usage records filter by `current_user.organization_id` (`404` across orgs) and are protected by PostgreSQL RLS policies (`f8b2d4e6a130`).
5. **Super Admin Restriction:** `/api/v1/admin/subscriptions`, `/api/v1/admin/revenue`, and `/api/v1/admin/usage` strictly require `platform_super_admin` (`403` for `org_admin` and below).
