# PropertyOps AI – Enterprise Forward Deployed Platform

A production-oriented, multi-tenant enterprise SaaS platform for real estate & property operations with a Next.js 15 frontend, modular FastAPI v1 backend, PostgreSQL + Alembic migrations, JWT access/refresh authentication with revocation, RBAC, and document-grounded RAG + multi-agent orchestration.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture, modular backend layout, and request lifecycle
- [AUTHENTICATION.md](AUTHENTICATION.md) — Argon2id hashing, JWT rotation/revocation, sessions, login history, and lockout
- [RBAC_DESIGN.md](RBAC_DESIGN.md) — 5 enterprise roles, 29 granular permissions, and org-specific overrides
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md) — PostgreSQL tables, constraints, indexes, RLS policies, and Alembic migrations
- [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) — End-to-end Phase 4 Enterprise RAG pipeline
- [DOCUMENT_PROCESSING.md](DOCUMENT_PROCESSING.md) — PDF, DOCX, TXT, CSV, XLSX extraction, validation, and versioning
- [EMBEDDING_DESIGN.md](EMBEDDING_DESIGN.md) — Configurable 384-dim embedding service & caching
- [VECTOR_DATABASE.md](VECTOR_DATABASE.md) — PostgreSQL + pgvector HNSW storage & tenant isolation
- [RETRIEVAL_DESIGN.md](RETRIEVAL_DESIGN.md) — Hybrid semantic + keyword retrieval, reranking, and deduplication
- [AI_EVALUATION.md](AI_EVALUATION.md) — Measured Phase 4 RAG precision, recall, groundedness, latency, and token metrics
- [MULTI_AGENT_ARCHITECTURE.md](MULTI_AGENT_ARCHITECTURE.md) — Phase 5 Multi-Agent Supervisor architecture
- [LANGGRAPH_DESIGN.md](LANGGRAPH_DESIGN.md) — LangGraph StateGraph nodes, conditional handoffs, recursion limits, and checkpoints
- [AGENT_SPECIFICATIONS.md](AGENT_SPECIFICATIONS.md) — Specifications for all 5 specialist agents
- [TOOL_REGISTRY.md](TOOL_REGISTRY.md) — Controlled read-only / draft-only RBAC tool registry
- [LLM_PROVIDER_CONFIGURATION.md](LLM_PROVIDER_CONFIGURATION.md) — OpenAI, Gemini, Anthropic, and local enterprise provider config
- [AGENT_MEMORY.md](AGENT_MEMORY.md) — Tenant/user-isolated conversation memory & checkpoint persistence
- [AI_GUARDRAILS.md](AI_GUARDRAILS.md) — Prompt-injection defense, untrusted doc sanitization, and execution limits
- [AGENT_EVALUATION.md](AGENT_EVALUATION.md) — Measured Phase 5 routing, tool-call, groundedness, latency, and token metrics
- [API_SPECIFICATION.md](API_SPECIFICATION.md) — Complete `/api/v1` REST API contract
- [SECURITY.md](SECURITY.md) — Security hardening, CSRF/cookies, tenant isolation, and rate limiting

## Local Development Setup

### 1. Backend (FastAPI + Alembic + PostgreSQL/SQLite)

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate   # Windows (or source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Run automated tests:

```bash
cd backend
pytest tests/test_api.py -v
```

### 2. Frontend (Next.js 15 + React 19 + TypeScript)

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000` (API Swagger UI at `http://localhost:8000/docs`).

### 3. Docker Compose (PostgreSQL + Backend + Frontend)

```bash
docker compose up --build
```

## Development Seed Data

