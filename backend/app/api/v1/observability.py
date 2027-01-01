"""
Phase 8 Enterprise Observability, AI Evaluation, Cost & Alerting REST APIs.
All endpoints enforce JWT auth, RBAC, and strict organization_id tenant isolation.
"""
from collections import Counter
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    AIAgent,
    AIEvaluationResult,
    AIEvaluationRun,
    AIHumanFeedback,
    AgentExecution,
    AgentToolCall,
    ApplicationAlert,
    IncidentRecord,
    Integration,
    IntegrationExecution,
    LLMUsageRecord,
    MonitoringTrace,
    User,
    WorkflowExecution,
    WorkflowExecutionStep,
)
from ...services.audit_service import record_user_audit
from ...services.observability.alerts import acknowledge_alert, raise_or_deduplicate_alert, resolve_alert
from ...services.observability.evaluator import run_rag_evaluation_suite
from ...services.observability.langfuse_bridge import (
    ensure_org_pricing_seeded,
    langfuse_status,
    record_trace,
)
from ...services.observability.metrics import metrics_registry

router = APIRouter(prefix="/observability", tags=["Observability & AI Evaluation"])


class FeedbackCreateRequest(BaseModel):
    trace_id: str = ""
    conversation_id: Optional[int] = None
    agent_execution_id: Optional[int] = None
    rating: str = Field(
        ...,
        pattern="^(helpful|not_helpful|incorrect|incomplete|incorrect_citation|escalation_required)$",
    )
    comment: str = Field(default="", max_length=2000)
    authorized_for_training: bool = False


class AlertCreateRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    title: str = Field(..., min_length=3, max_length=220)
    message: str = Field(..., min_length=3, max_length=2000)
    severity: str = Field(default="warning", pattern="^(info|warning|high|critical)$")
    service: str = "backend-api"
    trace_id: str = ""
    fingerprint: Optional[str] = None


class AlertResolveRequest(BaseModel):
    notes: str = Field(default="", max_length=2000)


