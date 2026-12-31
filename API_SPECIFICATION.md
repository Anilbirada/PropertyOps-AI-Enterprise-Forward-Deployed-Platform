# API Specification — PropertyOps AI (`/api/v1`)

All protected endpoints require `Authorization: Bearer <access_token>` and enforce organization-level tenant isolation and RBAC permissions. Interactive OpenAPI documentation is available at `/docs` and `/redoc`.

## Health
- `GET /api/v1/health` — Service health, version, environment.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register user (optionally creating a new isolated organization); returns `access_token`, `refresh_token`, and `user`.
- `POST /api/v1/auth/login` — Authenticate with email/password; returns JWT access + refresh tokens.
- `POST /api/v1/auth/refresh` — Validate and rotate refresh token (revokes previous refresh token).
- `POST /api/v1/auth/logout` — Revoke current access token and optional refresh token in `revoked_tokens`.
- `GET /api/v1/auth/me` — Return current authenticated user profile.
- `POST /api/v1/auth/forgot-password` — Generate SHA-256 hashed time-limited reset token.
- `POST /api/v1/auth/reset-password` — Verify reset token and securely update password hash.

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

## Knowledge Base (`/api/v1/knowledge`)
- `GET /api/v1/knowledge/documents` — Paginated indexed documents.
- `POST /api/v1/knowledge/documents` — Multipart upload (PDF/TXT/MD), extraction, chunking, and RAG indexing.
- `DELETE /api/v1/knowledge/documents/{id}` — Delete document and its chunks.
- `GET /api/v1/knowledge/search` — Organization-isolated TF-IDF passage retrieval.

## Approval Centre (`/api/v1/approvals`)
- `GET /api/v1/approvals` — List approval requests and pending/approved/rejected summary counts.
- `POST /api/v1/approvals/{id}/approve` — Approve request (`approvals:decide`), record reviewer & audit trail, resume linked workflow execution.
- `POST /api/v1/approvals/{id}/reject` — Reject request (`approvals:decide`), record reviewer & audit trail.

## AI Agents (`/api/v1/agents`) & Assistant (`/api/v1/assistant`)
- `GET /api/v1/agents` — List 5 enterprise AI agents and recent executions.
- `GET /api/v1/agents/{id}/executions` — List execution traces for a specific agent.
- `POST /api/v1/agents/{id}/execute` — Execute agent with task directive (`agents:execute`).
- `PATCH /api/v1/agents/{id}/status` — Pause/resume agent (`agents:execute`).
- `GET /api/v1/assistant/conversations`, `GET /api/v1/assistant/conversations/{id}`, `POST /api/v1/assistant/chat`, `POST /api/v1/assistant/conversations/{id}/escalate`.

## Workflows, Integrations, Notifications, Analytics & Admin
- `GET/POST /api/v1/workflows`, `POST /api/v1/workflows/{id}/run`, `PATCH /api/v1/workflows/{id}/toggle`
- `GET /api/v1/integrations`, `PUT /api/v1/integrations/{id}`, `POST /api/v1/integrations/{id}/sync`
- `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`
- `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/export?report_type=portfolio|customers|maintenance|agents`
- `GET/POST /api/v1/admin/users`, `PUT /api/v1/admin/users/{id}`, `GET /api/v1/admin/roles`, `GET/PUT /api/v1/admin/organization`, `GET /api/v1/admin/audit-logs`
