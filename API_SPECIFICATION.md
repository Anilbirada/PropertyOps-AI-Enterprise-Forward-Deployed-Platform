# API Specification — PropertyOps AI (`/api/v1`)

All protected endpoints require `Authorization: Bearer <access_token>` and enforce organization-level tenant isolation and RBAC permissions. Interactive OpenAPI documentation is available at `/docs` and `/redoc`.

## Health
- `GET /api/v1/health` — Service health, version, environment.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register user (Argon2id hashing, optional isolated org creation); returns `access_token`, `refresh_token`, `session_id`, and `user` (with `permissions[]`); sets `HttpOnly`/`SameSite=Lax` refresh & CSRF cookies.
- `POST /api/v1/auth/login` — Authenticate with brute-force lockout protection (`423`), disabled-account check (`403`), and `login_history` logging.
- `POST /api/v1/auth/refresh` — Validate & rotate refresh token (with CSRF double-submit check for cookie auth).
- `POST /api/v1/auth/logout` — Revoke access token, refresh token, and parent session.
- `GET /api/v1/auth/me`, `PUT /api/v1/auth/profile`, `POST /api/v1/auth/change-password`.
- `GET /api/v1/auth/sessions`, `DELETE /api/v1/auth/sessions/{session_id}` — List and remotely revoke active sessions.
- `GET /api/v1/auth/login-history` — View user's login attempts and failure reasons.
- `POST /api/v1/auth/forgot-password` & `POST /api/v1/auth/reset-password`.

## Executive Dashboard (`/api/v1/dashboard`)
- `GET /api/v1/dashboard/overview` — Live DB-aggregated KPIs, property revenue chart, AI agent execution metrics, and recent activity.
- `GET /api/v1/dashboard/activities` — Recent audit activities and workflow executions.

## Customers (`/api/v1/customers`)
- `GET /api/v1/customers` — Paginated listing (`page`, `page_size`, `search`, `status`, `segment`).
- `POST /api/v1/customers` — Create enterprise customer (`customers:write`).
- `GET /api/v1/customers/{id}` — Retrieve customer by ID within tenant.
- `PUT /api/v1/customers/{id}` — Update customer (`customers:write`).
- `DELETE /api/v1/customers/{id}` — Delete customer (`customers:write`).

## Properties (`/api/v1/properties`)
- `GET /api/v1/properties` — Paginated property portfolio with attached `property_documents`.
- `POST /api/v1/properties` — Register property (`properties:write`).
- `GET /api/v1/properties/{id}` — Inspect property details.
- `PUT /api/v1/properties/{id}` — Update property (`properties:write`).
- `DELETE /api/v1/properties/{id}` — Delete property (`properties:write`).

## Maintenance Tickets (`/api/v1/tickets`)
- `GET /api/v1/tickets` — Paginated ticket queue (`search`, `status`, `priority`).
- `POST /api/v1/tickets` — Create ticket; automatically creates a pending `ApprovalRequest` and `Notification` when `estimated_cost` exceeds organization threshold.
- `GET /api/v1/tickets/{id}` — Retrieve ticket details & communication thread.
- `PUT /api/v1/tickets/{id}` — Update ticket status, assignment, or priority.
- `POST /api/v1/tickets/{id}/messages` — Append staff/customer message to ticket thread.

## Knowledge Base & RAG (`/api/v1/knowledge`)
- `GET /api/v1/knowledge/stats` — Dashboard KPIs (total, processed, processing, failed, storage bytes, total chunks).
- `GET /api/v1/knowledge/documents` — Paginated library with `search`, `file_type`, `status`, and `category` filters.
- `POST /api/v1/knowledge/documents` — Validated upload (PDF, DOCX, TXT, CSV, XLSX), duplicate SHA-256 detection, versioning, sync or `async_mode=true` background processing.
- `GET /api/v1/knowledge/documents/{id}` — Full document metadata and indexed chunk previews.
- `GET /api/v1/knowledge/documents/{id}/status` — Live ingestion status, version, chunk count, and error info.
- `POST /api/v1/knowledge/documents/{id}/reprocess` — Idempotent re-chunking and re-embedding (increments version).
- `DELETE /api/v1/knowledge/documents/{id}` — Deletes document, vector chunks, and stored file.
- `GET /api/v1/knowledge/search` — Hybrid/semantic/keyword retrieval (`mode=hybrid|semantic|keyword`, `category`, `file_type`, `top_k`, `min_score`).

