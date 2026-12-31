from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import AuditLog, Property, User
from ..schemas import PropertyCreate, PropertyOut, PropertyUpdate

router = APIRouter(prefix="/properties", tags=["Property Management"])


@router.get("")
def list_properties(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    property_type: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Property)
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

    total = q.count()
    items = (
        q.order_by(Property.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [PropertyOut.model_validate(p) for p in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{property_id}", response_model=PropertyOut)
def get_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return PropertyOut.model_validate(prop)


@router.post("", response_model=PropertyOut, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if db.query(Property).filter(Property.code == payload.code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Property code already exists")

    data = payload.model_dump()
    data["code"] = data["code"].strip().upper()
    if not data.get("image_url"):
        data["image_url"] = "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=900&q=80"
    prop = Property(**data)
    db.add(prop)
    db.flush()
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="PROPERTY_CREATED",
            resource=f"Property {prop.code} ({prop.name})",
            details=f"Registered {prop.property_type} in {prop.city}",
        )
    )
    db.commit()
    db.refresh(prop)
    return PropertyOut.model_validate(prop)


@router.put("/{property_id}", response_model=PropertyOut)
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(prop, k, v)

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="PROPERTY_UPDATED",
            resource=f"Property {prop.code} ({prop.name})",
            details=f"Updated fields: {', '.join(updates.keys())}",
        )
    )
    db.commit()
    db.refresh(prop)
    return PropertyOut.model_validate(prop)


@router.delete("/{property_id}")
def delete_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    code = prop.code
    db.delete(prop)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="PROPERTY_DELETED",
            resource=f"Property {code}",
            details="Removed property record",
        )
    )
    db.commit()
    return {"message": "Property deleted successfully", "id": property_id}
