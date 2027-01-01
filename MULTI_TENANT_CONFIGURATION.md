# PropertyOps AI — Multi-Tenant Configuration Architecture (Phase 11)

All tenant customization is persisted per `organization_id` in `tenant_configurations` (Alembic revision `e7a1c3f5b920` with PostgreSQL RLS):
- **Branding & UX:** `brand_display_name`, `brand_primary_color`, `terminology_json`, `dashboard_preferences_json`, `notification_preferences_json`.
- **AI & RAG Policy:** `llm_provider`, `llm_model`, `embedding_model`, `rag_top_k`, `rag_min_score`, `prompt_version`, `enabled_agents_json`, `eval_pass_threshold`.
- **Usage Limits & Quotas:** `monthly_token_budget`, `monthly_ai_request_limit`, `max_documents`.
- **Security Guarantee:** Zero API keys or credentials are stored in `tenant_configurations`; secrets remain exclusively in environment variables / AWS Secrets Manager / encrypted `integration_credentials`.
