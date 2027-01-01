# PropertyOps AI — Approval Security & Governance Controls (Phase 7)

1. **Backend-Only Authorization Boundary:** All approval decisions enforce `require_permissions("approvals.manage")` plus category-level `allowed_roles` checks on the server. Frontend controls are strictly informational.
2. **Separation of Duties (Anti-Self-Approval):** When `prevent_self_approval=True` (default for 9 of 10 categories), any attempt by `requested_by_user_id` to approve their own request is rejected with `403 Forbidden`.
3. **Expiration Enforcement:** Expired requests (`expires_at < now`) are automatically transitioned to `expired`, recorded in `approval_history`, and blocked from execution (`409 Conflict`).
4. **Duplicate Processing Prevention:** Already `approved`, `rejected`, or `expired` requests cannot be reprocessed (`400 Bad Request`).
5. **Organization Tenant Isolation:** All approval lookups, history, comments, and workflow resumes filter strictly by `current_user.organization_id` (`404 Not Found` across organizations) and are protected by PostgreSQL RLS policies.
6. **AI Agent Non-Bypass:** Phase 5 AI agents and Phase 6 workflows can only create proposed actions and pause at `approval_required`; they cannot invoke `approve` or dispatch external operations autonomously.
