# Embedding Engine Design — PropertyOps AI

## Architecture (`backend/app/services/rag/embeddings.py`)
- **Configurable Providers**:
  - `local_dense_384` (default, model `propertyops-dense-v1`): Deterministic 384-dimensional L2-normalized dense embeddings combining word tokens, morphological stem prefixes, character trigrams, and phrase bigrams. Guarantees zero-flake local/CI operation and consistent 384-dim vectors.
  - `openai` (optional): Calls OpenAI Embeddings API when `EMBEDDING_PROVIDER=openai` and `OPENAI_API_KEY` is configured, with automatic fallback on transient upstream outage.
- **Batching & Deduplication**: Processes chunks in batches of 32 and caches embeddings by `(model, content_hash)` to prevent duplicate computation.
- **Dimension Safety**: Every vector is validated against `EMBEDDING_DIMENSIONS` (default `384`) before storage; model name and dimension count are persisted on both `knowledge_documents` and `document_chunks` so incompatible dimensions are never mixed.
- **Re-Embedding**: `POST /api/v1/knowledge/documents/{id}/reprocess` re-embeds all chunks cleanly when switching models.
