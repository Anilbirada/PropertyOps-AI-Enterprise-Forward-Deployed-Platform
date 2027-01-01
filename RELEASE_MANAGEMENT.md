# PropertyOps AI — Release Management & Rollback Procedures (Phase 11)

- **Branching & CI Gate:** Feature branches (`feat/phase*`) -> PR -> `.github/workflows/ci.yml` (full Pytest suite, TypeScript, Next.js build, secret scan, Terraform & Compose validation, Docker build).
- **Versioned Artifacts:** Immutable GHCR image tags (`sha-<12-hex>`).
- **Gradual Rollout:** Control risky features per organization with `feature_flags` (`rollout_pct: 0..100`) before enabling globally.
- **Rollback:** Trigger `.github/workflows/cd.yml` via `workflow_dispatch` with the previous known-good `image_tag`, or toggle the affected `feature_flag` off immediately with zero downtime.
