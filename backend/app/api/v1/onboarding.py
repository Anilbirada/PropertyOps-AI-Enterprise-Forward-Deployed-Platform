"""
Phase 10 Customer Onboarding, Controlled Internal Pilot Provisioning & Product Feedback APIs.
Strictly organization-isolated; clearly labels internal pilot data and sandbox integrations.
"""
import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...core.security import get_current_user, require_permissions
from ...database.session import get_db
from ...models import (
    AIAgent,
    AIHumanFeedback,
    Customer,
    Integration,
    KnowledgeDocument,
    MaintenanceTicket,
    Organization,
    Property,
    User,
    Workflow,
)
from ...services.audit_service import record_user_audit
from ...services.integrations.connectors import ensure_org_integrations_seeded
from ...services.rag.processor import process_document_sync

router = APIRouter(prefix="/onboarding", tags=["Customer Onboarding & Pilot"])


class PilotFeedbackRequest(BaseModel):
    ease_of_use: int = Field(..., ge=1, le=5)
    ai_usefulness: int = Field(..., ge=1, le=5)
    retrieval_quality: int = Field(..., ge=1, le=5)
    workflow_effectiveness: int = Field(..., ge=1, le=5)
    integration_reliability: int = Field(..., ge=1, le=5)
    performance_rating: int = Field(..., ge=1, le=5)
    issues_reported: str = Field(default="", max_length=2000)
    improvement_suggestions: str = Field(default="", max_length=2000)


@router.get("/status")
def get_onboarding_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.organization_id
    org = db.query(Organization).filter(Organization.id == org_id).first()
    users_count = db.query(User).filter(User.organization_id == org_id).count()
    props_count = db.query(Property).filter(Property.organization_id == org_id).count()
    custs_count = db.query(Customer).filter(Customer.organization_id == org_id).count()
    docs_count = db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id, KnowledgeDocument.status == "indexed").count()
    agents_count = db.query(AIAgent).filter(AIAgent.organization_id == org_id, AIAgent.status == "active").count()
    integs_count = db.query(Integration).filter(Integration.organization_id == org_id).count()
    wfs_count = db.query(Workflow).filter(Workflow.organization_id == org_id).count()

    steps: List[Dict[str, Any]] = [
        {
            "key": "organization_profile",
            "title": "Organization Profile & Settings",
            "completed": bool(org and org.name),
            "detail": org.name if org else "Pending",
            "href": "/settings",
        },
        {
            "key": "team_and_roles",
            "title": "Admin & Role-Based Team Setup",
            "completed": users_count >= 1,
            "detail": f"{users_count} active user(s)",
            "href": "/settings",
        },
        {
            "key": "initial_property",
            "title": "Initial Property Registration",
            "completed": props_count >= 1,
            "detail": f"{props_count} property(s) registered",
            "href": "/properties",
        },
        {
            "key": "initial_customer",
            "title": "Customer / Tenant Registration",
            "completed": custs_count >= 1,
            "detail": f"{custs_count} customer(s) registered",
            "href": "/customers",
        },
        {
            "key": "knowledge_base",
            "title": "Knowledge Base Document Indexed",
            "completed": docs_count >= 1,
            "detail": f"{docs_count} indexed document(s)",
            "href": "/knowledge",
        },
        {
            "key": "ai_agents",
            "title": "AI Provider & Multi-Agent Configuration",
            "completed": agents_count >= 1,
            "detail": f"{agents_count} active AI agent(s)",
            "href": "/agents",
        },
        {
            "key": "integrations",
            "title": "Enterprise Connectors Configured",
            "completed": integs_count >= 1,
            "detail": f"{integs_count} connector(s) registered",
            "href": "/integrations",
        },
    ]

    done = sum(1 for s in steps if s["completed"])
    progress_pct = round((done / len(steps)) * 100.0, 1)
    return {
        "organization_id": org_id,
        "organization_name": org.name if org else "",
        "completed_steps": done,
        "total_steps": len(steps),
        "progress_pct": progress_pct,
        "workflows_configured": wfs_count,
        "steps": steps,
    }


