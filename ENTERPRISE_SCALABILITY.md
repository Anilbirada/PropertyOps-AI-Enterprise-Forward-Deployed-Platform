# PropertyOps AI — Enterprise Scalability Architecture (Phase 11)

## Scaling Principles (No Premature Kubernetes)
1. **Horizontal Stateless Compute:** FastAPI backend, worker, and scheduler containers scale independently on AWS ECS Fargate behind ALB.
2. **Database & Vector Performance:** Managed RDS PostgreSQL 16 (`pgvector`), tenant-scoped indexes, connection pooling, and Row-Level Security (RLS).
3. **Async Queue Isolation:** Long-running workflows, document ingestion, and scheduled expiration sweeps execute outside API request threads (`backend/app/worker.py`).
4. **Measured Baseline:** `206.27 req/s`, `0.0%` 5xx error rate, `p50: 36.98 ms`, `p95: 45.43 ms` (`scripts/load_test.py`, 8 concurrent workers, 80 requests).
