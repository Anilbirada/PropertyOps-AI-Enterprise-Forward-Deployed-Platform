# PropertyOps AI — SRE Operations Runbook (Phase 9)

## Health & Diagnostic Endpoints
- Liveness: `GET /api/v1/health/live`
- Readiness: `GET /api/v1/health/ready`
- Dependencies: `GET /api/v1/health/dependencies`
- Prometheus Metrics: `GET /metrics`

## Common Operational Procedures
1. **High 5xx Error Rate or Latency Spike:**
   - Check `/observability` -> System Overview & Alerts Centre.
   - Inspect correlated traces via `GET /api/v1/observability/traces?status=error`.
   - Roll back to prior immutable image tag via GitHub Actions `cd.yml` (`workflow_dispatch`).
2. **Stuck Queued/Scheduled Workflows:**
   - Inspect `propertyops-worker` and `propertyops-scheduler` logs (`python -m app.worker --mode worker`).
   - Run a single diagnostic sweep: `python -m app.worker --mode scheduler --once`.
3. **Database Migration Issue:**
   - Never run destructive migrations without an RDS snapshot.
   - Verify current head: `alembic current` (expected: `d5e7a9b3c218`).
4. **LLM Provider Outage:**
   - Verify `/api/v1/agents/health` and `/api/v1/observability/costs`.
   - Switch `LLM_PROVIDER` in Secrets Manager only after verifying organization data-handling policy.
