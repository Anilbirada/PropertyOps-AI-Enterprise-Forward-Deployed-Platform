"""
Phase 9 Production Readiness, SRE Probes, Worker, Backup/Restore, Security & IaC Verification Tests.
"""
import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.main import app
from app.worker import process_due_workflows_once, sweep_expired_approvals_once
from scripts.backup_restore_verify import run_backup_restore_test


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_01_liveness_readiness_and_dependency_probes(client: TestClient):
    live = client.get("/api/v1/health/live")
    assert live.status_code == 200 and live.json()["status"] == "alive"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200 and ready.json()["status"] == "ready"

    deps = client.get("/api/v1/health/dependencies")
    assert deps.status_code == 200 and deps.json()["database"]["healthy"] is True


def test_02_worker_and_scheduler_single_cycle_execution():
    # Verifies worker & scheduler functions execute cleanly without crashing
    wf_count = process_due_workflows_once()
    exp_count = sweep_expired_approvals_once()
    assert isinstance(wf_count, int) and wf_count >= 0
    assert isinstance(exp_count, int) and exp_count >= 0


def test_03_docker_cicd_and_terraform_hardening_checks():
    backend_df = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    prod_compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    ci_yml = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    cd_yml = (ROOT / ".github" / "workflows" / "cd.yml").read_text(encoding="utf-8")
    tf_main = (ROOT / "infra" / "terraform" / "main.tf").read_text(encoding="utf-8")

    # Multi-stage + non-root + healthcheck enforced in both Dockerfiles
    assert "AS builder" in backend_df and "USER appuser" in backend_df and "HEALTHCHECK" in backend_df
    assert "AS builder" in frontend_df and "USER nextjs" in frontend_df and "HEALTHCHECK" in frontend_df
    # Production compose isolates internal DB/Redis network
    assert "internal: true" in prod_compose and 'SEED_DEV_DATA: "false"' in prod_compose
    # CI/CD workflows enforce tests & protected production environment
    assert "pytest tests/" in ci_yml and "npm run build" in ci_yml
    assert "name: production" in cd_yml and "name: staging" in cd_yml
    # Terraform ensures RDS is private, encrypted, and S3 blocks public access
    assert "publicly_accessible         = false" in tf_main
    assert "storage_encrypted           = true" in tf_main
    assert "block_public_acls       = true" in tf_main


def test_04_actual_database_backup_and_restore_integrity():
    res = run_backup_restore_test()
    assert res["status"] == "verified"
    assert res["integrity_check"] == "ok"
    assert res["backup_size_bytes"] > 0
