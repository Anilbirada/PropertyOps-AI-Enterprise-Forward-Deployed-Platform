# PropertyOps AI — Payment Provider Integration (Phase 12)

## Supported Adapter Targets
- **Stripe** (global USD/EUR/GBP SaaS markets)
- **Razorpay** (India / APAC INR markets)

## Sandbox vs. Production Mode
- **Default (`mode="sandbox"`, `simulated=True`):** All payment intents, transactions (`sbx_<provider>_<hex>`), invoices, and renewal failures run safely in sandbox mode. Zero live charges are attempted without real provider credentials.
- **Webhook Security:** `POST /api/v1/webhooks/payments/{provider}` verifies constant-time HMAC-SHA256 `X-Payment-Signature` headers (`401` on mismatch) and blocks replayed `event_id` values (`409 Conflict`).
- **PCI Hygiene:** Raw card numbers, CVVs, and expiry dates are never accepted or stored.
