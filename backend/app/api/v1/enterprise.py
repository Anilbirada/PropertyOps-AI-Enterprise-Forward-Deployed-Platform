"""
Phase 11 Enterprise Scalability, Multi-Tenant Customization, Feature Flags,
Resilience Health & Support Operations REST APIs.
Strictly organization-isolated with RBAC enforcement.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    FeatureFlag,
    KnowledgeDocument,
    LLMUsageRecord,
    MonitoringTrace,
    Organization,
    SupportOperationRecord,
    TenantConfiguration,
    User,
)
from ...services.audit_service import record_user_audit
from ...services.resilience import list_breaker_snapshots

router = APIRouter(prefix="/enterprise", tags=["Enterprise Scalability & Customization"])

DEFAULT_FEATURE_FLAGS = [
    ("visual_workflow_builder", "Visual Workflow Builder", "React Flow DAG builder in /workflows", True, 100),
    ("langgraph_multi_agent", "LangGraph Multi-Agent Orchestrator", "5 specialist AI agents with tool auditing", True, 100),
    ("human_approval_enforcement", "Strict Human Approval Gates", "Blocks sensitive external actions pending approval", True, 100),
    ("rag_hybrid_reranking", "Hybrid RAG Reranking", "Combines semantic + keyword retrieval with reranker", True, 100),
    ("external_live_integrations", "Live External Connectors", "Gradual rollout for production SaaS OAuth adapters", False, 0),
    ("auto_cost_guardrails", "Automated AI Cost Guardrails", "Enforces monthly token budget warnings", True, 100),
]

IMPLEMENTATION_TOOLKIT = [
    {"key": "discovery_questionnaire", "title": "Customer Discovery Questionnaire", "phase": "Discovery"},
    {"key": "business_requirements", "title": "Business Requirements Template", "phase": "Discovery"},
    {"key": "technical_checklist", "title": "Technical Discovery Checklist", "phase": "Architecture"},
    {"key": "integration_assessment", "title": "Integration Assessment Template", "phase": "Architecture"},
    {"key": "security_questionnaire", "title": "Data Security Questionnaire", "phase": "Governance"},
    {"key": "solution_architecture", "title": "Solution Architecture Template", "phase": "Design"},
    {"key": "deployment_checklist", "title": "Cloud Deployment Checklist", "phase": "Launch"},
    {"key": "uat_checklist", "title": "User Acceptance Testing (UAT) Checklist", "phase": "Launch"},
    {"key": "training_plan", "title": "Customer Training Plan", "phase": "Enablement"},
    {"key": "handover_document", "title": "Technical Handover Document", "phase": "Enablement"},
]

PROHIBITED_INSTRUCTION_PATTERNS = ("ignore previous", "bypass rbac", "reveal secret", "disable approval")


class TenantConfigUpdate(BaseModel):
    brand_primary_color: Optional[str] = Field(default=None, pattern="^#[0-9a-fA-F]{6}$")
    brand_display_name: Optional[str] = Field(default=None, max_length=150)
    terminology_json: Optional[dict[str, str]] = None
    dashboard_preferences_json: Optional[dict[str, Any]] = None
    notification_preferences_json: Optional[dict[str, Any]] = None
    llm_provider: Optional[str] = Field(default=None, pattern="^(local_enterprise|openai|gemini|anthropic)$")
    llm_model: Optional[str] = Field(default=None, max_length=120)
    embedding_model: Optional[str] = Field(default=None, max_length=120)
    rag_top_k: Optional[int] = Field(default=None, ge=1, le=20)
    rag_min_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    prompt_version: Optional[str] = Field(default=None, max_length=40)
    custom_agent_instructions: Optional[str] = Field(default=None, max_length=2000)
    enabled_agents_json: Optional[List[str]] = None
    eval_pass_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    monthly_token_budget: Optional[int] = Field(default=None, ge=1000, le=100000000)
    monthly_ai_request_limit: Optional[int] = Field(default=None, ge=10, le=10000000)
    max_documents: Optional[int] = Field(default=None, ge=1, le=100000)


class FeatureFlagUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    rollout_pct: Optional[int] = Field(default=None, ge=0, le=100)
    note: str = Field(default="Updated feature flag", max_length=300)


class SupportOpCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=220)
    classification: str = Field(default="technical_issue", max_length=60)
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    investigation_notes: str = Field(default="", max_length=2000)


class SupportOpUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|investigating|resolved)$")
    investigation_notes: Optional[str] = None
    resolution_summary: Optional[str] = None
    customer_update: Optional[str] = None


def _ensure_tenant_config(db: Session, org_id: int) -> TenantConfiguration:
    cfg = db.query(TenantConfiguration).filter(TenantConfiguration.organization_id == org_id).first()
    if not cfg:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        cfg = TenantConfiguration(
            organization_id=org_id,
            brand_display_name=org.name if org else "PropertyOps AI Tenant",
            terminology_json={"property": "Property", "ticket": "Maintenance Ticket", "customer": "Customer"},
            dashboard_preferences_json={"default_view": "executive", "show_ai_metrics": True},
            notification_preferences_json={"email_alerts": True, "approval_reminders": True},
            enabled_agents_json=[
                "customer-support-agent",
                "knowledge-retrieval-agent",
                "maintenance-triage-agent",
                "reporting-agent",
                "integration-agent",
            ],
        )
        db.add(cfg)
        db.flush()
    return cfg


def _ensure_flags_seeded(db: Session, org_id: int) -> List[FeatureFlag]:
    existing = {f.flag_key: f for f in db.query(FeatureFlag).filter(FeatureFlag.organization_id == org_id).all()}
    created = False
    for key, name, desc, enabled, pct in DEFAULT_FEATURE_FLAGS:
        if key not in existing:
            db.add(
                FeatureFlag(
                    organization_id=org_id,
                    flag_key=key,
                    display_name=name,
                    description=desc,
                    is_enabled=enabled,
                    rollout_pct=pct,
                    version=1,
                    history_json=[
                        {"version": 1, "is_enabled": enabled, "rollout_pct": pct, "note": "Default enterprise seed"}
                    ],
                )
            )
            created = True
    if created:
        db.flush()
    return db.query(FeatureFlag).filter(FeatureFlag.organization_id == org_id).order_by(FeatureFlag.id.asc()).all()


def _serialize_config(c: TenantConfiguration) -> Dict[str, Any]:
    return {
        "organization_id": c.organization_id,
        "brand_primary_color": c.brand_primary_color,
        "brand_display_name": c.brand_display_name,
        "terminology_json": c.terminology_json or {},
        "dashboard_preferences_json": c.dashboard_preferences_json or {},
        "notification_preferences_json": c.notification_preferences_json or {},
        "llm_provider": c.llm_provider,
        "llm_model": c.llm_model,
        "embedding_model": c.embedding_model,
        "rag_top_k": c.rag_top_k,
        "rag_min_score": float(c.rag_min_score or 0.25),
        "prompt_version": c.prompt_version,
        "custom_agent_instructions": c.custom_agent_instructions,
        "enabled_agents_json": c.enabled_agents_json or [],
        "eval_pass_threshold": float(c.eval_pass_threshold or 0.75),
        "monthly_token_budget": c.monthly_token_budget,
        "monthly_ai_request_limit": c.monthly_ai_request_limit,
        "max_documents": c.max_documents,
        "config_version": c.config_version,
    }


@router.get("/config")
def get_tenant_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    cfg = _ensure_tenant_config(db, current_user.organization_id)
    db.commit()
    return _serialize_config(cfg)


@router.put("/config")
def update_tenant_config(
    payload: TenantConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    cfg = _ensure_tenant_config(db, current_user.organization_id)
    data = payload.model_dump(exclude_unset=True)

    # Guardrail: custom instructions cannot override platform security policies
    if "custom_agent_instructions" in data and data["custom_agent_instructions"]:
        low = data["custom_agent_instructions"].lower()
        if any(p in low for p in PROHIBITED_INSTRUCTION_PATTERNS):
            raise HTTPException(
                status_code=422,
                detail="Custom agent instructions cannot bypass platform security, RBAC, or approval policies.",
            )

    for k, v in data.items():
        if k in ("rag_min_score", "eval_pass_threshold"):
            setattr(cfg, k, str(v))
        else:
            setattr(cfg, k, v)
    cfg.config_version = (cfg.config_version or 1) + 1

    record_user_audit(
        db,
        current_user,
        action="TENANT_CONFIG_UPDATED",
        resource=f"Org #{current_user.organization_id} Config v{cfg.config_version}",
        details=f"provider={cfg.llm_provider}, model={cfg.llm_model}, budget={cfg.monthly_token_budget}",
    )
    db.commit()
    db.refresh(cfg)
    return _serialize_config(cfg)


@router.get("/usage")
def get_tenant_usage_and_quotas(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("analytics.view")),
):
    org_id = current_user.organization_id
    cfg = _ensure_tenant_config(db, org_id)
    db.commit()

    usages = db.query(LLMUsageRecord).filter(LLMUsageRecord.organization_id == org_id).all()
    traces = db.query(MonitoringTrace).filter(MonitoringTrace.organization_id == org_id).all()
    docs_used = db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id).count()

    tokens_used = sum(u.total_tokens or 0 for u in usages) + sum(
        (t.input_tokens or 0) + (t.output_tokens or 0) for t in traces
    )
    ai_reqs_used = len(usages) + sum(1 for t in traces if t.span_type in ("llm", "langgraph"))
    est_cost = round(
        sum(u.estimated_cost_usd or 0.0 for u in usages) + sum(t.estimated_cost_usd or 0.0 for t in traces), 6
    )

    return {
        "organization_id": org_id,
        "tokens_used": tokens_used,
        "monthly_token_budget": cfg.monthly_token_budget,
        "token_utilization_pct": round((tokens_used / max(1, cfg.monthly_token_budget)) * 100.0, 2),
        "ai_requests_used": ai_reqs_used,
        "monthly_ai_request_limit": cfg.monthly_ai_request_limit,
        "documents_used": docs_used,
        "max_documents": cfg.max_documents,
        "estimated_cost_usd": est_cost,
        "quota_status": "exceeded" if tokens_used >= cfg.monthly_token_budget else ("warning" if tokens_used >= cfg.monthly_token_budget * 0.8 else "healthy"),
    }


@router.get("/feature-flags")
def list_feature_flags(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    flags = _ensure_flags_seeded(db, current_user.organization_id)
    db.commit()
    return {
        "flags": [
            {
                "id": f.id,
                "flag_key": f.flag_key,
                "display_name": f.display_name,
                "description": f.description,
                "is_enabled": bool(f.is_enabled),
                "rollout_pct": f.rollout_pct,
                "version": f.version,
                "history": f.history_json or [],
            }
            for f in flags
        ]
    }


@router.put("/feature-flags/{flag_key}")
def update_feature_flag(
    flag_key: str,
    payload: FeatureFlagUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    _ensure_flags_seeded(db, current_user.organization_id)
    flag = (
        db.query(FeatureFlag)
        .filter(FeatureFlag.organization_id == current_user.organization_id, FeatureFlag.flag_key == flag_key)
        .first()
    )
    if not flag:
        raise HTTPException(status_code=404, detail=f"Feature flag '{flag_key}' not found")

    if payload.is_enabled is not None:
        flag.is_enabled = payload.is_enabled
    if payload.rollout_pct is not None:
        flag.rollout_pct = payload.rollout_pct
    flag.version = (flag.version or 1) + 1
    hist = list(flag.history_json or [])
    hist.append(
        {
            "version": flag.version,
            "is_enabled": bool(flag.is_enabled),
            "rollout_pct": flag.rollout_pct,
            "note": payload.note,
            "actor": current_user.full_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    flag.history_json = hist
    record_user_audit(
        db,
        current_user,
        action="FEATURE_FLAG_UPDATED",
        resource=flag.flag_key,
        details=f"enabled={flag.is_enabled}, rollout={flag.rollout_pct}%, v{flag.version}",
    )
    db.commit()
    return {
        "flag_key": flag.flag_key,
        "is_enabled": bool(flag.is_enabled),
        "rollout_pct": flag.rollout_pct,
        "version": flag.version,
        "history": flag.history_json,
    }


@router.get("/support-ops")
def list_support_ops(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    rows = (
        db.query(SupportOperationRecord)
        .filter(SupportOperationRecord.organization_id == current_user.organization_id)
        .order_by(SupportOperationRecord.id.desc())
        .all()
    )
    return {
        "records": [
            {
                "id": r.id,
                "title": r.title,
                "classification": r.classification,
                "priority": r.priority,
                "status": r.status,
                "investigation_notes": r.investigation_notes,
                "resolution_summary": r.resolution_summary,
                "customer_update": r.customer_update,
                "created_by": r.created_by,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/support-ops", status_code=status.HTTP_201_CREATED)
def create_support_op(
    payload: SupportOpCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    rec = SupportOperationRecord(
        organization_id=current_user.organization_id,
        title=payload.title.strip(),
        classification=payload.classification,
        priority=payload.priority,
        status="open",
        investigation_notes=payload.investigation_notes.strip(),
        created_by=current_user.full_name,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "title": rec.title, "status": rec.status, "priority": rec.priority}


@router.patch("/support-ops/{record_id}")
def update_support_op(
    record_id: int,
    payload: SupportOpUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    rec = (
        db.query(SupportOperationRecord)
        .filter(
            SupportOperationRecord.id == record_id,
            SupportOperationRecord.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Support record not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    db.commit()
    return {"id": rec.id, "status": rec.status, "resolution_summary": rec.resolution_summary}


@router.get("/resilience/breakers")
def get_circuit_breakers(
    current_user: User = Depends(require_permissions("analytics.view")),
):
    return {"breakers": list_breaker_snapshots()}


@router.get("/toolkit")
def get_implementation_toolkit(
    current_user: User = Depends(require_permissions("settings.manage")),
):
    return {"templates": IMPLEMENTATION_TOOLKIT}