@router.post("/pilot-seed", status_code=status.HTTP_201_CREATED)
def initialize_internal_pilot(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    """
    Provisions isolated sample pilot records (property, customer, ticket, indexed handbook,
    sandbox integrations) inside the caller's own organization for controlled internal UAT.
    """
    org_id = current_user.organization_id
    created: Dict[str, Any] = {
        "internal_pilot": True,
        "simulated_integrations": True,
        "resources_created": [],
    }

    # 1. Sample Pilot Property
    prop = (
        db.query(Property)
        .filter(Property.organization_id == org_id, Property.code == "PILOT-HQ-01")
        .first()
    )
    if not prop:
        prop = Property(
            organization_id=org_id,
            name="Harbor View Pilot Tower",
            code="PILOT-HQ-01",
            address="100 Enterprise Way",
            city="San Francisco",
            property_type="Commercial",
            units_total=64,
            occupancy_rate=94.5,
            monthly_revenue=142000.0,
            status="occupied",
            owner_name="Harbor REIT Holdings",
        )
        db.add(prop)
        db.flush()
        created["resources_created"].append(f"Property:{prop.code}")

    # 2. Sample Pilot Customer
    cust = (
        db.query(Customer)
        .filter(Customer.organization_id == org_id, Customer.email == f"pilot.tenant.{org_id}@harbor-pilot.io")
        .first()
    )
    if not cust:
        cust = Customer(
            organization_id=org_id,
            name="Elena Vance (Pilot Tenant)",
            company="Vance Logistics Group",
            email=f"pilot.tenant.{org_id}@harbor-pilot.io",
            phone="+1-415-555-0199",
            tier="Platinum",
            status="active",
            portfolio_value=4500000.0,
        )
        db.add(cust)
        db.flush()
        created["resources_created"].append(f"Customer:{cust.name}")

    # 3. Sample Maintenance Ticket
    tkt = (
        db.query(MaintenanceTicket)
        .filter(MaintenanceTicket.organization_id == org_id, MaintenanceTicket.title == "Pilot: Main Chiller Pressure Drop")
        .first()
    )
    if not tkt:
        tkt = MaintenanceTicket(
            organization_id=org_id,
            created_by_user_id=current_user.id,
            ticket_number=f"PILOT-{org_id}-001",
            property_id=prop.id,
            property_name=prop.name,
            customer_name=cust.name,
            title="Pilot: Main Chiller Pressure Drop",
            description="Pressure drop observed on 4th floor HVAC chilled water loop during peak load.",
            category="HVAC",
            priority="high",
            status="open",
            estimated_cost=3400.0,
            assigned_to=current_user.full_name,
            sla_due="4 hours",
        )
        db.add(tkt)
        db.flush()
        created["resources_created"].append(f"Ticket:#{tkt.id}")

    # 4. Sample Policy Document indexed via Phase 4 RAG
    doc = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.organization_id == org_id, KnowledgeDocument.title == "Pilot Operations & Maintenance SLA Handbook")
        .first()
    )
    if not doc:
        raw = (
            b"Page 1: Harbor View Pilot Operations Handbook. "
            b"Emergency HVAC and water leakage incidents require certified vendor dispatch within 2 hours. "
            b"Maintenance expenditures exceeding $2,500 require Property Manager or Organization Admin approval prior to ERP work order creation."
        )
        doc = KnowledgeDocument(
            organization_id=org_id,
            title="Pilot Operations & Maintenance SLA Handbook",
            filename="pilot_ops_handbook.txt",
            file_type="txt",
            mime_type="text/plain",
            file_size=len(raw),
            category="SOP",
            status="processing",
            uploaded_by=current_user.full_name,
            summary="Pilot operations and maintenance SLA handbook",
        )
        db.add(doc)
        db.flush()
        process_document_sync(db, doc, raw)
        created["resources_created"].append(f"KnowledgeDocument:#{doc.id}")

    # 5. Seed sandbox connectors
    integs = ensure_org_integrations_seeded(db, org_id)
    created["integrations_seeded"] = len(integs)

    record_user_audit(
        db,
        current_user,
        action="INTERNAL_PILOT_INITIALIZED",
        resource=f"Organization #{org_id}",
        details=f"Provisioned pilot resources: {', '.join(created['resources_created']) or 'already present'}",
    )
    db.commit()
    return created


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def submit_pilot_feedback(
    payload: PilotFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fb = AIHumanFeedback(
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        user_name=current_user.full_name,
        trace_id="pilot-uat-feedback",
        rating="pilot_feedback",
        comment=json.dumps(payload.model_dump()),
        authorized_for_training=False,
    )
    db.add(fb)
    record_user_audit(
        db,
        current_user,
        action="PILOT_FEEDBACK_SUBMITTED",
        resource=f"Organization #{current_user.organization_id}",
        details=f"ease={payload.ease_of_use}, ai={payload.ai_usefulness}, rag={payload.retrieval_quality}",
    )
    db.commit()
    db.refresh(fb)
    return {"id": fb.id, "user_name": fb.user_name, "submitted": True, "created_at": fb.created_at.isoformat()}


@router.get("/feedback")
def list_pilot_feedback(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(AIHumanFeedback)
        .filter(
            AIHumanFeedback.organization_id == current_user.organization_id,
            AIHumanFeedback.rating == "pilot_feedback",
        )
        .order_by(AIHumanFeedback.id.desc())
        .limit(50)
        .all()
    )
    items = []
    for r in rows:
        try:
            parsed = json.loads(r.comment or "{}")
        except Exception:
            parsed = {"raw": r.comment}
        items.append(
            {
                "id": r.id,
                "user_name": r.user_name,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                **parsed,
            }
        )
    return {"feedback": items}
