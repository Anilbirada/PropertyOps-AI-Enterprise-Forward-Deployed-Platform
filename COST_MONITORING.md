# PropertyOps AI — AI Cost & Resource Management (Phase 8)

## Versioned Provider Pricing (`ai_cost_pricing_configs`)
- Pricing tables are versioned per organization and provider/model (`local_enterprise`, `openai/gpt-4o-mini`, `gemini/gemini-2.0-flash`, `anthropic/claude-3-5-sonnet`).
- Every cost report (`GET /api/v1/observability/costs`) explicitly sets `is_estimated: true` and includes a clear disclaimer distinguishing estimated token-based cost from actual cloud provider invoices.

## Budget Guardrails
- Configurable `monthly_warning_usd` (default \$250) and `monthly_budget_usd` (default \$500).
- Reports live `budget_status`: `healthy`, `warning`, or `exceeded`, broken down by model, input tokens, output tokens, and total LLM calls.
