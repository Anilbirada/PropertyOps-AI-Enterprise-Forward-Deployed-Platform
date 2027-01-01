"""
Tenant-isolated Enterprise Tool Registry invoked by Phase 5 AI Agents.
Every tool strictly scopes database operations to organization_id.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from ...models import (
    ApprovalRequest,
    Customer,
    Integration,
    MaintenanceTicket,
    Organization,
    Property,
    Workflow,
)
from ..rag.retriever import hybrid_retrieve

REGISTERED_TOOLS: List[Dict[str, str]] = [
    {
        "name": "search_knowledge_base",
        "category": "RAG & Policy",
        "description": "Runs hybrid semantic + keyword retrieval over organization-isolated documents and returns verified citations.",
        "required_permission": "knowledge.view",
    },
    {
        "name": "list_open_tickets",
        "category": "Maintenance Operations",
        "description": "Queries live open, assigned, in-progress, and pending-approval maintenance tickets for SLA triage.",
        "required_permission": "tickets.view",
    },
    {
        "name": "query_portfolio_kpis",
        "category": "Executive Analytics",
        "description": "Aggregates live customer count, property count, average occupancy, and monthly recurring revenue.",
        "required_permission": "analytics.view",
    },
    {
        "name": "check_integration_health",
        "category": "Connector Mesh",
        "description": "Inspects live status and sync telemetry across CRM, ERP, Email, WhatsApp, S3, and BMS connectors.",
        "required_permission": "integrations.view",
    },
    {
        "name": "evaluate_workflow_gates",
        "category": "Workflow Automation",
        "description": "Evaluates active workflows and pending human-in-the-loop approval gates against organization spend thresholds.",
        "required_permission": "workflows.view",
    },
    {
        "name": "create_approval_gate",
        "category": "Human-in-the-Loop Governance",
        "description": "Creates a real audited ApprovalRequest in the Approval Centre when spend or risk exceeds policy thresholds.",
        "required_permission": "approvals.view",
    },
]


def tool_search_knowledge_base(db: Session, organization_id: int, query: str, top_k: int = 3) -> Dict[str, Any]:
    hits = hybrid_retrieve(db, organization_id=organization_id, query=query, top_k=top_k, mode="hybrid", min_score=0.22)
    return {
        "matched_count": len(hits),
        "citations": [
            {
                "doc_id": h["doc_id"],
                "title": h["title"],
                "source_location": h["source_location"],
                "score": h["score"],
                "snippet": h["snippet"],
            }
            for h in hits
        ],
    }


def tool_list_open_tickets(db: Session, organization_id: int) -> Dict[str, Any]:
    tickets = (
        db.query(MaintenanceTicket)
        .filter(
            MaintenanceTicket.organization_id == organization_id,
            MaintenanceTicket.status.in_(["open", "assigned", "in_progress", "pending_approval"]),
        )
        .order_by(MaintenanceTicket.created_at.desc())
        .all()
    )
    high_or_crit = [t for t in tickets if t.priority in ("critical", "high")]
    total_est = sum(t.estimated_cost for t in tickets)
    return {
        "open_count": len(tickets),
        "high_or_critical_count": len(high_or_crit),
        "total_estimated_cost": round(total_est, 2),
        "sample_tickets": [
            {
                "ticket_number": t.ticket_number,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "estimated_cost": t.estimated_cost,
            }
            for t in tickets[:5]
        ],
    }


def tool_query_portfolio_kpis(db: Session, organization_id: int) -> Dict[str, Any]:
    customers = db.query(Customer).filter(Customer.organization_id == organization_id).all()
    props = db.query(Property).filter(Property.organization_id == organization_id).all()
    avg_occ = round(sum(p.occupancy_rate for p in props) / len(props), 1) if props else 0.0
    monthly_rev = round(sum(p.monthly_revenue for p in props), 2)
    aum = round(sum(c.portfolio_value for c in customers), 2)
    return {
        "total_customers": len(customers),
        "total_properties": len(props),
        "avg_occupancy_pct": avg_occ,
        "monthly_revenue_usd": monthly_rev,
        "portfolio_value_usd": aum,
    }


def tool_check_integration_health(db: Session, organization_id: int) -> Dict[str, Any]:
    conns = db.query(Integration).filter(Integration.organization_id == organization_id).all()
    connected = [c.name for c in conns if c.status == "connected"]
    disconnected = [c.name for c in conns if c.status != "connected"]
    return {
        "total_connectors": len(conns),
        "connected_count": len(connected),
        "connected": connected,
        "disconnected": disconnected,
    }


def tool_evaluate_workflow_gates(db: Session, organization_id: int) -> Dict[str, Any]:
    org = db.query(Organization).filter(Organization.id == organization_id).first()
    threshold = org.ai_auto_approve_threshold if org else 2500.0
    active_wfs = db.query(Workflow).filter(Workflow.organization_id == organization_id, Workflow.status == "active").count()
    pending_apprs = db.query(ApprovalRequest).filter(ApprovalRequest.organization_id == organization_id, ApprovalRequest.status == "pending").count()
    return {
        "auto_approve_threshold_usd": threshold,
        "active_workflows": active_wfs,
        "pending_approvals": pending_apprs,
    }


def tool_create_approval_gate(
    db: Session,
    organization_id: int,
    actor_name: str,
    title: str,
    description: str,
    amount: float = 0.0,
    category: str = "Workflow Action",
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    appr = ApprovalRequest(
        organization_id=organization_id,
        title=title[:240],
        category=category,
        description=description,
        requested_by=f"Multi-Agent Supervisor ({actor_name})",
        priority="high",
        amount=max(0.0, amount),
        status="pending",
        audit_trail=[
            {
                "action": "created",
                "actor": "Multi-Agent Supervisor",
                "note": f"HITL gate triggered on behalf of {actor_name}",
                "timestamp": now.isoformat(),
            }
        ],
    )
    db.add(appr)
    db.flush()
    return {"approval_id": appr.id, "title": appr.title, "status": appr.status, "amount": appr.amount}
