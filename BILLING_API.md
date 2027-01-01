# PropertyOps AI — SaaS Billing REST API Reference (Phase 12)

- **Plans:** `GET /api/v1/billing/plans`
- **Subscriptions:** `GET /api/v1/billing/subscription`, `POST /api/v1/billing/subscriptions`, `POST /api/v1/billing/subscriptions/upgrade`, `/downgrade`, `/cancel`, `/renew`, `/suspend`
- **Entitlements:** `GET /api/v1/billing/entitlements/{entitlement_key}`
- **Usage Metering:** `GET /api/v1/billing/usage`, `GET /api/v1/billing/usage/history`, `POST /api/v1/billing/usage/record`
- **Payments:** `POST /api/v1/billing/payments`, `GET /api/v1/billing/payments`, `GET /api/v1/billing/payments/{id}`
- **Invoices:** `GET /api/v1/billing/invoices`, `GET /api/v1/billing/invoices/{id}`, `GET /api/v1/billing/invoices/{id}/download`
- **Webhooks:** `POST /api/v1/webhooks/payments/{provider}`
- **Platform Super Admin:** `GET /api/v1/admin/subscriptions`, `GET /api/v1/admin/revenue`, `GET /api/v1/admin/usage`
