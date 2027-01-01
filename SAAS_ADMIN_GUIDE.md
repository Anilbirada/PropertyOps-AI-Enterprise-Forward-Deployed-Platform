# PropertyOps AI — Platform Super Admin SaaS Guide (Phase 12)

Platform-wide SaaS billing endpoints require role `platform_super_admin`:
- `GET /api/v1/admin/subscriptions` — Review all organization subscriptions, plans, cycles, and statuses.
- `GET /api/v1/admin/revenue` — View collected sandbox revenue, succeeded payments, and failed payments.
- `GET /api/v1/admin/usage` — Compare aggregate upstream provider costs against commercial usage charges.

Organization admins (`org_admin`) receive `403 Forbidden` on these endpoints and can only inspect their own organization under `/api/v1/billing/*`.
