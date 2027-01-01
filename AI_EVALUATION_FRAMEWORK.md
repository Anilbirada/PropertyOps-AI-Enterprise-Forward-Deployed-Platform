# PropertyOps AI — AI Response Quality & Human Feedback Framework (Phase 8)

## Automated Quality Dimensions
- **Context Precision & Recall:** Fraction of retrieved vs. expected ground-truth documents.
- **Citation Accuracy:** Verifies expected source documents appear in returned citations.
- **Groundedness / Faithfulness:** Verifies key factual terms from retrieved passages appear in the generated answer.
- **Uncertainty Handling:** Verifies out-of-scope queries return clear uncertainty statements without hallucinated citations.
- **Response Latency:** End-to-end retrieval + generation latency in milliseconds.

## Human Feedback Loop (`POST /api/v1/observability/feedback`)
- Supported ratings: `helpful`, `not_helpful`, `incorrect`, `incomplete`, `incorrect_citation`, `escalation_required`.
- **Governance Rule:** `authorized_for_training` defaults to `false`; customer feedback is never automatically used as model training data without explicit authorization.
