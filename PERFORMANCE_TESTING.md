# PropertyOps AI — Performance & Load Testing Report (Phase 9)

## Measured Load Benchmark (`scripts/load_test.py`)
Executed against live FastAPI application with 8 concurrent workers (`80` total requests across `/api/v1/health`, `/health/live`, `/health/ready`, `/health/dependencies`, and `/metrics`):
- **Throughput:** `206.27 req/s`
- **Elapsed Time:** `0.388 s`
- **5xx Error Rate:** `0.0%` (`0` errors)
- **Latency Distribution:**
  - `min`: `14.30 ms`
  - `p50`: `36.98 ms`
  - `p95`: `45.43 ms`
  - `p99`: `48.65 ms`
  - `max`: `54.49 ms`

## Realistic Initial SLO Targets (Grounded in Measured Performance)
- **API Availability SLO:** `99.9%` monthly (excluding scheduled maintenance).
- **Health & Standard Read API Latency SLO:** `p95 < 250 ms` under nominal load.
- **AI / RAG Generation Latency SLO:** `p95 < 3,000 ms` (provider-dependent when external LLM APIs are enabled).
