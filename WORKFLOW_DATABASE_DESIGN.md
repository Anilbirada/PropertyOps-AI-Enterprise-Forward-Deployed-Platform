# PropertyOps AI — Workflow Database Design (Phase 6)

## Alembic Migration
- Revision: `e4b91d7c3f82_phase6_workflow_engine.py` (upgrades cleanly from Phase 5 `f2a8d4c19b77`).
- Includes PostgreSQL Row-Level Security (RLS) tenant-isolation policies on all 8 new tables (`current_setting('app.current_org_id', true)`).

## Extended Existing Tables (`backend/app/models/governance.py`)
- **`workflows`**: Added `current_version`, `category`, `is_template`, `trigger_config` (JSON), `graph_json` (JSON).
- **`workflow_executions`**: Added `version_number`, `trigger_type`, `event_key`, `idempotency_key`, `current_node_id`, `input_json`, `output_json`, `duration_ms`, `retry_count`, `is_cancelled`, `error_message`, `scheduled_for`.

## New Normalized Tables (`backend/app/models/workflow_engine.py`)
1. **`workflow_versions`**: Immutable version snapshots (`workflow_id`, `version_number`, `graph_json`, `trigger_config`, `change_notes`, `created_by`). Unique `(workflow_id, version_number)`.
2. **`workflow_nodes`**: Normalized node definitions per version (`node_key`, `node_type`, `label`, `config_json`, `position_x`, `position_y`).
3. **`workflow_edges`**: Normalized directed edges (`source_node_key`, `target_node_key`, `condition_label`).
4. **`workflow_triggers`**: Trigger registrations (`trigger_type`, `config_json`, `is_enabled`).
5. **`workflow_execution_steps`**: Per-node execution audit (`step_order`, `node_key`, `node_type`, `status`, `input_json`, `output_json`, `duration_ms`, `retry_attempt`, `agent_execution_id`, `error_message`).
6. **`workflow_schedules`**: Recurring or one-time schedule entries (`cron_expression`, `is_active`, `next_run_at`, `last_run_at`).
7. **`workflow_events`**: Event deduplication table with `UniqueConstraint("organization_id", "event_key")`.
8. **`workflow_execution_logs`**: Structured timestamped execution logs (`level`, `node_key`, `message`).
