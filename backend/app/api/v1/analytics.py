import csv
import io
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    AIAgent,
    ApprovalRequest,
    Customer,
    MaintenanceTicket,
    Property,
    User,
    Workflow,
    WorkflowExecution,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Reports"])


@router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics:read")),
):
    org_id = current_user.organization_id
    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).all()
    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    properties = db.query(Property).filter(Property.organization_id == org_id).all()
    workflows = db.query(Workflow).filter(Workflow.organization_id == org_id).all()
    runs = db.query(WorkflowExecution).filter(WorkflowExecution.organization_id == org_id).all()
    tickets = db.query(MaintenanceTicket).filter(MaintenanceTicket.organization_id == org_id).all()
    approvals = db.query(ApprovalRequest).filter(ApprovalRequest.organization_id == org_id).all()

    total_portfolio_value = sum(c.portfolio_value for c in customers)
    total_monthly_revenue = sum(p.monthly_revenue for p in properties)
    avg_occupancy = round(sum(p.occupancy_rate for p in properties) / len(properties), 1) if properties else 0.0
    total_ai_runs = sum(a.total_executions for a in agents)
    avg_ai_success = round(sum(a.success_rate for a in agents) / len(agents), 1) if agents else 0.0
    avg_ai_latency = int(sum(a.avg_latency_ms for a in agents) / len(agents)) if agents else 0

    wf_total_runs = sum(w.run_count for w in workflows)
    wf_avg_success = round(sum(w.success_rate for w in workflows) / len(workflows), 1) if workflows else 0.0

    segment_map: dict[str, dict] = {}
    for c in customers:
        s = segment_map.setdefault(c.segment, {"segment": c.segment, "customers": 0, "portfolio_value": 0.0})
        s["customers"] += 1
        s["portfolio_value"] += c.portfolio_value

    cat_map: dict[str, dict] = {}
    for t in tickets:
        c = cat_map.setdefault(t.category, {"category": t.category, "count": 0, "cost": 0.0})
        c["count"] += 1
        c["cost"] += t.estimated_cost

    return {
        "ai_performance": {
            "total_executions": total_ai_runs,
            "avg_success_rate": avg_ai_success,
            "avg_latency_ms": avg_ai_latency,
            "agents": [
                {"name": a.name, "executions": a.total_executions, "success_rate": a.success_rate, "latency_ms": a.avg_latency_ms}
                for a in agents
            ],
        },
        "business_metrics": {
            "total_portfolio_value": total_portfolio_value,
            "monthly_revenue": total_monthly_revenue,
            "avg_occupancy": avg_occupancy,
            "total_properties": len(properties),
            "by_segment": list(segment_map.values()),
            "maintenance_by_category": list(cat_map.values()),
        },
        "workflow_performance": {
            "active_workflows": sum(1 for w in workflows if w.status == "active"),
            "total_runs": wf_total_runs,
            "avg_success_rate": wf_avg_success,
            "approvals_total": len(approvals),
            "approvals_pending": sum(1 for a in approvals if a.status == "pending"),
            "recent_runs_count": len(runs),
            "workflows": [{"name": w.name, "runs": w.run_count, "success_rate": w.success_rate} for w in workflows],
        },
        "customer_activity": [
            {
                "id": c.id,
                "company": c.company,
                "name": c.name,
                "tier": c.tier,
                "status": c.status,
                "portfolio_value": c.portfolio_value,
                "properties_count": c.properties_count,
            }
            for c in customers
        ],
    }


@router.get("/export")
def export_report(
    report_type: str = Query(default="portfolio", pattern="^(portfolio|customers|maintenance|agents)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics:read")),
):
    org_id = current_user.organization_id
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "customers":
        writer.writerow(["ID", "Name", "Company", "Email", "Segment", "Tier", "Status", "Portfolio Value ($)"])
        for c in db.query(Customer).filter(Customer.organization_id == org_id).all():
            writer.writerow([c.id, c.name, c.company, c.email, c.segment, c.tier, c.status, c.portfolio_value])
    elif report_type == "maintenance":
        writer.writerow(["Ticket #", "Property", "Title", "Category", "Priority", "Status", "Assigned To", "Est. Cost ($)"])
        for t in db.query(MaintenanceTicket).filter(MaintenanceTicket.organization_id == org_id).all():
            writer.writerow([t.ticket_number, t.property_name, t.title, t.category, t.priority, t.status, t.assigned_to, t.estimated_cost])
    elif report_type == "agents":
        writer.writerow(["Agent", "Type", "Status", "Executions", "Success Rate (%)", "Avg Latency (ms)"])
        for a in db.query(AIAgent).filter(AIAgent.organization_id == org_id).all():
            writer.writerow([a.name, a.agent_type, a.status, a.total_executions, a.success_rate, a.avg_latency_ms])
    else:
        writer.writerow(["Code", "Property Name", "Type", "City", "Status", "Occupancy (%)", "Monthly Revenue ($)"])
        for p in db.query(Property).filter(Property.organization_id == org_id).all():
            writer.writerow([p.code, p.name, p.property_type, p.city, p.status, p.occupancy_rate, p.monthly_revenue])

    buf.seek(0)
    filename = f"propertyops_{report_type}_report.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
