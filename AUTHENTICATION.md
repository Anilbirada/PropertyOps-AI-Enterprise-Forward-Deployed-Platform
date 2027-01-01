# Authentication Architecture — PropertyOps AI (Phase 3)

## 1. Password Hashing (Argon2id)
- All new user passwords and password resets are hashed with **Argon2id** (`argon2-cffi`: `time_cost=2`, `memory_cost=65536` KiB, `parallelism=2`, `hash_len=32`, `salt_len=16`).
- Legacy PBKDF2-SHA256 hashes (if any) are verified transparently and automatically re-hashed to Argon2id on next successful login (`needs_password_rehash`).
- Plain-text passwords are never stored or logged.

## 2. Authentication Lifecycle & Endpoints (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Creates user in default or newly provisioned tenant organization; returns JWT access token, refresh token, `session_id`, and `user` (with effective `permissions[]`); sets `HttpOnly`, `SameSite=Lax`, `Secure` (prod) refresh cookie + CSRF cookie.
- `POST /api/v1/auth/login` — Validates credentials, checks account active status (`403` if deactivated) and brute-force lockout (`423` if locked), logs outcome in `login_history`, creates `user_sessions` record, and issues JWT access + refresh tokens.
- `POST /api/v1/auth/refresh` — Validates refresh JWT, verifies session & `revoked_tokens`, enforces `X-CSRF-Token` double-submit validation when authenticating via HttpOnly cookie, revokes old refresh `jti`, and rotates a fresh token pair.
- `POST /api/v1/auth/logout` — Revokes current access `jti`, optional refresh `jti`, marks `user_sessions.is_revoked = true`, clears cookies, and records `USER_LOGOUT` in `audit_logs`.
- `POST /api/v1/auth/forgot-password` & `POST /api/v1/auth/reset-password` — Issues SHA-256 hashed 30-minute reset token; resets password to Argon2id and clears lockout counters.
- `GET /api/v1/auth/me`, `PUT /api/v1/auth/profile`, `POST /api/v1/auth/change-password`.
- `GET /api/v1/auth/sessions`, `DELETE /api/v1/auth/sessions/{session_id}` — View and remotely revoke active sessions (immediately invalidating access tokens carrying that `sid`).
- `GET /api/v1/auth/login-history` — View user's successful and failed login attempts with IP and failure reason.

## 3. Brute-Force & Account Lockout
- Failed logins increment `users.failed_login_attempts` and record an entry in `login_history` + `audit_logs`.
- After `MAX_FAILED_LOGIN_ATTEMPTS` (default: 5), `users.locked_until` is set for `LOCKOUT_DURATION_MINUTES` (default: 15 minutes), returning `423 Locked`.
- Successful login or password reset clears the counter and lockout timestamp.
