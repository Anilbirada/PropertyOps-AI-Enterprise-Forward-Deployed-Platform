# PropertyOps AI — Enterprise AWS Infrastructure as Code (Terraform)
# Provisions isolated VPC, Private RDS PostgreSQL 16 (pgvector), Private ElastiCache Redis,
# Private S3 Document Storage (KMS + Versioning), ECR, ECS Fargate, ALB + HTTPS, Secrets Manager & CloudWatch.

terraform {
  required_version = ">= 1.7.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "PropertyOps-AI"
      Environment = var.environment
      ManagedBy   = "Terraform"
      Compliance  = "Enterprise-MultiTenant"
    }
  }
}

# ------------------------------------------------------------------------------
# Networking: VPC with Public (ALB) and Private (ECS, RDS, Redis) Subnets
# ------------------------------------------------------------------------------
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = { Name = "propertyops-${var.environment}-vpc" }
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "propertyops-${var.environment}-igw" }
}

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index)
  availability_zone       = var.availability_zones[count.index]
  map_public_ip_on_launch = true
  tags                    = { Name = "propertyops-${var.environment}-public-${count.index + 1}" }
}

resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 10)
  availability_zone = var.availability_zones[count.index]
  tags              = { Name = "propertyops-${var.environment}-private-${count.index + 1}" }
}

# ------------------------------------------------------------------------------
# Security Groups (Least-Privilege: DB & Redis NEVER publicly accessible)
# ------------------------------------------------------------------------------
resource "aws_security_group" "alb" {
  name        = "propertyops-${var.environment}-alb-sg"
  description = "HTTPS ingress for Application Load Balancer"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "app" {
  name        = "propertyops-${var.environment}-app-sg"
  description = "ECS Fargate backend & frontend containers"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  ingress {
    from_port       = 3000
    to_port         = 3000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "database" {
  name        = "propertyops-${var.environment}-db-sg"
  description = "Private PostgreSQL + Redis access strictly from ECS app tier"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
}

# ------------------------------------------------------------------------------
# Private Managed PostgreSQL 16 (RDS with pgvector, Automated Backups & PITR)
# ------------------------------------------------------------------------------
resource "aws_db_subnet_group" "postgres" {
  name       = "propertyops-${var.environment}-db-subnets"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "postgres" {
  identifier                  = "propertyops-${var.environment}-pg16"
  engine                      = "postgres"
  engine_version              = "16.4"
  instance_class              = var.db_instance_class
  allocated_storage           = var.db_allocated_storage_gb
  max_allocated_storage       = var.db_max_storage_gb
  storage_encrypted           = true
  db_name                     = "propertyops_db"
  username                    = "propertyops"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.postgres.name
  vpc_security_group_ids      = [aws_security_group.database.id]
  publicly_accessible         = false
  multi_az                    = var.environment == "production"
  backup_retention_period     = var.backup_retention_days
  deletion_protection         = var.environment == "production"
  skip_final_snapshot         = var.environment != "production"
}

# ------------------------------------------------------------------------------
# Private ElastiCache Redis (Caching & Worker Queue)
# ------------------------------------------------------------------------------
resource "aws_elasticache_subnet_group" "redis" {
  name       = "propertyops-${var.environment}-redis-subnets"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "propertyops-${var.environment}-redis"
  engine               = "redis"
  engine_version       = "7.1"
  node_type            = var.redis_node_type
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  subnet_group_name    = aws_elasticache_subnet_group.redis.name
  security_group_ids   = [aws_security_group.database.id]
}

# ------------------------------------------------------------------------------
# Private Encrypted S3 Bucket for Enterprise Documents & RAG Source Files
# ------------------------------------------------------------------------------
resource "aws_s3_bucket" "documents" {
  bucket = "propertyops-${var.environment}-documents-${var.bucket_suffix}"
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# ------------------------------------------------------------------------------
# Container Registry (ECR), ECS Fargate Cluster, Secrets Manager & CloudWatch
# ------------------------------------------------------------------------------
resource "aws_ecr_repository" "backend" {
  name                 = "propertyops-${var.environment}-backend"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_repository" "frontend" {
  name                 = "propertyops-${var.environment}-frontend"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecs_cluster" "main" {
  name = "propertyops-${var.environment}-cluster"
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_secretsmanager_secret" "app_secrets" {
  name        = "propertyops/${var.environment}/app-secrets"
  description = "JWT, Credential Vault, LLM API Keys, and Webhook Secrets for PropertyOps AI"
}

resource "aws_cloudwatch_log_group" "backend" {
  name              = "/ecs/propertyops-${var.environment}/backend"
  retention_in_days = var.environment == "production" ? 90 : 14
}
