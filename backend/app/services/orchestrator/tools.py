"""
Phase 5 Controlled Read-Only / Draft-Only Enterprise Agent Tool Registry.
STRICT PHASE 5 POLICY:
- Every tool checks the current user's RBAC permissions before executing.
- Every tool enforces organization_id tenant isolation (and customer ownership where applicable).
- NO automatic sensitive write operations, vendor dispatches, external calls, or record mutations.
- All tool invocations are logged as structured AgentToolCall audit records.
"""
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ...core.security import get_user_permissions
from ...models import (
    Customer,
    Integration,
    KnowledgeDocument,
    MaintenanceTicket,
    Property,
    User,
)
from ..rag.retriever import hybrid_retrieve

REGISTERED_TOOLS: List[Dict[str, str]] = [
    {
        "name": "search_knowledge_base",
        "category": "RAG & Policy",
        "mode": "read_only",
        "description": "Searches organization-isolated documents using Phase 4 hybrid RAG and returns verified citations.",
        "required_permission": "knowledge.view",
    },
    {
        "name": "get_document_details",
        "category": "RAG & Policy",
        "mode": "read_only",
        "description": "Retrieves metadata and chunk count for an authorized knowledge base document.",
        "required_permission": "knowledge.view",
    },
    {
        "name": "get_authorized_properties",
        "category": "Portfolio",
        "mode": "read_only",
        "description": "Retrieves authorized property listings, occupancy rates, and owner/tenant metadata.",
        "required_permission": "properties.view",
    },
    {
        "name": "get_authorized_customers",
        "category": "CRM",
        "mode": "read_only",
        "description": "Retrieves authorized customer accounts and segments within the user's organization.",
        "required_permission": "customers.view",
    },
    {
        "name": "search_maintenance_tickets",
        "category": "Maintenance",
        "mode": "read_only",
        "description": "Searches authorized maintenance tickets (customers see only their own tickets).",
        "required_permission": "tickets.view",
    },
    {
        "name": "get_permitted_analytics",
        "category": "Reporting",
        "mode": "read_only",
        "description": "Aggregates authorized portfolio KPIs without allowing arbitrary SQL execution.",
        "required_permission": "analytics.view",
    },
    {
        "name": "check_integration_capabilities",
        "category": "Integrations",
        "mode": "read_only",
        "description": "Inspects configured CRM/ERP/Email/WhatsApp/S3/BMS connectors and reports availability.",
        "required_permission": "integrations.view",
    },
    {
        "name": "prepare_ticket_draft",
        "category": "Maintenance Triage",
        "mode": "draft_only",
        "description": "Prepares a validated structured maintenance ticket draft without automatically mutating records.",
        "required_permission": "tickets.create",
    },
    {
        "name": "generate_support_summary",
        "category": "Customer Support",
        "mode": "draft_only",
        "description": "Generates a structured customer support & escalation summary.",
        "required_permission": "tickets.view",
    },
]


class ToolPermissionDenied(PermissionError):
    """Raised when the current user lacks the RBAC permission required for a tool."""


def _assert_permission(db: Session, user: User, required_permission: str) -> None:
    perms = set(get_user_permissions(db, user))
    if "*" in perms or required_permission in perms:
        return
    raise ToolPermissionDenied(f"User role '{user.role}' lacks required tool permission '{required_permission}'.")


