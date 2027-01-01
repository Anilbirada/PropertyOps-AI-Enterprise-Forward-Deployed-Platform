# Retrieval & Reranking Design — PropertyOps AI

## Hybrid Retrieval Pipeline (`backend/app/services/rag/retriever.py`)
1. **Tenant & Metadata Pre-Filtering**: Restricts candidate chunks to `organization_id == current_user.organization_id` and `status == 'indexed'`, with optional filters on `category`, `file_type`, and `document_id`.
2. **Semantic Search**: Computes cosine similarity between the L2-normalized 384-dim query vector and stored chunk vectors.
3. **Keyword Search**: Computes normalized TF-IDF/BM25 lexical relevance with prefix matching and term coverage.
4. **Hybrid Fusion**: Combines scores (`0.55 * semantic + 0.45 * keyword`) or runs pure `semantic` / `keyword` modes on demand.
5. **Cross-Signal Reranking**: Applies boosts for exact phrase matches and title/section alignment, filters by configurable `min_score` threshold, and deduplicates identical chunk content hashes before returning Top-K passages with exact `source_location` and `page_number` citations.
