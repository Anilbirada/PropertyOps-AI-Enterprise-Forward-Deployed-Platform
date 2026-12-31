# PropertyOps AI – Enterprise Forward Deployed Platform

A full-stack enterprise SaaS platform for autonomous real estate & property operations, multi-agent LangGraph-compatible orchestration, document-grounded RAG intelligence, and human-in-the-loop governance.

## Architecture Overview

- **Frontend (`frontend/`)**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui-inspired enterprise component system, Lucide icons, and Recharts.
- **Backend (`backend/`)**: Python 3.12, FastAPI, SQLAlchemy 2.x (PostgreSQL-ready via `DATABASE_URL` with zero-config local SQLite fallback), JWT HS256 authentication, and RBAC.
- **AI & RAG Engine (`backend/app/ai/`)**:
  - Real PDF/TXT/MD document extraction (`pypdf`), chunking, and TF-IDF/BM25 relevance retrieval with page-level citations.
  - 5 specialized enterprise agents (`Customer Support`, `Knowledge Retrieval`, `Workflow Automation`, `Integration`, `Reporting`) with structured LangGraph-style execution traces.

## Implemented Enterprise Modules (14/14)

1. **Landing Page** (`/`) — Hero, product overview, features, 5 AI agents, how it works, validated contact form, footer.
2. **Authentication** (`/login`, `/register`, `/forgot-password`) — JWT login, role-based registration, password reset flow.
3. **Executive Dashboard** (`/dashboard`) — Live API KPIs, revenue & AI agent charts, recent activities and executions.
4. **Customer Management** (`/customers`) — Full CRUD, search, status/segment filters, pagination, profile inspection.
5. **Property Management** (`/properties`) — Asset cards, occupancy & revenue telemetry, owner/tenant info, attached documents, CRUD.
6. **AI Assistant** (`/assistant`) — Multi-turn RAG chat with verified document citations, conversation history, human escalation.
7. **AI Agent Management** (`/agents`) — 5 enterprise agents, pause/resume controls, on-demand execution, LangGraph node trace viewer.
8. **Knowledge Base** (`/knowledge`) — Real PDF/TXT/MD file uploads, chunk indexing, live RAG retrieval search, pagination.
9. **Workflow Automation** (`/workflows`) — Create & run workflows, task assignment, approval gate integration, execution history.
10. **Approval Centre** (`/approvals`) — Pending/approved/rejected queues, approve/reject with audit notes, immutable audit trail.
11. **Maintenance & Support** (`/maintenance`) — Create tickets (auto-routes >$2,500 spend to Approval Centre), status updates, communication threads.
12. **Integrations** (`/integrations`) — CRM, ERP, Email, WhatsApp, Document Storage, External BMS APIs with live sync and configuration.
13. **Analytics & Reports** (`/analytics`) — AI performance, business metrics, workflow metrics, real CSV downloads.
14. **Admin Settings** (`/settings`) — User provisioning, RBAC roles & permissions, organization/security policies, paginated audit logs.

## Development Seed Data Disclosure

When `SEED_DEV_DATA=true` (default in local development) and the database is empty, `backend/app/seed.py` populates initial sample records (accounts, properties, SOP documents, agents, workflows, approvals, integrations) so every module can be tested end-to-end immediately.

- **Dev Admin Account**: `admin@propertyops.ai` / `Admin@123`
- Set `SEED_DEV_DATA=false` in production and provide a PostgreSQL `DATABASE_URL`.

## Local Development Setup

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate   # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```bash
pytest tests/test_api.py -v
```

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.
