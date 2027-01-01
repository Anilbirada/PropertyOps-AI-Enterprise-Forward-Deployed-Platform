# LLM Provider Configuration — PropertyOps AI (Phase 5)

Implemented in `backend/app/services/orchestrator/llm_provider.py`.

## Supported Providers
- `local_enterprise` (default, `propertyops-grounded-v1`) — Deterministic grounded synthesis for zero-secret local/CI runs.
- `openai` (`OPENAI_API_KEY`, e.g., `gpt-4o-mini`, `gpt-4o`).
- `gemini` (`GEMINI_API_KEY`, e.g., `gemini-2.5-flash`, `gemini-2.5-pro`).
- `anthropic` (`ANTHROPIC_API_KEY`, e.g., `claude-3-5-sonnet`, `claude-3-5-haiku`).

## Security & Reliability Rules
- Credentials are loaded exclusively from environment variables — never hardcoded or exposed to frontend/GitHub.
- Retries (`LLM_MAX_RETRIES`) and timeouts (`LLM_TIMEOUT_SECONDS`) are configurable.
- **No Silent Provider Switching:** If an explicit external provider is configured and fails or lacks credentials, an `LLMProviderError` is recorded cleanly without silently routing enterprise data to an unintended third-party vendor.
- Token usage (`prompt_tokens`, `completion_tokens`, `total_tokens`) and `estimated_cost_usd` are logged to `llm_usage_records`.
- Check live availability via `GET /api/v1/agents/health`.
