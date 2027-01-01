# PropertyOps AI — Reliability Engineering & Circuit Breakers (Phase 11)

Implemented in `backend/app/services/resilience.py`:
- **Circuit Breakers (`closed` -> `open` -> `half_open`):** Pre-registered breakers for `llm_openai`, `llm_gemini`, `llm_anthropic`, `integration_erp`, `integration_email`, and `integration_whatsapp`.
- **Exponential Backoff Retries:** `call_with_resilience()` retries transient failures with bounded exponential backoff before tripping the circuit breaker.
- **Graceful Degradation:** Open breakers raise `CircuitBreakerOpenError` immediately, preventing cascading timeouts across unrelated platform modules.
- **Live Inspection:** `GET /api/v1/enterprise/resilience/breakers` and the **Circuit Breakers** tab in `/enterprise`.
- **Security Guarantee:** Failure recovery never bypasses RBAC, tenant isolation, or human approval requirements.
