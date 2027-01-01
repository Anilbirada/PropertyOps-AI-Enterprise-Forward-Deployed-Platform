# PropertyOps AI — Workflow REST API Reference (Phase 6)

All endpoints require Bearer JWT authentication, enforce RBAC (`workflows.view` or `workflows.manage`), and apply strict `organization_id` tenant isolation.

## Workflow Management (`/api/v1/workflows`)

| Method | Endpoint | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/workflows/templates` | `workflows.view` | Lists all 5 production business workflow templates with React Flow coordinates. |
| `GET` | `/api/v1/workflows/stats` | `workflows.view` | Returns live KPI counts (total, active, draft, paused, running, completed, failed). |
| `GET` | `/api/v1/workflows` | `workflows.view` | Lists organization workflows (filterable by `status` and `trigger_type`) and recent executions. |
| `POST` | `/api/v1/workflows` | `workflows.manage` | Validates graph, creates workflow v1, and persists normalized nodes/edges/triggers/versions. |
| `GET` | `/api/v1/workflows/{id}` | `workflows.view` | Returns full workflow definition including `graph_json` and `current_version`. |
| `PUT` | `/api/v1/workflows/{id}` | `workflows.manage` | Updates workflow and increments `current_version` when graph or trigger changes. |
| `DELETE` | `/api/v1/workflows/{id}` | `workflows.manage` | Deletes workflow and cascades normalized artifacts. |
| `POST` | `/api/v1/workflows/{id}/validate` | `workflows.view` | Validates a workflow graph & trigger without saving. |
| `POST` | `/api/v1/workflows/{id}/execute` | `workflows.manage` | Executes workflow synchronously, asynchronously (`async_mode: true`), or scheduled (`scheduled_for`). Supports `idempotency_key`, `event_key`, `max_retries`, `timeout_seconds`. |
| `POST` | `/api/v1/workflows/{id}/activate` | `workflows.manage` | Sets workflow status to `active`. |
| `POST` | `/api/v1/workflows/{id}/deactivate` | `workflows.manage` | Sets workflow status to `paused`. |
| `POST` | `/api/v1/workflows/{id}/duplicate` | `workflows.manage` | Duplicates workflow as a new `draft` v1 copy. |
| `GET` | `/api/v1/workflows/{id}/versions` | `workflows.view` | Lists immutable version history for a workflow. |
| `GET` | `/api/v1/workflows/{id}/executions` | `workflows.view` | Lists execution history for a workflow. |

## Workflow Executions (`/api/v1/workflow-executions`)

| Method | Endpoint | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/workflow-executions/{execution_id}` | `workflows.view` | Returns full execution record, ordered `steps`, and `logs`. |
| `POST` | `/api/v1/workflow-executions/{execution_id}/cancel` | `workflows.manage` | Cancels an active, queued, scheduled, or awaiting-approval execution. |
| `POST` | `/api/v1/workflow-executions/{execution_id}/retry` | `workflows.manage` | Re-runs a failed or cancelled execution against the current workflow version. |
