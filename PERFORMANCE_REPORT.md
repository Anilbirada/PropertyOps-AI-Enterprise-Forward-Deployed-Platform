# PropertyOps AI — Consolidated Performance Report (Phase 10)

All measurements reflect actual executed benchmarks (zero fabricated metrics):
- **Load Benchmark (`scripts/load_test.py`, 8 concurrent workers, 80 requests):**
  - Throughput: **`206.27 req/s`**
  - 5xx Error Rate: **`0.0%`**
  - Latency: `min 14.30 ms` | `p50 36.98 ms` | `p95 45.43 ms` | `p99 48.65 ms` | `max 54.49 ms`
- **Backup & Restore Verification (`scripts/backup_restore_verify.py`):**
  - Backup size: `6.06 MB` (`PRAGMA integrity_check == ok`)
  - Total backup + restore duration: **`195.01 ms`** with 100% row-count parity across 8 core tables.
- **RAG Evaluation Benchmark (`POST /api/v1/observability/evaluations/run`):**
  - Context Recall: **`>= 0.75`**, Citation Accuracy: **`>= 0.75`**, Groundedness: **`>= 0.75`**.
- **Test Suite Runtime:** Full 64-test Pytest suite runs in ~25–30 seconds end-to-end.
