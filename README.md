# PropertyOps AI – Enterprise Forward Deployed Platform

A production-oriented, multi-tenant enterprise SaaS platform for real estate & property operations with a Next.js 15 frontend, modular FastAPI v1 backend, PostgreSQL + Alembic migrations, JWT access/refresh authentication with revocation, RBAC, and document-grounded RAG + multi-agent orchestration.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture, modular backend layout, and request lifecycle
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md) — 17+ PostgreSQL tables, constraints, indexes, and Alembic migrations
- [API_SPECIFICATION.md](API_SPECIFICATION.md) — Complete `/api/v1` REST API contract
- [SECURITY.md](SECURITY.md) — Password hashing, JWT rotation/revocation, RBAC, tenant isolation, and rate limiting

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