## Approval Centre (`/api/v1/approvals`)
- `GET /api/v1/approvals` — List approval requests and pending/approved/rejected summary counts.
- `POST /api/v1/approvals/{id}/approve` — Approve request (`approvals:decide`), record reviewer & audit trail, resume linked workflow execution.
- `POST /api/v1/approvals/{id}/reject` — Reject request (`approvals:decide`), record reviewer & audit trail.

## AI Agents (`/api/v1/agents`) & Assistant (`/api/v1/ai`)
- `POST /api/v1/agents/chat` — Primary LangGraph StateGraph multi-agent routing endpoint with memory, checkpoints, RBAC read-only tools, and token tracking.
- `GET /api/v1/agents` & `GET /api/v1/agents/{agent_id}` — List/inspect the 5 specialist agent definitions, responsibilities, provider/model configs, and permissions.
- `GET /api/v1/agents/executions`, `GET /api/v1/agents/executions/{execution_id}`, `GET /api/v1/agents/executions/{execution_id}/steps` — Execution monitor, tool call audit, checkpoints, and step-by-step traces.
- `GET /api/v1/agents/usage` & `GET /api/v1/agents/health` — Live token usage, cost estimation, category analytics, and LLM provider availability.
- `GET /api/v1/agents/tools` — Controlled read-only / draft-only tool registry.
- `POST /api/v1/agents/{agent_id}/test`, `POST /api/v1/agents/{agent_id}/execute`, `PATCH /api/v1/agents/{agent_id}/status`.
- `POST /api/v1/ai/chat`, `GET /api/v1/ai/conversations`, `GET /api/v1/ai/conversations/{id}`, `DELETE /api/v1/ai/conversations/{id}`, `POST /api/v1/ai/messages/{id}/feedback`, `POST /api/v1/ai/conversations/{id}/escalate` (also aliased at `/api/v1/assistant/*`).

## Workflows, Integrations, Notifications, Analytics & Admin
- `GET/POST /api/v1/workflows`, `POST /api/v1/workflows/{id}/run`, `PATCH /api/v1/workflows/{id}/toggle`
- `GET /api/v1/integrations`, `PUT /api/v1/integrations/{id}`, `POST /api/v1/integrations/{id}/sync`
- `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`
- `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/export?report_type=portfolio|customers|maintenance|agents`
- `GET/POST /api/v1/admin/users`, `PUT/DELETE /api/v1/admin/users/{id}`, `GET /api/v1/admin/roles`, `POST /api/v1/admin/permissions/override`, `GET/PUT /api/v1/admin/organization`, `GET /api/v1/admin/organizations` (Super Admin), `GET /api/v1/admin/audit-logs`

## Phase 7 — Human Approvals, Enterprise Integrations & Webhooks

### Approvals (`/api/v1/approvals`)
- `GET /api/v1/approvals/stats` — Approval dashboard KPIs (total, pending, approved, rejected, expired, average approval time)
- `GET /api/v1/approvals/policies` — Lists all 10 organization approval policies & risk rules
- `POST /api/v1/approvals`, `GET /api/v1/approvals`, `GET /api/v1/approvals/{id}`
- `POST /api/v1/approvals/{id}/approve` — Enforces RBAC, separation of duties, expiry, executes authorized integration action, and resumes linked workflow
- `POST /api/v1/approvals/{id}/reject` — Stops proposed action and terminates linked paused workflow
- `POST /api/v1/approvals/{id}/request-information`, `POST /api/v1/approvals/{id}/comments`, `GET /api/v1/approvals/{id}/history`

### Integrations & Executions (`/api/v1/integrations`, `/api/v1/integration-executions`)
- `GET /api/v1/integrations`, `POST /api/v1/integrations`, `GET /api/v1/integrations/{id}`, `PUT /api/v1/integrations/{id}`
- `POST /api/v1/integrations/{id}/test`, `POST /api/v1/integrations/{id}/activate`, `POST /api/v1/integrations/{id}/deactivate`
- `POST /api/v1/integrations/{id}/execute`, `GET /api/v1/integrations/{id}/executions`, `GET /api/v1/integration-executions/{id}`

### Webhooks (`/api/v1/webhooks`)
- `POST /api/v1/webhooks/{provider}` — HMAC-SHA256 signature verification (`X-Webhook-Signature`) + `event_id` replay protection (`409 Conflict`)
