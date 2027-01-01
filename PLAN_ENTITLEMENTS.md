# PropertyOps AI — Plan Entitlements Matrix (Phase 12)

Centralized backend enforcement via `check_entitlement(db, org_id, key)` (`GET /api/v1/billing/entitlements/{key}`):

| Entitlement | Starter (\$49/mo) | Professional (\$199/mo) | Business (\$499/mo) | Enterprise (\$1,499/mo, Custom) |
|---|---|---|---|---|
| `max_users` | 5 | 25 | 100 | Unlimited (`-1`) |
| `max_properties` | 10 | 75 | 500 | Unlimited (`-1`) |
| `max_documents` | 25 | 250 | 2,000 | Unlimited (`-1`) |
| `monthly_ai_requests` | 500 | 5,000 | 25,000 | Unlimited (`-1`) |
| `monthly_tokens` | 100K | 1M | 5M | Unlimited (`-1`) |
| `workflow_executions` | 100 | 1,500 | 10,000 | Unlimited (`-1`) |
| `rag_enabled` | Disabled | Enabled | Enabled | Enabled |
| `multi_agent_enabled` | Disabled | Enabled | Enabled | Enabled |
| `enterprise_integrations` | Disabled | Disabled | Enabled | Enabled |

Suspended organizations (`status="suspended"`) are denied entitlements regardless of plan tier.
