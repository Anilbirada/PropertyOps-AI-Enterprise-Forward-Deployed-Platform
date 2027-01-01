# PropertyOps AI — Langfuse Observability Configuration (Phase 8)

## Environment Variables (`backend/.env`)
```env
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com
```

## Operating Modes
- **Local Trace Store (default when keys are unset):** All LLM, LangGraph, RAG, Workflow, and Integration traces are persisted in `monitoring_traces` with correlation IDs (`trace_id`), prompt versions, token counts, estimated costs, and redacted metadata.
- **Live Langfuse Export:** When `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are configured, `langfuse_status()` reports `mode="live_export"`.
- **Failure Isolation:** Exporter failures are caught and recorded under `masked_metadata.exporter_fallback` — monitoring provider outages NEVER break user requests.
