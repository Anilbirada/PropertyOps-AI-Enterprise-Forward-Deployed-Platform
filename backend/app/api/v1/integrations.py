from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import Integration, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import IntegrationUpdate
from ...services.audit_service import record_user_audit

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get("")
def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("integrations.view")),
):
    repo = TenantRepository(db, Integration, current_user.organization_id)
    items = repo.base_query().order_by(Integration.id.asc()).all()
    return [
        {
            "id": i.id,
            "slug": i.slug,
            "name": i.name,
            "category": i.category,
            "provider": i.provider,
            "description": i.description,
            "status": i.status,
            "endpoint_url": i.endpoint_url,
            "sync_frequency": i.sync_frequency,
            "records_synced": i.records_synced,
            "last_sync_at": i.last_sync_at.isoformat() if i.last_sync_at else None,
            "config": i.config or {},
        }
        for i in items
    ]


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

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)

    record_user_audit(
        db,
        current_user,
        action="INTEGRATION_UPDATED",
        resource=item.name,
        details=f"status={item.status}, sync={item.sync_frequency}",
    )
    db.commit()
    db.refresh(item)
    return {"id": item.id, "status": item.status, "endpoint_url": item.endpoint_url, "sync_frequency": item.sync_frequency}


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
        details=f"Synced 24 records via {item.provider}",
    )
    db.commit()
    return {
        "id": item.id,
        "status": item.status,
        "records_synced": item.records_synced,
        "last_sync_at": item.last_sync_at.isoformat(),
    }