def execute_tool(
    db: Session,
    user: User,
    agent_slug: str,
    tool_name: str,
    tool_input: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Executes a registered read-only/draft-only tool with RBAC verification,
    tenant isolation, timing, and structured error handling.
    """
    start = time.perf_counter()
    tool_meta = next((t for t in REGISTERED_TOOLS if t["name"] == tool_name), None)
    if not tool_meta:
        return {
            "agent": agent_slug,
            "tool": tool_name,
            "permission_checked": "unknown",
            "input": tool_input,
            "output": {},
            "status": "error",
            "duration_ms": 0,
            "error": f"Unknown tool '{tool_name}'",
        }

    req_perm = tool_meta["required_permission"]
    org_id = user.organization_id

    try:
        _assert_permission(db, user, req_perm)

        if tool_name == "search_knowledge_base":
            query = str(tool_input.get("query", "")).strip()
            top_k = int(tool_input.get("top_k", 3))
            hits = hybrid_retrieve(db, organization_id=org_id, query=query, top_k=top_k, mode="hybrid", min_score=0.22)
            out = {
                "matched_count": len(hits),
                "citations": [
                    {
                        "doc_id": h["doc_id"],
                        "title": h["title"],
                        "page": h["page"],
                        "source_location": h["source_location"],
                        "score": h["score"],
                        "snippet": h["snippet"],
                    }
                    for h in hits
                ],
            }

        elif tool_name == "get_document_details":
            doc_id = int(tool_input.get("doc_id", 0))
            doc = (
                db.query(KnowledgeDocument)
                .filter(KnowledgeDocument.id == doc_id, KnowledgeDocument.organization_id == org_id)
                .first()
            )
            out = (
                {"found": True, "id": doc.id, "title": doc.title, "category": doc.category, "chunk_count": doc.chunk_count}
                if doc
                else {"found": False}
            )

        elif tool_name == "get_authorized_properties":
            props = db.query(Property).filter(Property.organization_id == org_id).limit(10).all()
            out = {
                "count": len(props),
                "properties": [
                    {
                        "id": p.id,
                        "code": p.code,
                        "name": p.name,
                        "city": p.city,
                        "status": p.status,
                        "occupancy_rate": p.occupancy_rate,
                        "owner_name": p.owner_name,
                        "tenant_name": p.tenant_name,
                    }
                    for p in props
                ],
            }

        elif tool_name == "get_authorized_customers":
            custs = db.query(Customer).filter(Customer.organization_id == org_id).limit(10).all()
            out = {
                "count": len(custs),
                "customers": [
                    {"id": c.id, "name": c.name, "company": c.company, "tier": c.tier, "status": c.status}
                    for c in custs
                ],
            }

        elif tool_name == "search_maintenance_tickets":
            q = db.query(MaintenanceTicket).filter(MaintenanceTicket.organization_id == org_id)
            if user.role == "customer":
                q = q.filter(MaintenanceTicket.created_by_user_id == user.id)
            tickets = q.order_by(MaintenanceTicket.created_at.desc()).limit(10).all()
            out = {
                "open_count": sum(1 for t in tickets if t.status != "closed"),
                "high_or_critical_count": sum(1 for t in tickets if t.priority in ("critical", "high")),
                "tickets": [
                    {
                        "ticket_number": t.ticket_number,
                        "title": t.title,
                        "category": t.category,
                        "priority": t.priority,
                        "status": t.status,
                        "estimated_cost": t.estimated_cost,
                    }
                    for t in tickets[:5]
                ],
            }

        elif tool_name == "get_permitted_analytics":
            customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
            props = db.query(Property).filter(Property.organization_id == org_id).all()
            tickets = db.query(MaintenanceTicket).filter(MaintenanceTicket.organization_id == org_id).all()
            avg_occ = round(sum(p.occupancy_rate for p in props) / len(props), 1) if props else 0.0
            monthly_rev = round(sum(p.monthly_revenue for p in props), 2)
            out = {
                "total_customers": len(customers),
                "total_properties": len(props),
                "avg_occupancy_pct": avg_occ,
                "monthly_revenue_usd": monthly_rev,
                "portfolio_value_usd": round(sum(c.portfolio_value for c in customers), 2),
                "open_tickets": sum(1 for t in tickets if t.status != "closed"),
            }

        elif tool_name == "check_integration_capabilities":
            conns = db.query(Integration).filter(Integration.organization_id == org_id).all()
            out = {
                "total_connectors": len(conns),
                "connected": [{"name": c.name, "category": c.category, "provider": c.provider} for c in conns if c.status == "connected"],
                "unavailable": [{"name": c.name, "category": c.category, "status": c.status} for c in conns if c.status != "connected"],
            }

        elif tool_name == "prepare_ticket_draft":
            out = {
                "draft_only": True,
                "auto_executed": False,
                "ticket_draft": {
                    "title": str(tool_input.get("title", "Maintenance Investigation"))[:200],
                    "category": str(tool_input.get("category", "General")),
                    "priority": str(tool_input.get("priority", "medium")),
                    "property_reference": str(tool_input.get("property_reference", "Pending Confirmation")),
                    "customer_reference": str(tool_input.get("customer_reference", user.full_name)),
                    "recommended_next_step": str(tool_input.get("recommended_next_step", "Review draft and submit in Maintenance module")),
                },
            }

        else:  # generate_support_summary
            out = {
                "draft_only": True,
                "summary": {
                    "intent": str(tool_input.get("intent", "general_support")),
                    "escalation_recommended": bool(tool_input.get("escalation_recommended", False)),
                    "notes": str(tool_input.get("notes", "")),
                },
            }

        return {
            "agent": agent_slug,
            "tool": tool_name,
            "permission_checked": req_perm,
            "input": tool_input,
            "output": out,
            "status": "success",
            "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
            "error": "",
        }

    except ToolPermissionDenied as denied:
        return {
            "agent": agent_slug,
            "tool": tool_name,
            "permission_checked": req_perm,
            "input": tool_input,
            "output": {},
            "status": "denied",
            "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
            "error": str(denied),
        }
    except Exception as exc:
        return {
            "agent": agent_slug,
            "tool": tool_name,
            "permission_checked": req_perm,
            "input": tool_input,
            "output": {},
            "status": "error",
            "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
            "error": str(exc)[:300],
        }
