# PropertyOps AI — Monitoring & Observability Security (Phase 8)

1. **Automatic Sensitive-Data Masking (`masking.py`):**
   - Keys matching `password`, `api_key`, `secret`, `token`, `authorization`, `cookie`, `private_key`, `ssn`, `credit_card` are replaced with `[REDACTED]`.
   - Regex scrubbing redacts `Bearer <jwt>`, `sk-...`/`pk_...`/`lf_...` API keys, and email addresses inside free-text trace metadata and error messages.
2. **RBAC & Multi-Tenant Isolation:**
   - All `/api/v1/observability/*` endpoints require `analytics.view` (`403 Forbidden` for unauthorized roles such as `customer`).
   - All traces, evaluation runs, feedback, cost configs, alerts, and incidents are strictly scoped to `current_user.organization_id` (`404 Not Found` across orgs) and protected by PostgreSQL RLS policies (`d5e7a9b3c218`).
3. **Monitoring Outage Isolation:**
   - External telemetry exporter failures (e.g., Langfuse unreachable) are caught gracefully and recorded as `exporter_fallback` metadata without interrupting user traffic.
