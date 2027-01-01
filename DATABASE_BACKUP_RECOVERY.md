# PropertyOps AI — Database Backup & Recovery (Phase 9)

## Production AWS RDS Policy
- **Automated Backups:** 30-day retention in production (7 days in staging) with Point-in-Time Recovery (PITR) enabled via `infra/terraform/main.tf`.
- **Encryption & Isolation:** `storage_encrypted = true`, `publicly_accessible = false`, Multi-AZ failover enabled in production.
- **Migration Safety:** Always snapshot RDS before destructive schema changes; run `alembic upgrade head` against staging first.

## Verified Non-Production Backup & Restore Drill (`scripts/backup_restore_verify.py`)
Executed on `2027-01-01`:
- **Status:** `verified` (`PRAGMA integrity_check == ok`)
- **Backup Size:** `6,066,176` bytes (~6.06 MB)
- **Backup + Restore Duration:** `195.01 ms`
- **100% Row-Count Parity Verified Across:** `organizations` (548), `users` (597), `roles` (5), `permissions` (29), `workflows` (64), `approval_requests` (30), `integrations` (79), `monitoring_traces` (39).
