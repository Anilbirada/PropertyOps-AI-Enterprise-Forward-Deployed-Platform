from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import AuditLog, Integration, User
from ..schemas import IntegrationUpdate

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get("")
def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = db.query(Integration).order_by(Integration.id.asc()).all()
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
    current_user: User = Depends(get_current_user),
):
    item = db.query(Integration).filter(Integration.id == integration_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(item, k, v)

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="INTEGRATION_UPDATED",
            resource=item.name,
            details=f"Updated status={item.status}, sync={item.sync_frequency}",
        )
    )
    db.commit()
    db.refresh(item)
    return {"id": item.id, "status": item.status, "endpoint_url": item.endpoint_url, "sync_frequency": item.sync_frequency}


@router.post("/{integration_id}/sync")
def sync_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(Integration).filter(Integration.id == integration_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found")

    item.status = "connected"
    item.records_synced += 24
    item.last_sync_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="INTEGRATION_SYNCED",
            resource=item.name,
            details=f"Synced 24 incremental records via {item.provider}",
        )
    )
    db.commit()
    return {
        "id": item.id,
        "status": item.status,
        "records_synced": item.records_synced,
        "last_sync_at": item.last_sync_at.isoformat(),
    }
