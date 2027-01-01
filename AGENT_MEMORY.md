# Agent Memory & Checkpointing — PropertyOps AI (Phase 5)

Implemented in `backend/app/services/orchestrator/memory.py`.

- **Conversation Memory (`conversation_memory`):** Strictly scoped by `(organization_id, user_id, thread_id)`. Stores a concise summary plus a bounded sliding window (last 4–6 turns) so full transcripts are never unnecessarily sent to every agent.
- **Configurable Retention:** Controlled by `AGENT_MEMORY_RETENTION_DAYS` (default `30` days) with automatic expiry checking on load.
- **Persistent Checkpoints (`agent_checkpoints`):** Every LangGraph node persists a `checkpoint_id` and compact JSON state snapshot linked to `execution_id` and `thread_id`, protected by PostgreSQL Row-Level Security (`tenant_isolation_agent_checkpoints`).
- **Privacy:** Private memory is never shared across organizations or users, and credentials/tokens are never stored in memory.