When `SEED_DEV_DATA=true` and the database has no organizations yet, `backend/app/database/seed.py` populates initial development records.
- **Dev Admin Account:** `admin@propertyops.ai` / `Admin@123`
- Set `SEED_DEV_DATA=false` and configure strong `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, and PostgreSQL `DATABASE_URL` in production.

## Phase 6 — Enterprise Workflow Automation Engine

- **Visual Workflow Builder:** React Flow (`@xyflow/react`) drag-and-drop workflow studio at `/workflows` with KPI dashboard, 9 reusable node types, 5 production business templates, version history, and step-by-step execution timeline inspector.
- **Execution Engine:** Sequential, conditional (`AND`/`OR`), branching, scheduled, event-triggered, and background workflows with retries, timeouts, cancellation, idempotency keys, and duplicate event protection.
- **Documentation:**
  - `WORKFLOW_ENGINE_ARCHITECTURE.md`
  - `WORKFLOW_NODE_SPECIFICATIONS.md`
  - `WORKFLOW_EXECUTION.md`
  - `WORKFLOW_DATABASE_DESIGN.md`
  - `WORKFLOW_API.md`
  - `WORKFLOW_SECURITY.md`
  - `WORKFLOW_TESTING.md`

## Phase 7 — Human-in-the-Loop Governance & Enterprise Integrations

- **Approval Centre (`/approvals`):** 10 configurable approval categories with risk levels (`low`, `medium`, `high`, `critical`), backend separation of duties (no self-approval), expiry enforcement, request-information loop, audit history, and automatic resumption of paused Phase 6 workflows upon approval.
- **Enterprise Integrations (`/integrations`):** 7 modular connectors (Email, WhatsApp, CRM, ERP, Document Storage, Calendar, Ticketing) with encrypted credential storage (`v1:` vault envelopes, masked previews only), idempotency protection, retries, HMAC-SHA256 webhook validation with replay protection, and transparent `Sandbox (Simulated)` vs `Live` labeling.
- **Documentation:**
  - `HUMAN_APPROVAL_ARCHITECTURE.md`, `APPROVAL_POLICIES.md`, `APPROVAL_SECURITY.md`
  - `INTEGRATION_ARCHITECTURE.md`, `CONNECTOR_SPECIFICATIONS.md`, `OAUTH_CONFIGURATION.md`, `WEBHOOK_DESIGN.md`, `INTEGRATION_TESTING.md`

## Phase 8 — Enterprise AI Evaluation, Observability & Reliability Engineering

- **Observability Centre (`/observability`):** System health, availability, live API latency/error rates, per-agent performance profiles, automated RAG evaluation benchmark runner, workflow & integration reliability, masked Trace Explorer, and deduplicated Alerts Centre.
- **Prometheus & Grafana:** Live `GET /metrics` Prometheus exposition endpoint, `monitoring/prometheus.yml`, and 6 version-controlled Grafana dashboards under `monitoring/grafana/dashboards/`.
- **Documentation:**
  - `OBSERVABILITY_ARCHITECTURE.md`, `LANGFUSE_CONFIGURATION.md`, `OPENTELEMETRY_DESIGN.md`, `PROMETHEUS_METRICS.md`, `GRAFANA_DASHBOARDS.md`
  - `AI_EVALUATION_FRAMEWORK.md`, `RAG_EVALUATION.md`, `COST_MONITORING.md`, `ALERTING_AND_INCIDENTS.md`, `MONITORING_SECURITY.md`

## Phase 9 — Enterprise Cloud Infrastructure, DevOps, CI/CD & Production Deployment

- **Cloud & IaC:** AWS production architecture (ECS Fargate, Private RDS PostgreSQL 16 + `pgvector`, Private ElastiCache Redis, Private Encrypted S3, ECR, Secrets Manager, CloudWatch) under `infra/terraform/`.
- **Containers & Workers:** Multi-stage non-root `backend/Dockerfile` & `frontend/Dockerfile`, `docker-compose.yml` (full dev + Prometheus/Grafana), `docker-compose.prod.yml`, and graceful-shutdown `backend/app/worker.py`.
- **CI/CD & SRE:** `.github/workflows/ci.yml`, `.github/workflows/cd.yml` (auto staging + manual production approval), `scripts/backup_restore_verify.py`, and `scripts/load_test.py`.
- **Documentation:**
  - `CLOUD_ARCHITECTURE.md`, `DOCKER_DEPLOYMENT.md`, `CI_CD_ARCHITECTURE.md`, `GITHUB_ACTIONS.md`, `TERRAFORM_INFRASTRUCTURE.md`, `ENVIRONMENT_CONFIGURATION.md`
  - `PRODUCTION_DEPLOYMENT.md`, `DATABASE_BACKUP_RECOVERY.md`, `SECURITY_HARDENING.md`, `DISASTER_RECOVERY.md`, `PERFORMANCE_TESTING.md`, `RUNBOOK.md`

## Phase 10 — End-to-End Integration, Internal Pilot, UAT & Product Launch (v1.0.0)

- **Onboarding & Pilot Launchpad (`/onboarding`):** Guided 7-milestone organization setup, one-click isolated internal pilot provisioning (sample property, customer, ticket, indexed SLA handbook, and 7 labeled sandbox connectors), and UAT feedback collection.
- **Documentation:**
  - `FINAL_SYSTEM_ARCHITECTURE.md`, `END_TO_END_WORKFLOWS.md`, `CUSTOMER_ONBOARDING.md`, `USER_ACCEPTANCE_TESTING.md`
  - `SECURITY_ASSESSMENT.md`, `PERFORMANCE_REPORT.md`, `CUSTOMER_TRAINING.md`, `PRODUCTION_READINESS.md`
  - `RELEASE_NOTES.md`, `KNOWN_ISSUES.md`, `AI_FDE_CASE_STUDY.md`

## Phase 11 — Enterprise Scalability, Multi-Customer Customization & Resilience

- **Enterprise Configuration Console (`/enterprise`):** Organization-scoped branding, terminology, AI provider/model/RAG policies, custom agent instruction guardrails, token/request/document quotas, versioned feature flags, live circuit-breaker health, and customer implementation toolkit.
- **Resilience & Support Ops:** `backend/app/services/resilience.py` (circuit breaker + exponential backoff retries) and `support_operation_records` tracking.
- **Documentation:**
  - `ENTERPRISE_SCALABILITY.md`, `MULTI_TENANT_CONFIGURATION.md`, `CUSTOMER_CUSTOMIZATION.md`, `AI_CONFIGURATION.md`, `PERFORMANCE_OPTIMIZATION.md`
  - `RELIABILITY_ENGINEERING.md`, `FEATURE_FLAG_MANAGEMENT.md`, `CUSTOMER_IMPLEMENTATION_PLAYBOOK.md`, `SUPPORT_OPERATIONS.md`, `RELEASE_MANAGEMENT.md`

## Phase 12 — Enterprise SaaS Productization, Subscriptions, Metering & Billing

- **Billing & Subscriptions Dashboard (`/billing`):** Configurable plans (Starter, Professional, Business, Enterprise), subscription lifecycle (`trial`/`active`/`past_due`/`suspended`/`cancelled`/`expired`), sandbox Stripe/Razorpay adapter, downloadable invoices, metered AI usage, HMAC-SHA256 payment webhooks, and Super Admin SaaS endpoints.
- **Documentation:**
  - `SAAS_ARCHITECTURE.md`, `SUBSCRIPTION_MANAGEMENT.md`, `BILLING_ARCHITECTURE.md`, `PAYMENT_INTEGRATION.md`, `USAGE_METERING.md`
  - `PLAN_ENTITLEMENTS.md`, `BILLING_SECURITY.md`, `BILLING_API.md`, `SAAS_ADMIN_GUIDE.md`
