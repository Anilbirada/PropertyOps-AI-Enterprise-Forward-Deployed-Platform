# PropertyOps AI — Environment Configuration Guide (Phase 9)

Four isolated environments are supported:
1. **Local Development (`ENVIRONMENT=development`, `SEED_DEV_DATA=true`)** — Docker Compose (`docker-compose.yml`) or local venv + Next.js.
2. **Automated Testing (`ENVIRONMENT=testing`, `SEED_DEV_DATA=false`)** — Isolated CI SQLite/PostgreSQL database in GitHub Actions.
3. **Staging (`ENVIRONMENT=staging`, `SEED_DEV_DATA=false`)** — `infra/terraform/environments/staging.tfvars` + GitHub `staging` environment secrets.
4. **Production (`ENVIRONMENT=production`, `SEED_DEV_DATA=false`)** — `infra/terraform/environments/production.tfvars` + AWS Secrets Manager + protected GitHub `production` environment.

See `.env.example` at the repository root for all required variables. Never commit `.env` or real API keys.
