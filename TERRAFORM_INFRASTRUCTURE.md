# PropertyOps AI — Terraform Infrastructure as Code (Phase 9)

Located under `infra/terraform/`:
- `main.tf`: Provisions VPC (2 public + 2 private subnets), least-privilege Security Groups (ALB -> App -> DB/Redis), Private RDS PostgreSQL 16 (`pgvector`, encrypted, Multi-AZ in prod, automated backups), Private ElastiCache Redis 7, Private Encrypted & Versioned S3 Document Bucket, Immutable ECR Repositories (`scan_on_push = true`), ECS Fargate Cluster with Container Insights, Secrets Manager, and CloudWatch Log Groups.
- `variables.tf` & `outputs.tf`: Configurable sizing, retention, and sensitive RDS endpoint output.
- `environments/staging.tfvars` & `environments/production.tfvars`: Environment-isolated sizing and backup retention (7 days staging, 30 days production).

## Usage
```bash
cd infra/terraform
terraform init
terraform plan -var-file="environments/staging.tfvars"
terraform apply -var-file="environments/staging.tfvars"
```
