# PropertyOps AI — CI/CD Architecture (Phase 9)

## End-to-End Release Pipeline
```mermaid
flowchart LR
    PUSH["Developer Push / PR"] --> CI["GitHub Actions CI"]
    CI --> TEST["Backend 62 Pytests + Alembic + Frontend Build"]
    TEST --> SEC["Secret Scan + pip-audit + Terraform & Compose Validate"]
    SEC --> DOCK["Docker Multi-Stage Build Validation"]
    DOCK -->|"Push to main"| REG["Push Versioned Images to GHCR"]
    REG --> STG["Auto Deploy Staging + /health/ready Smoke Test"]
    STG --> GATE["Manual Production Approval (GitHub Environment)"]
    GATE --> PROD["Production Rollout + Health Verification"]
```

## Rollback Strategy
- Images are tagged immutably by commit SHA (`sha-<12-hex>`).
- Trigger `.github/workflows/cd.yml` via `workflow_dispatch` specifying `target_environment: production` and the previous known-good `image_tag` to roll back cleanly.
