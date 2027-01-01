# PropertyOps AI — Alerting & Incident Management (Phase 8)

## Alert Deduplication Engine (`backend/app/services/observability/alerts.py`)
- Every alert carries a deterministic `fingerprint` (`category:service:title` or custom key).
- Raising an alert whose `(organization_id, fingerprint)` already has an `open` or `acknowledged` alert increments `occurrence_count` instead of creating duplicate alert storms.
- `high` and `critical` alerts automatically create a linked `IncidentRecord` (`incident_records`).

## Lifecycle Endpoints
- `POST /api/v1/observability/alerts` — Create or deduplicate an alert.
- `GET /api/v1/observability/alerts` — List alerts filtered by status (`open`, `acknowledged`, `resolved`).
- `POST /api/v1/observability/alerts/{id}/acknowledge` — Record reviewer acknowledgement & timestamp.
- `POST /api/v1/observability/alerts/{id}/resolve` — Close alert and linked incident with `resolution_notes`.
