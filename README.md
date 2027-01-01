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
- [AI_EVALUATION.md](AI_EVALUATION.md) — Measured RAG precision, recall, groundedness, latency, and token metrics
- [MULTI_AGENT_ORCHESTRATION.md](MULTI_AGENT_ORCHESTRATION.md) — Phase 5 Multi-Agent Supervisor Graph, live tool registry, and HITL gates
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
