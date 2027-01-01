# PropertyOps AI — Prometheus Metrics Specification (Phase 8)

## Scrape Endpoint
- URL: `GET /metrics` (`text/plain; version=0.0.4`)
- Scrape Configuration: `monitoring/prometheus.yml`

## Exported Metrics
- `propertyops_http_requests_total{method,path,status}` — Counter of all HTTP requests by method, normalized route, and status code.
- `propertyops_http_errors_total` — Counter of HTTP 5xx server errors.
- `propertyops_http_request_duration_ms_sum` & `propertyops_http_request_duration_ms_count` — Cumulative latency sums and request counts for average latency computation.
- `propertyops_llm_requests_total` — Counter of observed LLM/LangGraph calls.
- `propertyops_llm_tokens_total{direction="input"|"output"}` — Token consumption counters.
- `propertyops_llm_estimated_cost_usd_total` — Cumulative estimated AI cost in USD.
