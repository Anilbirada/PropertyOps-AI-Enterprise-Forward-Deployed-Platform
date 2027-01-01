from datetime import datetime, timezone
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import Integration, IntegrationCredential, IntegrationExecution, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import IntegrationCreate, IntegrationExecuteRequest, IntegrationUpdate
from ...services.audit_service import record_user_audit
from ...services.integrations.connectors import (
    ensure_org_integrations_seeded,
    execute_integration_operation,
    save_encrypted_credentials,
    test_integration_connection,
)

router = APIRouter(prefix="/integrations", tags=["Integrations"])
executions_router = APIRouter(prefix="/integration-executions", tags=["Integration Executions"])


def _serialize_integration(db: Session, i: Integration) -> Dict[str, Any]:
    creds = (
        db.query(IntegrationCredential)
        .filter(
            IntegrationCredential.organization_id == i.organization_id,
            IntegrationCredential.integration_id == i.id,
        )
        .all()
    )
    # NEVER return encrypted_value or plaintext — only key_name + masked_preview
    masked_creds = [
        {"key_name": c.key_name, "masked_preview": c.masked_preview, "key_version": c.key_version}
        for c in creds
    ]
    return {
        "id": i.id,
        "slug": i.slug,
        "name": i.name,
        "category": i.category,
        "provider": i.provider,
        "description": i.description,
        "status": i.status,
        "mode": i.mode or "sandbox",
        "simulated": (i.mode or "sandbox") == "sandbox",
        "auth_type": i.auth_type or "api_key",
        "auth_status": i.auth_status or "unconfigured",
        "is_active": bool(i.is_active),
        "endpoint_url": i.endpoint_url,
        "sync_frequency": i.sync_frequency,
        "records_synced": i.records_synced,
        "last_sync_at": i.last_sync_at.isoformat() if i.last_sync_at else None,
        "last_error": i.last_error or "",
        "capabilities": i.capabilities or [],
        "permissions_scope": i.permissions_scope or [],
        "config": i.config or {},
        "credentials_configured": masked_creds,
    }


