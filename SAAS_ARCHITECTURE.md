# PropertyOps AI — Commercial SaaS Architecture (Phase 12)

Extends Phases 1–11 into a commercial-ready, multi-tenant SaaS platform with zero rebuilds:
- **Plans & Entitlements:** `subscription_plans`, `plan_entitlements` (Starter, Professional, Business, Enterprise).
- **Subscription Lifecycle:** `organization_subscriptions`, `subscription_history` (`trial` -> `active` -> `past_due` -> `suspended` / `cancelled` / `expired`).
- **Billing & Payments:** `billing_accounts`, `payment_records`, `invoice_records`, `payment_webhook_events` (sandbox adapter for Stripe/Razorpay, HMAC-SHA256 webhooks, zero raw card data).
- **Usage Metering:** `usage_events` (unique `(organization_id, event_id)`), `monthly_usage_summaries`.
- **Database Migration:** Alembic revision `f8b2d4e6a130_phase12_saas_billing.py` with PostgreSQL RLS policies on all 8 tenant-scoped billing tables.
- **UI:** Customer Billing & Subscription Dashboard at `/billing`.
