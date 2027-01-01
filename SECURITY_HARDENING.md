# PropertyOps AI — Production Security Hardening (Phase 9)

1. **Container Hardening:** Multi-stage Docker builds, minimal runtime layers, non-root users (`appuser` / `nextjs`, UID `10001`), `.dockerignore` blocking `.env` and local DBs, ECR `scan_on_push = true` and `IMMUTABLE` tags.
2. **Network Isolation:** Private subnets for ECS, RDS PostgreSQL, and ElastiCache Redis; `docker-compose.prod.yml` isolates DB/Redis on `internal: true` bridge network.
3. **Storage & Secrets:** S3 bucket blocks all public access (`block_public_acls`, `block_public_policy`, `restrict_public_buckets`) with AES-256 encryption & versioning; secrets managed via AWS Secrets Manager and encrypted in `integration_credentials` (`v1:` authenticated vault envelopes).
4. **Application Controls:** Argon2id password hashing, JWT access/refresh rotation & revocation, 29-permission RBAC, PostgreSQL RLS across tenant tables, rate limiting, brute-force lockout (`423`), HMAC-SHA256 webhook verification with replay protection (`409`), and automatic trace masking.
5. **CI Security Gates:** Automated secret regex scanning + `pip-audit` dependency vulnerability scanning on every pull request.
