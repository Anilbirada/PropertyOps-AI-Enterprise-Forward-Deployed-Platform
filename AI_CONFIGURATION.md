# PropertyOps AI — Enterprise AI Configuration & Cost Controls (Phase 11)

- **Configurable Providers:** `local_enterprise`, `openai`, `gemini`, `anthropic` (selected per org via `tenant_configurations.llm_provider`).
- **RAG Tuning:** Per-org `rag_top_k` (1–20), `rag_min_score` (0.0–1.0), and `eval_pass_threshold`.
- **Prompt Versioning:** Tracked via `prompt_version` on both tenant config and `monitoring_traces`.
- **Quotas & Cost Visibility:** `GET /api/v1/enterprise/usage` reports live `tokens_used`, `monthly_token_budget`, `token_utilization_pct`, `ai_requests_used`, `documents_used`, `estimated_cost_usd`, and `quota_status` (`healthy` / `warning` / `exceeded`).
