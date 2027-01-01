# PropertyOps AI — Feature Flag & Rollout Management (Phase 11)

Organization-scoped feature flags are persisted in `feature_flags` (`GET/PUT /api/v1/enterprise/feature-flags`):
1. `visual_workflow_builder` (Default: Enabled, 100%)
2. `langgraph_multi_agent` (Default: Enabled, 100%)
3. `human_approval_enforcement` (Default: Enabled, 100%)
4. `rag_hybrid_reranking` (Default: Enabled, 100%)
5. `external_live_integrations` (Default: Disabled, 0% — gradual rollout for live OAuth SaaS connectors)
6. `auto_cost_guardrails` (Default: Enabled, 100%)

Every change increments `version`, appends actor/timestamp/note to `history_json`, and logs `FEATURE_FLAG_UPDATED` in `audit_logs`.
