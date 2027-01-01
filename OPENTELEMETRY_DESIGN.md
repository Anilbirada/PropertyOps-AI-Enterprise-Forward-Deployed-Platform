# PropertyOps AI — OpenTelemetry & Correlation Design (Phase 8)

## Correlation Headers
- Every HTTP request handled by `TelemetryMiddleware` receives or propagates `X-Trace-ID` (falling back to `X-Request-ID` or generating `tr-<16-hex>`).
- Response headers include `X-Trace-ID` and `X-Response-Time-Ms`.
- LangGraph executions (`execute_langgraph_chat`) attach their `thread_id` / `trace_id` to `MonitoringTrace` spans so administrators can inspect correlated multi-span traces via `GET /api/v1/observability/traces/{trace_id}`.

## Dependency Health Checks
- `GET /api/v1/health` — Application liveness check.
- `GET /api/v1/health/dependencies` — Verifies live database connectivity (`SELECT 1`), SQL dialect, Langfuse bridge status, and Prometheus `/metrics` availability.
