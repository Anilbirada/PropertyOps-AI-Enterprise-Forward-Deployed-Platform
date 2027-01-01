# PropertyOps AI — Known Issues & External Blockers (v1.0.0)

| # | Area | Status | Description & Mitigation |
|---|---|---|---|
| 1 | Cloud Deployment | Blocked by credentials | AWS billing account & OIDC deploy roles are not configured in this workspace. Terraform IaC and GitHub Actions CD are ready to apply. |
| 2 | External Integrations | Sandbox mode | All 7 connectors (Email, WhatsApp, CRM, ERP, Storage, Calendar, Ticketing) run as clearly labeled `sandbox` (simulated) adapters until live OAuth/API credentials are supplied. |
| 3 | LLM Providers | Local default | Defaults to deterministic `local_enterprise` provider when `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY` are unset. |
| 4 | Langfuse Export | Local store | Traces persist locally in `monitoring_traces` until `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are configured. |
| 5 | External Customer Pilot | Internal only | Validated via isolated internal pilot organizations; external customer participation is pending live staging hosting. |
