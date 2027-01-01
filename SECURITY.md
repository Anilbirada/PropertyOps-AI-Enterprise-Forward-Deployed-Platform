# Security Architecture — PropertyOps AI (Phase 3 Hardened)

## 1. Password Security & Lockout
- **Argon2id** (`argon2-cffi`) with OWASP-recommended memory/time/parallelism parameters and per-password random 16-byte salts.
- Automatic brute-force lockout (`423 Locked`) after 5 consecutive failed logins, tracked in `users.failed_login_attempts`, `users.locked_until`, `login_history`, and `audit_logs`.
- Password reset tokens are stored exclusively as SHA-256 hashes with 30-minute expiry.

## 2. Token Lifecycle, Sessions & Cookie/CSRF Protection
- Dual HS256 JWT **access** (60m) and **refresh** (7d) tokens signed with independent secrets (`JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`) carrying unique `jti` and `sid` (session ID).
- Refresh token rotation revokes previous refresh `jti` in `revoked_tokens`.
- Active sessions are tracked in `user_sessions`; remote revocation (`DELETE /api/v1/auth/sessions/{session_id}`) and logout (`POST /api/v1/auth/logout`) immediately invalidate access and refresh tokens.
- Refresh cookies use `HttpOnly`, `SameSite=Lax`, and `Secure` (in production) paired with `X-CSRF-Token` double-submit header verification.

## 3. Multi-Tenant Isolation & PostgreSQL Row-Level Security (RLS)
- Every tenant-scoped table carries `organization_id` FK and composite indexes, enforced via `TenantRepository` on all API queries.
- Alembic migration `a9f3c2d81e40` enables **PostgreSQL Row-Level Security (`ENABLE ROW LEVEL SECURITY`)** and creates `tenant_isolation_<table>` policies across all 16 tenant-scoped tables, paired with `set_pg_tenant_context()` (`app.current_organization_id`) on every authenticated request.
- Customer-role users are further scoped to `MaintenanceTicket.created_by_user_id == current_user.id` to prevent intra-tenant IDOR.

## 4. Middleware, Headers & Validation
- `SecurityHeadersMiddleware`: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, `X-Request-ID`.
- `RateLimitMiddleware`: Sliding-window per-IP quota returning `429 Too Many Requests` with `Retry-After`.
- Strict Pydantic v2 validation (`422`), SQLAlchemy parameterized queries (SQL injection prevention), and restricted CORS origins.

## 5. Phase 4 RAG & Document Upload Security
- **File Upload Validation (`validator.py`)**: Strict allowlist (`pdf`, `docx`, `txt`, `csv`, `xlsx`), MIME-to-extension verification, 25 MB size cap, filename sanitization, executable magic-byte blocking (`MZ`, `\x7fELF`), and isolated per-organization disk storage (files are never executed).
- **Prompt Injection Defense (`qa_engine.py`)**: Detects and refuses instruction-override queries (e.g., system prompt extraction, RBAC bypass) and sanitizes untrusted document chunks before answer synthesis.
- **Strict Grounding**: Returns an explicit insufficient-context notice instead of fabricating unverified business information.

## 6. Phase 5 Multi-Agent & LangGraph Security
- **Read-Only / Draft-Only Tool Boundary**: Agents invoke only validated read-only retrieval tools or structured draft generators (`prepare_ticket_draft`, `generate_support_summary`); automatic sensitive writes, vendor dispatches, arbitrary SQL, and unrestricted external API calls are prohibited.
- **Per-Tool RBAC & Audit**: Every tool checks the current user's effective permissions before execution and logs outcomes (`success`, `denied`, `error`) to `agent_tool_calls`.
- **No Silent Provider Switching**: External LLM providers (`openai`, `gemini`, `anthropic`) use environment-only credentials and raise explicit errors rather than silently switching vendors.
- **Memory & Checkpoint Isolation**: `conversation_memory` and `agent_checkpoints` are strictly scoped by `organization_id` (and `user_id` for memory) with PostgreSQL RLS policies.
