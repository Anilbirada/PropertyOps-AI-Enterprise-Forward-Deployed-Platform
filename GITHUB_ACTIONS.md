# PropertyOps AI — GitHub Actions Workflows (Phase 9)

## 1. `.github/workflows/ci.yml`
Runs on every Pull Request to `main`/`develop` and pushes to `main`/`feat/**`:
- `backend-ci`: Python 3.12, pip cache, `alembic upgrade head`, full `pytest tests/ -v` with JUnit report upload, and `pip-audit`.
- `frontend-ci`: Node 22, npm cache, `npm ci`, `npx tsc --noEmit`, and `npm run build`.
- `security-and-iac`: Secret regex scan, `docker compose config -q`, and `terraform validate` on `infra/terraform`.
- `docker-build-validation`: Builds both `backend/Dockerfile` and `frontend/Dockerfile` after tests pass.

## 2. `.github/workflows/cd.yml`
Runs on push to `main` or manual `workflow_dispatch`:
- Enforces `verify-tests` (calls `ci.yml`) before building or pushing any release artifact.
- Publishes versioned images to GitHub Container Registry (`ghcr.io`).
- Deploys automatically to `staging` and verifies `/api/v1/health/ready`.
- Requires manual reviewer approval on the protected GitHub `production` environment before production rollout.
