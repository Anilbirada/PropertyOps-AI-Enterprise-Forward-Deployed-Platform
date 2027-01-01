# PropertyOps AI — Billing & Invoicing Architecture (Phase 12)

- **Billing Accounts:** Stores legal entity name, billing email, tax ID, currency, and address per organization.
- **Invoices (`invoice_records`):** Auto-generated on every succeeded payment with unique `invoice_number` (`INV-<org>-<hex>`), line items, subtotal, tax, total, and explicit `mode` (`sandbox` / `live`).
- **Authorized Downloads:** `GET /api/v1/billing/invoices/{id}/download` enforces `settings.manage` and `organization_id` isolation (`404 Not Found` across orgs).