class TraceCreateRequest(BaseModel):
    trace_id: Optional[str] = None
    span_type: str = Field(default="llm", pattern="^(api|llm|langgraph|rag|workflow|integration)$")
    name: str = Field(..., min_length=2, max_length=180)
    agent_slug: str = ""
    provider: str = "local_enterprise"
    model_name: str = "propertyops-enterprise-v1"
    prompt_version: str = "v1"
    status: str = Field(default="ok", pattern="^(ok|error)$")
    duration_ms: int = Field(default=10, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    error_message: str = ""
    simulate_exporter_failure: bool = False


@router.get("/overview")
def get_observability_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    snap = metrics_registry.snapshot()
    open_alerts = (
        db.query(ApplicationAlert)
        .filter(ApplicationAlert.organization_id == org_id, ApplicationAlert.status != "resolved")
        .count()
    )
    open_incidents = (
        db.query(IncidentRecord)
        .filter(IncidentRecord.organization_id == org_id, IncidentRecord.status != "resolved")
        .count()
    )
    total_traces = db.query(MonitoringTrace).filter(MonitoringTrace.organization_id == org_id).count()

    return {
        "system_health": "healthy" if db_ok and open_incidents == 0 else "degraded",
        "availability_pct": round(100.0 - snap["error_rate_pct"], 2),
        "database_healthy": db_ok,
        "langfuse": langfuse_status(),
        "active_alerts": open_alerts,
        "active_incidents": open_incidents,
        "total_traces": total_traces,
        "api_metrics": snap,
    }


@router.get("/agents")
def get_agent_monitoring_profiles(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).order_by(AIAgent.id.asc()).all()
    execs = db.query(AgentExecution).filter(AgentExecution.organization_id == org_id).all()
    tools = db.query(AgentToolCall).filter(AgentToolCall.organization_id == org_id).all()
    usages = db.query(LLMUsageRecord).filter(LLMUsageRecord.organization_id == org_id).all()

    profiles = []
    for ag in agents:
        ag_execs = [e for e in execs if e.agent_id == ag.id]
        exec_ids = {e.id for e in ag_execs}
        ag_tools = [t for t in tools if t.execution_id in exec_ids]
        ag_usage = [u for u in usages if u.execution_id in exec_ids]

        total = len(ag_execs)
        succ = sum(1 for e in ag_execs if e.status == "completed")
        fail = sum(1 for e in ag_execs if e.status == "failed")
        avg_lat = round(sum(e.latency_ms or 0 for e in ag_execs) / total, 1) if total else 0.0
        total_tokens = sum(u.total_tokens or 0 for u in ag_usage) or sum(e.tokens_used or 0 for e in ag_execs)
        avg_tokens = round(total_tokens / total, 1) if total else 0.0
        tool_ok = sum(1 for t in ag_tools if t.status == "success")
        tool_fail = sum(1 for t in ag_tools if t.status != "success")
        escalations = sum(1 for e in ag_execs if "escalat" in (e.output_summary or "").lower())

        profiles.append(
            {
                "agent_id": ag.id,
                "slug": ag.slug,
                "name": ag.name,
                "status": ag.status,
                "model": ag.model,
                "total_executions": total,
                "successful_executions": succ,
                "failed_executions": fail,
                "success_rate_pct": round((succ / total) * 100.0, 1) if total else 100.0,
                "avg_latency_ms": avg_lat,
                "avg_tokens": avg_tokens,
                "total_tokens": total_tokens,
                "tool_calls_succeeded": tool_ok,
                "tool_calls_failed": tool_fail,
                "human_escalation_rate_pct": round((escalations / total) * 100.0, 1) if total else 0.0,
            }
        )
    return {"agents": profiles}


@router.get("/workflows")
def get_workflow_reliability(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    execs = db.query(WorkflowExecution).filter(WorkflowExecution.organization_id == org_id).all()
    steps = db.query(WorkflowExecutionStep).filter(WorkflowExecutionStep.organization_id == org_id).all()

    total = len(execs)
    completed = sum(1 for e in execs if e.status == "completed")
    failed = sum(1 for e in execs if e.status == "failed")
    running = sum(1 for e in execs if e.status in ("running", "queued", "scheduled", "awaiting_approval"))
    cancelled = sum(1 for e in execs if e.status == "cancelled")
    timeouts = sum(1 for e in execs if "timeout" in (e.error_message or "").lower())
    avg_dur = round(sum(e.duration_ms or 0 for e in execs) / total, 1) if total else 0.0
    total_retries = sum(e.retry_count or 0 for e in execs)

    failed_nodes = Counter(s.node_key for s in steps if s.status == "failed")
    return {
        "total_executions": total,
        "completed": completed,
        "failed": failed,
        "running_or_paused": running,
        "cancelled": cancelled,
        "timeouts": timeouts,
        "total_retries": total_retries,
        "avg_duration_ms": avg_dur,
        "success_rate_pct": round((completed / total) * 100.0, 1) if total else 100.0,
        "frequently_failing_nodes": [{"node_key": k, "failures": v} for k, v in failed_nodes.most_common(5)],
        "recent_failures": [
            {
                "id": e.id,
                "workflow_name": e.workflow_name,
                "current_node_id": e.current_node_id,
                "error_message": e.error_message,
                "started_at": e.started_at.isoformat() if e.started_at else None,
            }
            for e in sorted(execs, key=lambda x: x.id, reverse=True)
            if e.status == "failed"
        ][:10],
    }


@router.get("/integrations")
def get_integration_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    integs = db.query(Integration).filter(Integration.organization_id == org_id).all()
    execs = db.query(IntegrationExecution).filter(IntegrationExecution.organization_id == org_id).all()

    total_ops = len(execs)
    failed_ops = sum(1 for e in execs if e.status == "failed")
    avg_lat = round(sum(e.duration_ms or 0 for e in execs) / total_ops, 1) if total_ops else 0.0

    return {
        "total_integrations": len(integs),
        "connected": sum(1 for i in integs if i.status == "connected"),
        "disconnected": sum(1 for i in integs if i.status == "disconnected"),
        "degraded": sum(1 for i in integs if i.status == "degraded"),
        "total_operations": total_ops,
        "failed_operations": failed_ops,
        "failure_rate_pct": round((failed_ops / total_ops) * 100.0, 1) if total_ops else 0.0,
        "avg_external_latency_ms": avg_lat,
        "connectors": [
            {
                "id": i.id,
                "slug": i.slug,
                "name": i.name,
                "mode": i.mode,
                "status": i.status,
                "records_synced": i.records_synced,
                "last_error": i.last_error,
                "last_sync_at": i.last_sync_at.isoformat() if i.last_sync_at else None,
            }
            for i in integs
        ],
    }


@router.get("/costs")
def get_ai_cost_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    pricing = ensure_org_pricing_seeded(db, org_id)
    db.commit()

    usages = db.query(LLMUsageRecord).filter(LLMUsageRecord.organization_id == org_id).all()
    traces = db.query(MonitoringTrace).filter(MonitoringTrace.organization_id == org_id).all()

    in_tokens = sum(u.prompt_tokens or 0 for u in usages) + sum(t.input_tokens or 0 for t in traces)
    out_tokens = sum(u.completion_tokens or 0 for u in usages) + sum(t.output_tokens or 0 for t in traces)
    est_cost = round(
        sum(u.estimated_cost_usd or 0.0 for u in usages) + sum(t.estimated_cost_usd or 0.0 for t in traces),
        6,
    )

    by_model: Dict[str, Dict[str, Any]] = {}
    for u in usages:
        key = f"{u.provider}/{u.model}"
        entry = by_model.setdefault(key, {"provider": u.provider, "model": u.model, "calls": 0, "tokens": 0, "estimated_cost_usd": 0.0})
        entry["calls"] += 1
        entry["tokens"] += u.total_tokens or 0
        entry["estimated_cost_usd"] = round(entry["estimated_cost_usd"] + (u.estimated_cost_usd or 0.0), 6)

    for t in traces:
        if t.model_name:
            key = f"{t.provider}/{t.model_name}"
            entry = by_model.setdefault(key, {"provider": t.provider, "model": t.model_name, "calls": 0, "tokens": 0, "estimated_cost_usd": 0.0})
            entry["calls"] += 1
            entry["tokens"] += (t.input_tokens or 0) + (t.output_tokens or 0)
            entry["estimated_cost_usd"] = round(entry["estimated_cost_usd"] + (t.estimated_cost_usd or 0.0), 6)

    budget_usd = pricing[0].monthly_budget_usd if pricing else 500.0
    warn_usd = pricing[0].monthly_warning_usd if pricing else 250.0
    return {
        "is_estimated": True,
        "billing_disclaimer": "Costs are estimated from versioned provider pricing tables and do not represent actual cloud invoices.",
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "total_tokens": in_tokens + out_tokens,
        "total_llm_calls": len(usages) + sum(1 for t in traces if t.span_type in ("llm", "langgraph")),
        "estimated_cost_usd": est_cost,
        "monthly_warning_usd": warn_usd,
        "monthly_budget_usd": budget_usd,
        "budget_status": "exceeded" if est_cost >= budget_usd else ("warning" if est_cost >= warn_usd else "healthy"),
        "by_model": list(by_model.values()),
        "pricing_catalog": [
            {
                "provider": p.provider,
                "model_name": p.model_name,
                "version": p.version,
                "input_cost_per_1k_usd": p.input_cost_per_1k_usd,
                "output_cost_per_1k_usd": p.output_cost_per_1k_usd,
                "is_estimated": p.is_estimated,
            }
            for p in pricing
        ],
    }


@router.post("/traces", status_code=status.HTTP_201_CREATED)
def create_trace_span(
    payload: TraceCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    tid = payload.trace_id or getattr(request.state, "trace_id", None)
    row = record_trace(
        db=db,
        org_id=current_user.organization_id,
        span_type=payload.span_type,
        name=payload.name,
        trace_id=tid,
        agent_slug=payload.agent_slug,
        provider=payload.provider,
        model_name=payload.model_name,
        prompt_version=payload.prompt_version,
        status=payload.status,
        duration_ms=payload.duration_ms,
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
        metadata=payload.metadata,
        error_message=payload.error_message,
        simulate_exporter_failure=payload.simulate_exporter_failure,
    )
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "trace_id": row.trace_id,
        "span_type": row.span_type,
        "name": row.name,
        "status": row.status,
        "estimated_cost_usd": row.estimated_cost_usd,
        "masked_metadata": row.masked_metadata,
        "error_message": row.error_message,
    }


@router.get("/traces")
def list_traces(
    span_type: Optional[str] = Query(default=None),
    agent_slug: Optional[str] = Query(default=None),
    model_name: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    query = db.query(MonitoringTrace).filter(MonitoringTrace.organization_id == current_user.organization_id)
    if span_type and span_type != "all":
        query = query.filter(MonitoringTrace.span_type == span_type)
    if agent_slug and agent_slug != "all":
        query = query.filter(MonitoringTrace.agent_slug == agent_slug)
    if model_name and model_name != "all":
        query = query.filter(MonitoringTrace.model_name == model_name)
    if status_filter and status_filter != "all":
        query = query.filter(MonitoringTrace.status == status_filter)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter((MonitoringTrace.trace_id.ilike(like)) | (MonitoringTrace.name.ilike(like)))

    rows = query.order_by(MonitoringTrace.id.desc()).limit(100).all()
    return {
        "traces": [
            {
                "id": t.id,
                "trace_id": t.trace_id,
                "span_type": t.span_type,
                "service": t.service,
                "name": t.name,
                "agent_slug": t.agent_slug,
                "provider": t.provider,
                "model_name": t.model_name,
                "prompt_version": t.prompt_version,
                "status": t.status,
                "duration_ms": t.duration_ms,
                "input_tokens": t.input_tokens,
                "output_tokens": t.output_tokens,
                "estimated_cost_usd": t.estimated_cost_usd,
                "masked_metadata": t.masked_metadata or {},
                "error_message": t.error_message,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in rows
        ]
    }


@router.get("/traces/{trace_id}")
def get_trace_by_id(
    trace_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    spans = (
        db.query(MonitoringTrace)
        .filter(
            MonitoringTrace.organization_id == current_user.organization_id,
            MonitoringTrace.trace_id == trace_id,
        )
        .order_by(MonitoringTrace.id.asc())
        .all()
    )
    if not spans:
        raise HTTPException(status_code=404, detail="Trace not found")
    return {
        "trace_id": trace_id,
        "span_count": len(spans),
        "spans": [
            {
                "id": s.id,
                "span_type": s.span_type,
                "name": s.name,
                "agent_slug": s.agent_slug,
                "model_name": s.model_name,
                "status": s.status,
                "duration_ms": s.duration_ms,
                "input_tokens": s.input_tokens,
                "output_tokens": s.output_tokens,
                "estimated_cost_usd": s.estimated_cost_usd,
                "masked_metadata": s.masked_metadata or {},
                "error_message": s.error_message,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in spans
        ],
    }


@router.post("/evaluations/run")
def run_evaluation_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    res = run_rag_evaluation_suite(db, current_user)
    record_user_audit(
        db,
        current_user,
        action="AI_EVALUATION_RUN",
        resource=f"Evaluation Run #{res['run_id']}",
        details=f"Passed {res['passed_cases']}/{res['total_cases']} cases, groundedness={res['avg_groundedness']}",
    )
    db.commit()
    return res


@router.get("/evaluations")
def list_evaluation_runs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    runs = (
        db.query(AIEvaluationRun)
        .filter(AIEvaluationRun.organization_id == current_user.organization_id)
        .order_by(AIEvaluationRun.id.desc())
        .limit(20)
        .all()
    )
    return {
        "runs": [
            {
                "id": r.id,
                "run_type": r.run_type,
                "status": r.status,
                "total_cases": r.total_cases,
                "passed_cases": r.passed_cases,
                "avg_context_precision": r.avg_context_precision,
                "avg_context_recall": r.avg_context_recall,
                "avg_citation_accuracy": r.avg_citation_accuracy,
                "avg_groundedness": r.avg_groundedness,
                "avg_relevance": r.avg_relevance,
                "avg_latency_ms": r.avg_latency_ms,
                "triggered_by": r.triggered_by,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }


@router.get("/evaluations/{run_id}")
def get_evaluation_run_detail(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    run = (
        db.query(AIEvaluationRun)
        .filter(AIEvaluationRun.id == run_id, AIEvaluationRun.organization_id == current_user.organization_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    results = (
        db.query(AIEvaluationResult)
        .filter(AIEvaluationResult.run_id == run.id, AIEvaluationResult.organization_id == current_user.organization_id)
        .order_by(AIEvaluationResult.id.asc())
        .all()
    )
    return {
        "id": run.id,
        "status": run.status,
        "total_cases": run.total_cases,
        "passed_cases": run.passed_cases,
        "avg_context_precision": run.avg_context_precision,
        "avg_context_recall": run.avg_context_recall,
        "avg_citation_accuracy": run.avg_citation_accuracy,
        "avg_groundedness": run.avg_groundedness,
        "avg_relevance": run.avg_relevance,
        "avg_latency_ms": run.avg_latency_ms,
        "results": [
            {
                "case_key": x.case_key,
                "category": x.category,
                "question": x.question,
                "expected_docs": x.expected_docs,
                "retrieved_docs": x.retrieved_docs,
                "context_precision": x.context_precision,
                "context_recall": x.context_recall,
                "citation_accuracy": x.citation_accuracy,
                "groundedness": x.groundedness,
                "relevance": x.relevance,
                "latency_ms": x.latency_ms,
                "passed": x.passed,
                "notes": x.notes,
            }
            for x in results
        ],
    }


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def submit_ai_feedback(
    payload: FeedbackCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    fb = AIHumanFeedback(
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        user_name=current_user.full_name,
        trace_id=payload.trace_id,
        conversation_id=payload.conversation_id,
        agent_execution_id=payload.agent_execution_id,
        rating=payload.rating,
        comment=payload.comment.strip(),
        authorized_for_training=bool(payload.authorized_for_training),
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {
        "id": fb.id,
        "rating": fb.rating,
        "trace_id": fb.trace_id,
        "authorized_for_training": fb.authorized_for_training,
        "created_at": fb.created_at.isoformat() if fb.created_at else None,
    }


@router.get("/feedback")
def list_ai_feedback(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    rows = (
        db.query(AIHumanFeedback)
        .filter(AIHumanFeedback.organization_id == current_user.organization_id)
        .order_by(AIHumanFeedback.id.desc())
        .limit(50)
        .all()
    )
    return {
        "feedback": [
            {
                "id": f.id,
                "user_name": f.user_name,
                "trace_id": f.trace_id,
                "rating": f.rating,
                "comment": f.comment,
                "authorized_for_training": f.authorized_for_training,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in rows
        ]
    }


@router.get("/alerts")
def list_alerts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    q = db.query(ApplicationAlert).filter(ApplicationAlert.organization_id == current_user.organization_id)
    if status_filter and status_filter != "all":
        q = q.filter(ApplicationAlert.status == status_filter)
    rows = q.order_by(ApplicationAlert.id.desc()).limit(50).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "fingerprint": a.fingerprint,
                "severity": a.severity,
                "category": a.category,
                "service": a.service,
                "trace_id": a.trace_id,
                "title": a.title,
                "message": a.message,
                "status": a.status,
                "occurrence_count": a.occurrence_count,
                "acknowledged_by": a.acknowledged_by,
                "resolution_notes": a.resolution_notes,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in rows
        ]
    }


@router.post("/alerts", status_code=status.HTTP_201_CREATED)
def create_alert_endpoint(
    payload: AlertCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    res = raise_or_deduplicate_alert(
        db=db,
        org_id=current_user.organization_id,
        category=payload.category,
        title=payload.title,
        message=payload.message,
        severity=payload.severity,
        service=payload.service,
        trace_id=payload.trace_id,
        fingerprint=payload.fingerprint,
    )
    db.commit()
    return res


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert_endpoint(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    alert = (
        db.query(ApplicationAlert)
        .filter(ApplicationAlert.id == alert_id, ApplicationAlert.organization_id == current_user.organization_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    acknowledge_alert(db, alert, current_user.full_name)
    db.commit()
    return {"id": alert.id, "status": alert.status, "acknowledged_by": alert.acknowledged_by}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert_endpoint(
    alert_id: int,
    payload: AlertResolveRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    alert = (
        db.query(ApplicationAlert)
        .filter(ApplicationAlert.id == alert_id, ApplicationAlert.organization_id == current_user.organization_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    resolve_alert(db, alert, current_user.full_name, payload.notes if payload else "")
    db.commit()
    return {"id": alert.id, "status": alert.status, "resolution_notes": alert.resolution_notes}
