from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    AIAgent,
    AgentExecution,
    ApprovalRequest,
    AuditLog,
    Customer,
    KnowledgeDocument,
    MaintenanceTicket,
    Property,
    User,
    Workflow,
    WorkflowExecution,
)

router = APIRouter(prefix="/dashboard", tags=["Executive Dashboard"])


@router.get("/overview")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    org_id = current_user.organization_id
    settings = get_settings()

    total_customers = db.query(Customer).filter(Customer.organization_id == org_id).count()
    active_customers = (
        db.query(Customer)
        .filter(Customer.organization_id == org_id, Customer.status == "active")
        .count()
    )

    properties = db.query(Property).filter(Property.organization_id == org_id).all()
    total_properties = len(properties)
    avg_occupancy = round(sum(p.occupancy_rate for p in properties) / total_properties, 1) if total_properties else 0.0
    monthly_revenue = sum(p.monthly_revenue for p in properties)

    active_tickets = (
        db.query(MaintenanceTicket)
        .filter(
            MaintenanceTicket.organization_id == org_id,
            MaintenanceTicket.status.in_(["open", "assigned", "in_progress", "pending_approval"]),
        )
        .count()
    )
    critical_tickets = (
        db.query(MaintenanceTicket)
        .filter(
            MaintenanceTicket.organization_id == org_id,
            MaintenanceTicket.priority == "critical",
            MaintenanceTicket.status != "closed",
        )
        .count()
    )

    pending_approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.organization_id == org_id, ApprovalRequest.status == "pending")
        .count()
    )
    approved_count = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.organization_id == org_id, ApprovalRequest.status == "approved")
        .count()
    )

    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).all()
    total_ai_tasks = sum(a.total_executions for a in agents)
    avg_ai_success = round(sum(a.success_rate for a in agents) / len(agents), 1) if agents else 0.0

    indexed_docs = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.organization_id == org_id, KnowledgeDocument.status == "indexed")
        .count()
    )
    active_workflows = (
        db.query(Workflow)
        .filter(Workflow.organization_id == org_id, Workflow.status == "active")
        .count()
    )

    # Real DB-aggregated revenue by property (no hardcoded fake trends)
    portfolio_revenue_series = [
        {
            "month": p.code,
            "name": p.name,
            "revenue": round(p.monthly_revenue, 2),
            "occupancy": p.occupancy_rate,
        }
        for p in sorted(properties, key=lambda x: x.monthly_revenue, reverse=True)
    ]

    type_buckets: dict[str, dict] = {}
    for p in properties:
        bucket = type_buckets.setdefault(p.property_type, {"type": p.property_type, "count": 0, "revenue": 0.0})
        bucket["count"] += 1
        bucket["revenue"] += p.monthly_revenue

    agent_chart = [
        {
            "name": a.name.replace(" Agent", ""),
            "executions": a.total_executions,
            "success_rate": a.success_rate,
            "latency_ms": a.avg_latency_ms,
        }
        for a in agents
    ]

    recent_logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
        .all()
    )
    recent_executions = (
        db.query(AgentExecution)
        .filter(AgentExecution.organization_id == org_id)
        .order_by(AgentExecution.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "kpis": {
            "total_customers": total_customers,
            "active_customers": active_customers,
            "total_properties": total_properties,
            "avg_occupancy": avg_occupancy,
            "monthly_revenue": monthly_revenue,
            "active_maintenance": active_tickets,
            "critical_maintenance": critical_tickets,
            "pending_approvals": pending_approvals,
            "approved_count": approved_count,
            "ai_tasks_total": total_ai_tasks,
            "ai_success_rate": avg_ai_success,
            "indexed_documents": indexed_docs,
            "active_workflows": active_workflows,
        },
        "charts": {
            "performance_series": portfolio_revenue_series,
            "portfolio_by_type": list(type_buckets.values()),
            "agent_performance": agent_chart,
        },
        "recent_activity": [
            {
                "id": log.id,
                "actor": log.actor,
                "action": log.action,
                "resource": log.resource,
                "details": log.details,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ],
        "recent_agent_executions": [
            {
                "id": e.id,
                "agent_name": e.agent_name,
                "status": e.status,
                "latency_ms": e.latency_ms,
                "output_summary": e.output_summary,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_executions
        ],
        "dev_seed_active": settings.SEED_DEV_DATA,
    }


@router.get("/activities")
def get_dashboard_activities(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    org_id = current_user.organization_id
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    wf_runs = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.organization_id == org_id)
        .order_by(WorkflowExecution.started_at.desc())
        .limit(10)
        .all()
    )
    return {
        "activities": [
            {
                "id": l.id,
                "actor": l.actor,
                "actor_role": l.actor_role,
                "action": l.action,
                "resource": l.resource,
                "details": l.details,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
        "workflow_executions": [
            {
                "id": r.id,
                "workflow_name": r.workflow_name,
                "status": r.status,
                "assigned_to": r.assigned_to,
                "started_at": r.started_at.isoformat(),
            }
            for r in wf_runs
        ],
    }
