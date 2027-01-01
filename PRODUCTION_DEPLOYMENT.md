# PropertyOps AI — Production Deployment Guide (Phase 9)

## Prerequisites Before First Live Cloud Deployment
1. Configure AWS account & OIDC IAM deploy roles (`AWS_STAGING_DEPLOY_ROLE_ARN`, `AWS_PROD_DEPLOY_ROLE_ARN`) in GitHub Environments (`staging` and `production`).
2. Add required reviewers to the GitHub `production` environment.
3. Run Terraform to provision VPC, Private RDS PostgreSQL 16 (`pgvector`), Private ElastiCache Redis, Private S3, ECR, ECS Fargate, and Secrets Manager:
   ```bash
   cd infra/terraform
   terraform init
   terraform apply -var-file="environments/staging.tfvars"
   ```
4. Populate AWS Secrets Manager secret `propertyops/<env>/app-secrets` with strong `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, LLM provider keys, and webhook HMAC secrets.
5. Push to `main` (or trigger `.github/workflows/cd.yml`) to build immutable container images, deploy to staging, run `/api/v1/health/ready` smoke checks, and promote to production after manual approval.

> **Honest Deployment Status:** No live AWS billing account or cloud credentials are configured in this workspace; therefore all infrastructure, container, and CI/CD artifacts are production-ready and verified locally, while live cloud URLs remain pending customer AWS credential binding.
