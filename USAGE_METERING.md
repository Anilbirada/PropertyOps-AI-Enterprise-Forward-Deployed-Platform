# PropertyOps AI — AI Usage Metering (Phase 12)

- **Event Ingestion:** `POST /api/v1/billing/usage/record` enforces `UniqueConstraint("organization_id", "event_id")` to eliminate duplicate metering charges.
- **Monthly Aggregation:** `monthly_usage_summaries` rolls up `total_quantity`, `total_provider_cost_usd` (actual/estimated upstream LLM cost), and `total_commercial_charge_usd` (internal SaaS commercial charge) separately for complete financial transparency.
- **Live Resource Counters:** `GET /api/v1/billing/usage` reports real-time `active_users`, `properties`, `documents`, and `workflow_executions`.