def _serialize_execution(e: IntegrationExecution) -> Dict[str, Any]:
    return {
        "id": e.id,
        "integration_id": e.integration_id,
        "approval_id": e.approval_id,
        "workflow_execution_id": e.workflow_execution_id,
        "operation": e.operation,
        "mode": e.mode,
        "simulated": e.mode == "sandbox",
        "idempotency_key": e.idempotency_key,
        "status": e.status,
        "request_payload": e.request_payload or {},
        "response_payload": e.response_payload or {},
        "external_ref_id": e.external_ref_id,
        "retry_count": e.retry_count,
        "duration_ms": e.duration_ms,
        "error_message": e.error_message,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


@router.get("")
def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.view")),
):
    items = ensure_org_integrations_seeded(db, current_user.organization_id)
    db.commit()
    return [_serialize_integration(db, i) for i in items]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_integration(
    payload: IntegrationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    existing = (
        db.query(Integration)
        .filter(
            Integration.organization_id == current_user.organization_id,
            Integration.slug == payload.slug.strip().lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Integration with slug '{payload.slug}' already exists.")

    integ = Integration(
        organization_id=current_user.organization_id,
        slug=payload.slug.strip().lower(),
        name=payload.name.strip(),
        category=payload.category.strip().lower(),
        provider=payload.provider.strip(),
        description=payload.description.strip(),
        status="disconnected",
        mode=payload.mode,
        auth_type=payload.auth_type,
        auth_status="unconfigured",
        is_active=True,
        endpoint_url=payload.endpoint_url.strip(),
        sync_frequency=payload.sync_frequency,
        capabilities=payload.capabilities,
        permissions_scope=payload.permissions_scope,
        config=payload.config,
    )
    db.add(integ)
    db.flush()

    if payload.credentials:
        save_encrypted_credentials(db, current_user.organization_id, integ, payload.credentials, current_user.full_name)

    record_user_audit(
        db,
        current_user,
        action="INTEGRATION_CREATED",
        resource=f"{integ.name} ({integ.slug})",
        details=f"mode={integ.mode}, provider={integ.provider}",
    )
    db.commit()
    db.refresh(integ)
    return _serialize_integration(db, integ)


@router.get("/{integration_id}")
def get_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.view")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    return _serialize_integration(db, item)


@router.put("/{integration_id}")
def update_integration(
    integration_id: int,
    payload: IntegrationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")

    data = payload.model_dump(exclude_unset=True)
    creds = data.pop("credentials", None)
    for k, v in data.items():
        setattr(item, k, v)

    if creds:
        save_encrypted_credentials(db, current_user.organization_id, item, creds, current_user.full_name)

    record_user_audit(
        db,
        current_user,
        action="INTEGRATION_UPDATED",
        resource=item.name,
        details=f"status={item.status}, mode={item.mode}, credentials_updated={bool(creds)}",
    )
    db.commit()
    db.refresh(item)
    return _serialize_integration(db, item)


@router.post("/{integration_id}/test")
def test_integration_endpoint(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    res = test_integration_connection(db, current_user.organization_id, item)
    record_user_audit(
        db,
        current_user,
        action="INTEGRATION_TESTED",
        resource=item.name,
        details=f"ok={res['ok']}, mode={res['mode']}",
    )
    db.commit()
    return res


@router.post("/{integration_id}/activate")
def activate_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    item.is_active = True
    if item.status == "disconnected" and item.mode == "sandbox":
        item.status = "connected"
    record_user_audit(db, current_user, action="INTEGRATION_ACTIVATED", resource=item.name, details="Activated")
    db.commit()
    return _serialize_integration(db, item)


@router.post("/{integration_id}/deactivate")
def deactivate_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    item.is_active = False
    item.status = "disconnected"
    record_user_audit(db, current_user, action="INTEGRATION_DEACTIVATED", resource=item.name, details="Deactivated")
    db.commit()
    return _serialize_integration(db, item)


@router.post("/{integration_id}/execute")
def execute_integration_endpoint(
    integration_id: int,
    payload: IntegrationExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    try:
        res = execute_integration_operation(
            db=db,
            org_id=current_user.organization_id,
            integration=item,
            operation=payload.operation,
            payload=payload.payload,
            idempotency_key=payload.idempotency_key,
            max_retries=payload.max_retries,
        )
        db.commit()
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/{integration_id}/sync")
def sync_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.manage")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")

    item.status = "connected"
    item.records_synced += 24
    item.last_sync_at = datetime.now(timezone.utc)
    record_user_audit(
        db,
        current_user,
        action="INTEGRATION_SYNCED",
        resource=item.name,
        details=f"Synced 24 records via {item.provider} (mode={item.mode})",
    )
    db.commit()
    return {
        "id": item.id,
        "status": item.status,
        "mode": item.mode,
        "simulated": item.mode == "sandbox",
        "records_synced": item.records_synced,
        "last_sync_at": item.last_sync_at.isoformat(),
    }


@router.get("/{integration_id}/executions")
def list_integration_executions(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.view")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    item = repo.get_by_id(integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")
    rows = (
        db.query(IntegrationExecution)
        .filter(
            IntegrationExecution.integration_id == item.id,
            IntegrationExecution.organization_id == current_user.organization_id,
        )
        .order_by(IntegrationExecution.id.desc())
        .limit(50)
        .all()
    )
    return {"integration_id": item.id, "executions": [_serialize_execution(r) for r in rows]}


@executions_router.get("/{execution_id}")
def get_integration_execution(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.view")),
):
    row = (
        db.query(IntegrationExecution)
        .filter(
            IntegrationExecution.id == execution_id,
            IntegrationExecution.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Integration execution not found")
    return _serialize_execution(row)
