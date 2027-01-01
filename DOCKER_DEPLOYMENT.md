# PropertyOps AI — Docker Containerization & Deployment (Phase 9)

## Multi-Stage Production Images
- **`backend/Dockerfile`**: 2-stage Python 3.12-slim build. Compiles wheel dependencies in `builder`, copies only `/opt/venv` and app code to `runtime`, runs as non-root `appuser` (UID `10001`), exposes port `8000`, includes `HEALTHCHECK` against `/api/v1/health/live`, and runs `alembic upgrade head` before starting multi-worker `uvicorn`.
- **`frontend/Dockerfile`**: 3-stage Node 22-alpine build (`deps` -> `builder` -> `runtime`), runs as non-root `nextjs` (UID `10001`), serves optimized Next.js production build on port `3000` with `HEALTHCHECK`.
- **`.dockerignore`**: Prevents `.env`, `.git`, local SQLite DBs, `node_modules`, `.venv`, and `.tfstate` from ever entering Docker build contexts.

## Running Locally & Production Compose
```bash
# Local Development (PostgreSQL 16 + pgvector, Redis, Backend, Worker, Scheduler, Frontend, Prometheus, Grafana)
cp .env.example .env
docker compose up --build

# Production Hardened Stack (DB & Redis isolated on internal: true network)
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```
