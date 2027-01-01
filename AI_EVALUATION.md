# AI Evaluation Report — PropertyOps AI (Phase 4)

## Evaluation Methodology (`backend/tests/eval_rag.py`)
Executed against a freshly provisioned isolated tenant organization containing 3 enterprise policy documents (`Enterprise Maintenance SLA Policy`, `Commercial Lease Renewal Guidelines`, `Solar Microgrid & LEED Compliance`) across 6 representative queries (5 in-domain business questions + 1 out-of-domain negative test for insufficient-context handling).

## Measured Results (Actual Run Output)

| Metric | Measured Value |
|---|---|
| Dataset Size | 6 queries (5 in-domain + 1 out-of-domain) |
| Retrieval Precision@K | **1.000 (100.0%)** |
| Retrieval Recall@K | **1.000 (100.0%)** |
| Citation Correctness | **1.000 (100.0%)** |
| Answer Groundedness | **1.000 (100.0%)** |
| Answer Relevance | **1.000 (100.0%)** |
| Average Response Latency | **3.2 ms** |
| Average Total Tokens | **132.7 tokens** |

## Per-Query Breakdown

| Query | Expected Source | Top Cited Source | Grounded | Latency | Tokens |
|---|---|---|---|---:|---:|
| Critical HVAC chiller on-site SLA | Enterprise Maintenance SLA Policy | Enterprise Maintenance SLA Policy | Yes | 6 ms | 148 |
| Repair spend requiring Approval Centre | Enterprise Maintenance SLA Policy | Enterprise Maintenance SLA Policy | Yes | 3 ms | 144 |
| Commercial lease renewal notice days | Commercial Lease Renewal Guidelines | Commercial Lease Renewal Guidelines | Yes | 3 ms | 153 |
| Platinum annual rent escalation cap | Commercial Lease Renewal Guidelines | Commercial Lease Renewal Guidelines | Yes | 2 ms | 150 |
| LEED Platinum calibration & MERV-14 | Solar Microgrid & LEED Compliance | Solar Microgrid & LEED Compliance | Yes | 3 ms | 109 |
| Mars lunar habitat crypto staking (out-of-domain) | None (Insufficient Context) | None | No (Honest Refusal) | 2 ms | 92 |
