from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import Property, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import PropertyCreate, PropertyOut, PropertyUpdate
from ...services.audit_service import record_user_audit
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/properties", tags=["Properties"])


def _serialize_property(p: Property) -> PropertyOut:
    docs = [
        {
            "id": d.id,
            "name": d.name,
            "type": d.doc_type,
            "size": d.file_size,
            "uploaded_at": d.created_at.strftime("%Y-%m-%d"),
        }
        for d in (p.property_documents or [])
    ]
    out = PropertyOut.model_validate(p)
    out.documents = docs
    return out


@router.get("")
def list_properties(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    property_type: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("properties.view")),
):
    repo = TenantRepository(db, Property, current_user.organization_id)
    q = repo.base_query()
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Property.name.ilike(term),
                Property.code.ilike(term),
                Property.city.ilike(term),
                Property.owner_name.ilike(term),
                Property.tenant_name.ilike(term),
            )
        )
    if status_filter and status_filter != "all":
        q = q.filter(Property.status == status_filter)
    if property_type and property_type != "all":
        q = q.filter(Property.property_type == property_type)

    result = paginate_query(q.order_by(Property.created_at.desc()), page, page_size)
    result["items"] = [_serialize_property(p) for p in result["items"]]
    return result


@router.get("/{property_id}", response_model=PropertyOut)
def get_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("properties.view")),
):
    repo = TenantRepository(db, Property, current_user.organization_id)
    prop = repo.get_by_id(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return _serialize_property(prop)


@router.post("", response_model=PropertyOut, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("properties.create")),
):
    repo = TenantRepository(db, Property, current_user.organization_id)
    code_upper = payload.code.strip().upper()
    if repo.base_query().filter(Property.code == code_upper).first():
        raise HTTPException(status_code=409, detail="Property code already exists in your organization")

    data = payload.model_dump()
    data["code"] = code_upper
    if not data.get("image_url"):
        data["image_url"] = "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=900&q=80"

    prop = Property(organization_id=current_user.organization_id, **data)
    db.add(prop)
    db.flush()
    record_user_audit(
        db,
        current_user,
        action="PROPERTY_CREATED",
        resource=f"Property {prop.code} ({prop.name})",
        details=f"Registered {prop.property_type} in {prop.city}",
    )
    db.commit()
    db.refresh(prop)
    return _serialize_property(prop)


@router.put("/{property_id}", response_model=PropertyOut)
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("properties.update")),
):
    repo = TenantRepository(db, Property, current_user.organization_id)
    prop = repo.get_by_id(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(prop, k, v)

    record_user_audit(
        db,
        current_user,
        action="PROPERTY_UPDATED",
        resource=f"Property {prop.code} ({prop.name})",
        details=f"Updated: {', '.join(updates.keys())}",
    )
    db.commit()
    db.refresh(prop)
    return _serialize_property(prop)


@router.delete("/{property_id}")
def delete_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("properties.delete")),
):
    repo = TenantRepository(db, Property, current_user.organization_id)
    prop = repo.get_by_id(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    code = prop.code
    repo.delete(prop)
    record_user_audit(
        db,
        current_user,
        action="PROPERTY_DELETED",
        resource=f"Property {code}",
        details="Deleted property record",
    )
    db.commit()
    return {"message": "Property deleted successfully", "id": property_id}
