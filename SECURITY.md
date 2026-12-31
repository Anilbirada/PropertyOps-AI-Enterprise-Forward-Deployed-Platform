# Security Architecture — PropertyOps AI

## 1. Password Storage & Reset Security
- Passwords are **never** stored in plain text. All passwords are hashed with per-user 16-byte cryptographically random salts using **PBKDF2-HMAC-SHA256** (120,000 iterations) and verified with constant-time `hmac.compare_digest`.
- Password reset tokens are stored strictly as SHA-256 hashes with 30-minute expiration windows (`reset_token_hash`, `reset_token_expires_at`).

## 2. JWT Access & Refresh Tokens with Revocation
- **Access Tokens**: Short-lived HS256 JWTs (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 60m) signed with `JWT_SECRET_KEY`, containing `sub`, `org_id`, `role`, `type="access"`, and a unique `jti`.
- **Refresh Tokens**: Signed with an independent `JWT_REFRESH_SECRET_KEY` (`REFRESH_TOKEN_EXPIRE_DAYS`, default 7d) with `type="refresh"` and unique `jti`.
- **Rotation & Revocation**: Refreshing rotates the token pair and revokes the previous refresh `jti`. Calling `POST /api/v1/auth/logout` revokes both the active access `jti` and refresh `jti` in the `revoked_tokens` table, immediately blocking reuse.

## 3. Role-Based Access Control (RBAC)
- Permissions are normalized in `roles`, `permissions`, and `role_permissions`.
- Every protected endpoint enforces granular permissions via `require_permissions(...)` (e.g., `admin:manage`, `customers:write`, `approvals:decide`). Unauthorized roles receive `403 Forbidden`.

## 4. Multi-Tenant Organization Isolation
- Every query, update, delete, RAG chunk search, and CSV export is strictly scoped to `current_user.organization_id`.
- Cross-tenant resource lookups return `404 Not Found` to prevent tenant data leakage and ID enumeration.

## 5. HTTP Security Headers, Rate Limiting & Validation
- `SecurityHeadersMiddleware` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, and `X-Request-ID`.
- `RateLimitMiddleware` enforces per-IP sliding-window limits (`RATE_LIMIT_REQUESTS_PER_MINUTE`) returning `429 Too Many Requests` with `Retry-After`.
- All request payloads are strictly validated by Pydantic v2 (`422` on invalid input) and backed by SQLAlchemy/PostgreSQL check and unique constraints (`409` on conflict).
- All sensitive actions (logins, registrations, logouts, password resets, CRUD mutations, approvals, admin changes) are recorded in `audit_logs`.
