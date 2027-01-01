# PropertyOps AI — Disaster Recovery Plan (Phase 9)

## Realistic Recovery Objectives (Based on AWS Multi-AZ RDS + ECS Fargate)
- **RPO (Recovery Point Objective):** `<= 5 minutes` (AWS RDS Continuous Transaction Log Backups / PITR + S3 Versioning).
- **RTO (Recovery Time Objective):** `<= 30 minutes` (Automated RDS Multi-AZ failover takes ~1–2 mins; full cross-region/snapshot restore + ECS Fargate task re-bootstrap takes 15–30 mins).

## Recovery Procedure
1. Declare incident in Observability Alerts Centre (`/observability`) and halt CI/CD deployments.
2. Restore RDS PostgreSQL from latest PITR timestamp or snapshot into private subnets.
3. Verify Alembic head revision (`alembic current`) and run `GET /api/v1/health/ready`.
4. Redeploy last known-good immutable container tag via `.github/workflows/cd.yml` (`workflow_dispatch`).
5. Validate `/api/v1/health/dependencies`, login flow, and RAG query integrity before reopening traffic.
