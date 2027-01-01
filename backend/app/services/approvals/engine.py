"""
Phase 7 Human-in-the-Loop Approval Engine.
Enforces approval policies, RBAC, separation of duties (no self-approval),
expiration checks, duplicate processing prevention, authorized integration execution,
and safe Phase 6 workflow resumption.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...models import (
    ApprovalAssignment,
    ApprovalComment,
    ApprovalHistory,
    ApprovalPolicy,
    ApprovalRequest,
    Integration,
    Notification,
    User,
    WorkflowExecution,
    WorkflowExecutionLog,
    WorkflowExecutionStep,
)
from ..audit_service import record_user_audit
from ..integrations.connectors import ensure_org_integrations_seeded, execute_integration_operation

DEFAULT_APPROVAL_POLICIES: List[Dict[str, Any]] = [
    {
        "category": "property_management_changes",
        "display_name": "Property Management Changes",
        "default_risk_level": "medium",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 48,
        "escalation_role": "org_admin",
    },
    {
        "category": "maintenance_work_orders",
        "display_name": "Maintenance Work Orders",
        "default_risk_level": "high",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 24,
        "escalation_role": "org_admin",
    },
    {
        "category": "vendor_assignment",
        "display_name": "Vendor Assignment",
        "default_risk_level": "high",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 24,
        "escalation_role": "org_admin",
    },
    {
        "category": "customer_communications",
        "display_name": "Customer Communications",
        "default_risk_level": "low",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager", "support_agent"],
        "prevent_self_approval": False,
        "require_confirmation": False,
        "expiry_hours": 24,
        "escalation_role": "property_manager",
    },
    {
        "category": "rental_agreement_processing",
        "display_name": "Rental Agreement Preparation & Processing",
        "default_risk_level": "high",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 72,
        "escalation_role": "org_admin",
    },
    {
        "category": "document_publication",
        "display_name": "Document Publication",
        "default_risk_level": "medium",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": False,
        "expiry_hours": 48,
        "escalation_role": "org_admin",
    },
    {
        "category": "external_api_operations",
        "display_name": "External API Operations",
        "default_risk_level": "high",
        "allowed_roles": ["platform_super_admin", "org_admin"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 24,
        "escalation_role": "platform_super_admin",
    },
    {
        "category": "financial_actions",
        "display_name": "Financial or Payment-Related Actions",
        "default_risk_level": "critical",
        "allowed_roles": ["platform_super_admin", "org_admin"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 12,
        "escalation_role": "platform_super_admin",
    },
    {
        "category": "admin_configuration_changes",
        "display_name": "Administrative Configuration Changes",
        "default_risk_level": "critical",
        "allowed_roles": ["platform_super_admin", "org_admin"],
        "prevent_self_approval": True,
        "require_confirmation": True,
        "expiry_hours": 12,
        "escalation_role": "platform_super_admin",
    },
    {
        "category": "ai_business_recommendations",
        "display_name": "AI-Generated Business Recommendations",
        "default_risk_level": "medium",
        "allowed_roles": ["platform_super_admin", "org_admin", "property_manager"],
        "prevent_self_approval": True,
        "require_confirmation": False,
        "expiry_hours": 48,
        "escalation_role": "org_admin",
    },
]


def ensure_org_policies_seeded(db: Session, org_id: int) -> List[ApprovalPolicy]:
    existing = {
        p.category: p
        for p in db.query(ApprovalPolicy).filter(ApprovalPolicy.organization_id == org_id).all()
    }
    created = False
    for spec in DEFAULT_APPROVAL_POLICIES:
        if spec["category"] not in existing:
            db.add(ApprovalPolicy(organization_id=org_id, **spec))
            created = True
    if created:
        db.flush()
    return (
        db.query(ApprovalPolicy)
        .filter(ApprovalPolicy.organization_id == org_id)
        .order_by(ApprovalPolicy.id.asc())
        .all()
    )


def get_policy_for_category(db: Session, org_id: int, category: str) -> ApprovalPolicy:
    policies = ensure_org_policies_seeded(db, org_id)
    for p in policies:
        if p.category == category:
            return p
    return policies[0]


def _normalize_dt(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def create_approval_request(
    db: Session,
    org_id: int,
    requester_name: str,
    title: str,
    category: str = "maintenance_work_orders",
    description: str = "",
    risk_level: Optional[str] = None,
    priority: str = "high",
    amount: float = 0.0,
    proposed_action: Optional[Dict[str, Any]] = None,
    ai_explanation: str = "",
    supporting_documents: Optional[List[Dict[str, Any]]] = None,
    business_impact: str = "",
    requested_by_user_id: Optional[int] = None,
    assigned_approver_id: Optional[int] = None,
    workflow_execution_id: Optional[int] = None,
    expiry_hours: Optional[int] = None,
) -> ApprovalRequest:
    policy = get_policy_for_category(db, org_id, category)
    now = datetime.now(timezone.utc)
    hrs = expiry_hours if expiry_hours is not None else policy.expiry_hours
    expires_at = now + timedelta(hours=hrs)
    effective_risk = risk_level or policy.default_risk_level

    req = ApprovalRequest(
        organization_id=org_id,
        title=title[:250],
        category=category,
        description=description,
        requested_by=requester_name,
        requested_by_user_id=requested_by_user_id,
        assigned_approver_id=assigned_approver_id,
        reviewer_name="Pending Review",
        priority=priority,
        risk_level=effective_risk,
        amount=max(0.0, float(amount or 0.0)),
        status="pending",
        proposed_action=proposed_action or {},
        ai_explanation=ai_explanation,
        supporting_documents=supporting_documents or [],
        business_impact=business_impact or f"Risk level: {effective_risk}. Policy: {policy.display_name}.",
        workflow_execution_id=workflow_execution_id,
        expires_at=expires_at,
        audit_trail=[
            {
                "action": "created",
                "actor": requester_name,
                "note": f"Approval request created ({category}, risk={effective_risk})",
                "timestamp": now.isoformat(),
            }
        ],
    )
    db.add(req)
    db.flush()

    db.add(
        ApprovalAssignment(
            organization_id=org_id,
            approval_request_id=req.id,
            assignee_user_id=assigned_approver_id,
            assignee_role=policy.escalation_role,
            status="assigned",
        )
    )
    db.add(
        ApprovalHistory(
            organization_id=org_id,
            approval_request_id=req.id,
            actor_user_id=requested_by_user_id,
            actor_name=requester_name,
            actor_role="requester",
            action="created",
            details=f"Created approval request '{req.title}' (risk={effective_risk}, expires={expires_at.isoformat()})",
            metadata_json={"category": category, "risk_level": effective_risk, "workflow_execution_id": workflow_execution_id},
        )
    )
    db.add(
        Notification(
            organization_id=org_id,
            user_id=assigned_approver_id,
            title=f"Approval Required: {req.title[:120]}",
            message=f"{requester_name} requested {effective_risk}-risk approval for {policy.display_name}.",
            severity="warning" if effective_risk in ("high", "critical") else "info",
            link_path="/approvals",
        )
    )
    db.flush()
    return req


def _check_expiry_and_status(db: Session, item: ApprovalRequest) -> None:
    now = datetime.now(timezone.utc)
    exp = _normalize_dt(item.expires_at)
    if item.status in ("pending", "info_requested") and exp and exp < now:
        item.status = "expired"
        db.add(
            ApprovalHistory(
                organization_id=item.organization_id,
                approval_request_id=item.id,
                actor_name="System Governance Engine",
                actor_role="system",
                action="expired",
                details=f"Approval request expired at {exp.isoformat()}",
                metadata_json={},
            )
        )
        db.commit()
        raise HTTPException(status_code=409, detail="Approval request has expired and cannot be processed.")

    if item.status not in ("pending", "info_requested"):
        raise HTTPException(status_code=400, detail=f"Approval request is already '{item.status}'. Duplicate processing is blocked.")


def _check_approver_authorization(db: Session, user: User, item: ApprovalRequest) -> ApprovalPolicy:
    policy = get_policy_for_category(db, user.organization_id, item.category)
    allowed = set(policy.allowed_roles or ["platform_super_admin", "org_admin"])
    if user.role != "platform_super_admin" and user.role not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Role '{user.role}' is not authorized to approve category '{item.category}'. Allowed: {sorted(allowed)}",
        )

    # Separation of duties: prevent self-approval when configured
    if (
        policy.prevent_self_approval
        and item.requested_by_user_id is not None
        and item.requested_by_user_id == user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="Separation of duties violation: requester cannot self-approve their own request.",
        )
    return policy


def process_approval_decision(
    db: Session,
    current_user: User,
    item: ApprovalRequest,
    decision: str,
    notes: str = "",
) -> Dict[str, Any]:
    _check_expiry_and_status(db, item)
    _check_approver_authorization(db, current_user, item)

    now = datetime.now(timezone.utc)
    note_text = notes.strip() or f"{decision.title()} by {current_user.full_name}"
    external_result: Optional[Dict[str, Any]] = None

    if decision == "approved":
        # Execute authorized integration operation if proposed_action specifies one
        action_cfg = item.proposed_action or {}
        integ_slug = action_cfg.get("integration_slug")
        operation = action_cfg.get("operation")
        if integ_slug and operation:
            ensure_org_integrations_seeded(db, current_user.organization_id)
            integ = (
                db.query(Integration)
                .filter(
                    Integration.organization_id == current_user.organization_id,
                    Integration.slug == integ_slug,
                )
                .first()
            )
            if not integ:
                raise HTTPException(status_code=404, detail=f"Target integration '{integ_slug}' not found.")
            if integ.status == "disconnected" and integ.mode == "sandbox":
                integ.status = "connected"
                integ.auth_status = "configured"
            idemp_key = str(action_cfg.get("idempotency_key") or f"approval-{item.id}-{integ_slug}-{operation}")
            external_result = execute_integration_operation(
                db=db,
                org_id=current_user.organization_id,
                integration=integ,
                operation=str(operation),
                payload=dict(action_cfg.get("payload") or {}),
                idempotency_key=idemp_key,
                approval_id=item.id,
                workflow_execution_id=item.workflow_execution_id,
            )
            item.external_operation_id = external_result.get("external_ref_id", "")
            item.execution_verified = True

    item.status = decision
    item.reviewer_name = current_user.full_name
    item.decision_notes = note_text
    item.reviewed_at = now

    trail = list(item.audit_trail or [])
    trail.append(
        {
            "action": decision,
            "actor": current_user.full_name,
            "role": current_user.role,
            "note": note_text,
            "external_operation_id": item.external_operation_id,
            "timestamp": now.isoformat(),
        }
    )
    item.audit_trail = trail

    db.add(
        ApprovalComment(
            organization_id=current_user.organization_id,
            approval_request_id=item.id,
            author_user_id=current_user.id,
            author_name=current_user.full_name,
            comment_type="decision",
            body=note_text,
        )
    )
    db.add(
        ApprovalHistory(
            organization_id=current_user.organization_id,
            approval_request_id=item.id,
            actor_user_id=current_user.id,
            actor_name=current_user.full_name,
            actor_role=current_user.role,
            action=decision,
            details=note_text,
            metadata_json={"external_result": external_result or {}},
        )
    )
    db.query(ApprovalAssignment).filter(
        ApprovalAssignment.approval_request_id == item.id,
        ApprovalAssignment.organization_id == current_user.organization_id,
    ).update({"status": "completed"})

    # Resume or terminate linked Phase 6 WorkflowExecution
    linked_exec = None
    if item.workflow_execution_id:
        linked_exec = (
            db.query(WorkflowExecution)
            .filter(
                WorkflowExecution.id == item.workflow_execution_id,
                WorkflowExecution.organization_id == current_user.organization_id,
            )
            .first()
        )
    if not linked_exec:
        linked_exec = (
            db.query(WorkflowExecution)
            .filter(
                WorkflowExecution.approval_id == item.id,
                WorkflowExecution.organization_id == current_user.organization_id,
            )
            .first()
        )

    workflow_resumed = False
    if linked_exec:
        linked_exec.status = "completed" if decision == "approved" else "rejected"
        linked_exec.completed_at = now
        out_json = dict(linked_exec.output_json or {})
        out_json["approval_decision"] = {
            "approval_id": item.id,
            "decision": decision,
            "reviewer": current_user.full_name,
            "external_operation_id": item.external_operation_id,
            "external_result": external_result,
            "resumed_at": now.isoformat(),
        }
        linked_exec.output_json = out_json
        step_count = (
            db.query(WorkflowExecutionStep)
            .filter(WorkflowExecutionStep.execution_id == linked_exec.id)
            .count()
        )
        db.add(
            WorkflowExecutionStep(
                organization_id=current_user.organization_id,
                execution_id=linked_exec.id,
                step_order=step_count + 1,
                node_key="approval_resume",
                node_type="approval_required",
                status="completed" if decision == "approved" else "rejected",
                input_json={"approval_id": item.id},
                output_json=out_json["approval_decision"],
                duration_ms=1,
            )
        )
        db.add(
            WorkflowExecutionLog(
                organization_id=current_user.organization_id,
                execution_id=linked_exec.id,
                level="INFO" if decision == "approved" else "WARN",
                node_key="approval_resume",
                message=f"Workflow resumed after human approval decision '{decision}' by {current_user.full_name}",
            )
        )
        workflow_resumed = True

    record_user_audit(
        db,
        current_user,
        action=f"APPROVAL_{decision.upper()}",
        resource=f"Approval #{item.id} ({item.title[:60]})",
        details=f"{note_text} | external_op={item.external_operation_id or 'none'} | workflow_resumed={workflow_resumed}",
    )
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "status": item.status,
        "reviewer_name": item.reviewer_name,
        "decision_notes": item.decision_notes,
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
        "execution_verified": item.execution_verified,
        "external_operation_id": item.external_operation_id,
        "external_result": external_result,
        "workflow_resumed": workflow_resumed,
        "workflow_execution_id": linked_exec.id if linked_exec else None,
    }


def request_more_information(
    db: Session,
    current_user: User,
    item: ApprovalRequest,
    question: str,
) -> Dict[str, Any]:
    _check_expiry_and_status(db, item)
    now = datetime.now(timezone.utc)
    item.status = "info_requested"
    db.add(
        ApprovalComment(
            organization_id=current_user.organization_id,
            approval_request_id=item.id,
            author_user_id=current_user.id,
            author_name=current_user.full_name,
            comment_type="info_request",
            body=question.strip(),
        )
    )
    db.add(
        ApprovalHistory(
            organization_id=current_user.organization_id,
            approval_request_id=item.id,
            actor_user_id=current_user.id,
            actor_name=current_user.full_name,
            actor_role=current_user.role,
            action="info_requested",
            details=question.strip(),
            metadata_json={},
        )
    )
    record_user_audit(
        db,
        current_user,
        action="APPROVAL_INFO_REQUESTED",
        resource=f"Approval #{item.id}",
        details=question.strip()[:200],
    )
    db.commit()
    db.refresh(item)
    return {"id": item.id, "status": item.status, "question": question.strip(), "updated_at": now.isoformat()}
