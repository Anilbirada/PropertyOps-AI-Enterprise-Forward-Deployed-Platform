# Architecture — PropertyOps AI Enterprise Platform

## 1. High-Level System Architecture

PropertyOps AI is a multi-tenant enterprise SaaS platform structured into two decoupled tiers:

- **Frontend (`frontend/`)**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Recharts, and a typed JWT API client (`src/lib/api.ts`) with automatic refresh-token rotation and protected platform routes.
- **Backend (`backend/`)**: Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic migrations, PostgreSQL (with SQLite local dev fallback), RBAC permission enforcement, and a modular service/repository architecture.

## 2. Backend Modular Structure

```
backend/
├── app/
│   ├── api/v1/          # Versioned REST endpoints (/api/v1/*)
│   ├── core/            # Settings (config.py), JWT/RBAC security (security.py)
│   ├── database/        # Base/TimestampMixin, SQLAlchemy session, RBAC/dev seed
│   ├── models/          # 17+ PostgreSQL SQLAlchemy ORM models
│   ├── schemas/         # Pydantic v2 request/response schemas
│   ├── services/        # Audit/notification service, RAG engine, AI agent orchestration
│   ├── repositories/    # TenantRepository enforcing organization_id isolation
│   ├── middleware/      # Security headers & sliding-window rate limiting
│   ├── utils/           # Pagination utilities
│   └── main.py          # FastAPI app, middleware stack, exception handlers
├── migrations/          # Alembic database migration environment & versions
├── tests/               # Pytest automated integration & security test suite
├── Dockerfile           # Containerized production build running Alembic + Uvicorn
├── requirements.txt
└── .env.example
```

## 3. Request Lifecycle

1. **Middleware Layer**:
   - `SecurityHeadersMiddleware` attaches `X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Strict-Transport-Security`, `Referrer-Policy`, and `Permissions-Policy`.
   - `RateLimitMiddleware` enforces per-IP sliding-window quotas (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `429` on breach).
   - `CORSMiddleware` restricts allowed browser origins via `CORS_ORIGINS`.
2. **Authentication & Authorization**:
   - `get_current_user` validates the HS256 JWT access token signature, expiration, token type (`access`), and checks `revoked_tokens` by `jti`.
   - `require_permissions(...)` verifies the user's role permissions against the `roles`, `permissions`, and `role_permissions` tables.
3. **Tenant-Isolated Data Access**:
   - `TenantRepository` scopes every read, update, and delete to `organization_id == current_user.organization_id`.
4. **Consistent Error Handling**:
   - Global handlers normalize `HTTPException`, `RequestValidationError` (`422`), and SQLAlchemy `IntegrityError` (`409`) into a predictable JSON structure.
