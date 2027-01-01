# PropertyOps AI — Enterprise Support Operations (Phase 11)

Persisted in `support_operation_records` (`GET/POST/PATCH /api/v1/enterprise/support-ops`):
- Captures `title`, `classification`, `priority` (`low`, `medium`, `high`, `critical`), `status` (`open`, `investigating`, `resolved`), `investigation_notes`, `resolution_summary`, and `customer_update`.
- Strictly isolated per `organization_id` and integrated with the Phase 8 Observability Alerts Centre (`/observability`) and Phase 9 SRE `RUNBOOK.md`.
