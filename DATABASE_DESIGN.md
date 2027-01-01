# Database Design — PropertyOps AI Enterprise Platform

## 1. Multi-Tenant Isolation Model

Every operational, AI, workflow, governance, and audit table carries a non-null `organization_id` foreign key referencing `organizations.id` (`ON DELETE CASCADE`) with dedicated single and composite indexes (e.g., `(organization_id, status)`). All queries are scoped by `current_user.organization_id` through `TenantRepository`.

## 2. Core Tables (17 Core + Supporting Tables)

| # | Table | Purpose | Key Constraints & Indexes |
|---|---|---|---|
| 1 | `organizations` | Tenant root & security/approval policies | `slug` unique, `CheckConstraint` on timeout, spend threshold, retention |
| 2 | `users` | Authenticated platform users | `email` unique, `organization_id` FK, `role_id` FK, `ix_users_org_role` |
| 3 | `roles` | RBAC role definitions | `name` unique |
| 4 | `permissions` | Granular `resource:action` permissions | `code` unique; linked via `role_permissions` (`uq_role_permission`) |
| 5 | `customers` | Enterprise REIT/client accounts | `uq_customers_org_email`, non-negative `portfolio_value` & `properties_count` |
| 6 | `properties` | Managed commercial/industrial/residential assets | `uq_properties_org_code`, `occupancy_rate` 0–100, non-negative revenue |
| 7 | `property_documents` | Leases, inspections, and asset documents | `organization_id` FK, `property_id` FK (`ON DELETE CASCADE`) |
| 8 | `maintenance_tickets` | Support & maintenance requests | `uq_tickets_org_number`, non-negative `estimated_cost`, `ix_tickets_org_status_priority` |
| 9 | `ai_conversations` | Multi-turn AI Assistant sessions (+ `ai_messages`) | `organization_id` FK, `user_id` FK, `ix_aiconv_org_status` |
| 10 | `ai_agents` | 5 specialized enterprise AI agents | `uq_agents_org_slug`, `ix_agents_org_status` |
| 11 | `agent_executions` | LangGraph-style execution traces | `organization_id` FK, `agent_id` FK (`ON DELETE CASCADE`) |
| 12 | `workflows` | Configurable operational automation graphs | `organization_id` FK, `ix_workflows_org_status` |
| 13 | `workflow_executions` | Historical workflow run logs | `workflow_id` FK, optional `approval_id` FK |
| 14 | `approval_requests` | Human-in-the-loop governance queue | Non-negative `amount`, JSON `audit_trail`, `ix_approvals_org_status` |
| 15 | `integrations` | CRM, ERP, Email, WhatsApp, S3, BMS connectors | `uq_integrations_org_slug` |
| 16 | `notifications` | User & org-wide operational alerts | `ix_notifications_org_user_read` |
| 17 | `audit_logs` | Immutable enterprise compliance log | `ix_audit_org_created`, indexed `action` |

**Supporting & Phase 3 Security Tables:** `role_permissions`, `organization_role_permissions` (per-tenant permission overrides), `revoked_tokens` (JWT `jti` revocation), `user_sessions` (active/revoked sessions), `login_history` (successful & failed login audit), `knowledge_documents`, `document_chunks`, and `ai_messages`.

## 3. PostgreSQL Row-Level Security (RLS) & Migrations (Alembic)

All schema changes are managed with Alembic (`backend/alembic.ini` and `backend/migrations/`):
- `010ed0710345_initial_enterprise_schema.py` — Creates the 17+ core multi-tenant tables, FKs, constraints, and indexes.
- `a9f3c2d81e40_phase3_auth_rbac_rls.py` — Adds `user_sessions`, `login_history`, `organization_role_permissions`, `users.failed_login_attempts`, `users.locked_until`, `maintenance_tickets.created_by_user_id`, and enables PostgreSQL **Row-Level Security (`ENABLE ROW LEVEL SECURITY`)** with `tenant_isolation_<table>` policies on all tenant-scoped tables.

```bash
cd backend
alembic upgrade head
```
