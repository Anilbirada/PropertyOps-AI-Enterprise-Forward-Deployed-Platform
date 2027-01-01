# PropertyOps AI — Subscription Management Lifecycle (Phase 12)

## Supported States
`trial` (14-day automatic onboarding trial) → `active` → `past_due` (7-day grace period on payment failure) → `suspended` (entitlements blocked) / `cancelled` / `expired`.

Every transition appends an immutable record to `subscription_history` (`from_plan`, `to_plan`, `from_status`, `to_status`, `actor`, `reason`) and emits an organization notification via `notifications`.
