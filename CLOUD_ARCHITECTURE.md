# PropertyOps AI — Enterprise Cloud Architecture (Phase 9)

## Cloud Provider Selection: AWS (vs. Azure)
| Criterion | AWS (Selected) | Azure |
|---|---|---|
| PostgreSQL + pgvector | Native RDS PostgreSQL 16 with `pgvector`, Multi-AZ, automated PITR | Azure Database for PostgreSQL Flexible Server |
| Container Hosting (No K8s) | **ECS Fargate** — zero node management, native ALB + IAM task roles | Azure Container Apps |
| Object Storage | **Amazon S3** (private, KMS/SSE-S3, versioning, presigned URLs) | Azure Blob Storage |
| Secrets & Registry | AWS Secrets Manager + ECR (immutable tags + scan on push) | Key Vault + ACR |
| Operational Simplicity | Lowest overhead for small-to-mid SRE team without Kubernetes | Comparable |

**Decision:** **AWS** is selected as the primary production cloud provider using **ECS Fargate** (avoiding premature Kubernetes complexity while maintaining full Docker portability to Azure/GCP).

## Target Architecture
```mermaid
flowchart TD
    U["Enterprise Users"] --> DNS["Route 53 DNS + ACM HTTPS (TLS 1.3)"]
    DNS --> ALB["Application Load Balancer (Public Subnets)"]
    ALB --> FE["ECS Fargate: Next.js 15 Frontend (Private Subnets)"]
    ALB --> BE["ECS Fargate: FastAPI Backend (Private Subnets)"]
    BE --> RDS["Private RDS PostgreSQL 16 + pgvector (Multi-AZ)"]
    BE --> REDIS["Private ElastiCache Redis 7"]
    BE --> S3["Private S3 Document Bucket (Encrypted + Versioned)"]
    BE --> AI["LLM Providers (OpenAI / Gemini / Anthropic) + Langfuse"]
    REDIS --> WRK["ECS Fargate: Background Worker & Scheduler"]
    WRK --> RDS
    BE --> OBS["CloudWatch + Prometheus + Grafana"]
```
