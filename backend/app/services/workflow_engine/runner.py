"""
Phase 6 Production Workflow Execution Engine.
Supports sequential, conditional, branching, scheduled, event-triggered, and manual execution
with retries, timeouts, cancellation, idempotency, duplicate-event prevention, and full step/log persistence.
"""
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ...database.session import SessionLocal
from ...models import (
    User,
    Workflow,
    WorkflowEdge,
    WorkflowEvent,
    WorkflowExecution,
    WorkflowExecutionLog,
    WorkflowExecutionStep,
    WorkflowNode,
    WorkflowTrigger,
    WorkflowVersion,
)
from .nodes import execute_node
from .validator import validate_workflow_graph

MAX_STEPS_PER_EXECUTION = 40


def sync_workflow_version_artifacts(
    db: Session,
    wf: Workflow,
    graph_json: Dict[str, Any],
    trigger_config: Dict[str, Any],
    actor_name: str,
    change_notes: str = "Updated workflow definition",
) -> WorkflowVersion:
    """Persists WorkflowVersion, normalized WorkflowNode, WorkflowEdge, and WorkflowTrigger rows."""
    ver = WorkflowVersion(
        organization_id=wf.organization_id,
        workflow_id=wf.id,
        version_number=wf.current_version,
        graph_json=graph_json,
        trigger_config=trigger_config,
        change_notes=change_notes,
        created_by=actor_name,
    )
    db.add(ver)

    for n in graph_json.get("nodes", []):
        pos = n.get("position") or {}
        db.add(
            WorkflowNode(
                organization_id=wf.organization_id,
                workflow_id=wf.id,
                version_number=wf.current_version,
                node_key=str(n.get("id")),
                node_type=str(n.get("type")),
                label=str(n.get("label") or n.get("data", {}).get("label") or n.get("id")),
                config_json=n.get("config") or n.get("data", {}).get("config") or {},
                position_x=float(pos.get("x", 0)),
                position_y=float(pos.get("y", 0)),
            )
        )

    for e in graph_json.get("edges", []):
        db.add(
            WorkflowEdge(
                organization_id=wf.organization_id,
                workflow_id=wf.id,
                version_number=wf.current_version,
                source_node_key=str(e.get("source")),
                target_node_key=str(e.get("target")),
                condition_label=str(e.get("label") or e.get("condition_label") or "default").lower(),
            )
        )

    existing_trig = (
        db.query(WorkflowTrigger)
        .filter(WorkflowTrigger.workflow_id == wf.id, WorkflowTrigger.organization_id == wf.organization_id)
        .first()
    )
    if existing_trig:
        existing_trig.trigger_type = wf.trigger_type
        existing_trig.config_json = trigger_config
    else:
        db.add(
            WorkflowTrigger(
                organization_id=wf.organization_id,
                workflow_id=wf.id,
                trigger_type=wf.trigger_type,
                config_json=trigger_config,
                is_enabled=True,
            )
        )
    db.flush()
    return ver


def _log(db: Session, org_id: int, exec_id: int, node_key: str, message: str, level: str = "INFO") -> None:
    db.add(
        WorkflowExecutionLog(
            organization_id=org_id,
            execution_id=exec_id,
            level=level,
            node_key=node_key,
            message=message[:1000],
        )
    )


def _select_next_node(edges: List[Dict[str, Any]], current_id: str, branch: str) -> Optional[str]:
    outgoing = [e for e in edges if str(e.get("source")) == current_id]
    if not outgoing:
        return None
    for e in outgoing:
        lbl = str(e.get("label") or e.get("condition_label") or "default").lower()
        if lbl == branch.lower():
            return str(e.get("target"))
    for e in outgoing:
        lbl = str(e.get("label") or e.get("condition_label") or "default").lower()
        if lbl in ("default", ""):
            return str(e.get("target"))
    return str(outgoing[0].get("target"))


def execute_workflow_sync(
    db: Session,
    wf: Workflow,
    user: User,
    input_data: Dict[str, Any],
    trigger_type: str = "manual",
    idempotency_key: str = "",
    event_key: str = "",
    max_retries: int = 1,
    timeout_seconds: int = 30,
    existing_execution: Optional[WorkflowExecution] = None,
) -> WorkflowExecution:
    org_id = user.organization_id

    # Idempotency check
    if idempotency_key and not existing_execution:
        prior = (
            db.query(WorkflowExecution)
            .filter(
                WorkflowExecution.organization_id == org_id,
                WorkflowExecution.workflow_id == wf.id,
                WorkflowExecution.idempotency_key == idempotency_key,
            )
            .first()
        )
        if prior:
            return prior

    # Duplicate event prevention
    if event_key and not existing_execution:
        dup_evt = (
            db.query(WorkflowEvent)
            .filter(WorkflowEvent.organization_id == org_id, WorkflowEvent.event_key == event_key)
            .first()
        )
        if dup_evt and dup_evt.execution_id:
            prior_exec = db.query(WorkflowExecution).filter(WorkflowExecution.id == dup_evt.execution_id).first()
            if prior_exec:
                return prior_exec

    graph = wf.graph_json if isinstance(wf.graph_json, dict) and wf.graph_json.get("nodes") else {
        "nodes": [
            {"id": "n_input", "type": "input", "label": "Input", "config": {}},
            {"id": "n_end", "type": "end", "label": "End", "config": {}},
        ],
        "edges": [{"id": "e1", "source": "n_input", "target": "n_end", "label": "default"}],
    }
    val = validate_workflow_graph(graph, wf.trigger_type)
    if not val["valid"]:
        raise ValueError("Invalid workflow graph: " + "; ".join(val["errors"]))

    now = datetime.now(timezone.utc)
    if existing_execution:
        ex = existing_execution
        ex.status = "running"
        ex.error_message = ""
        ex.is_cancelled = False
        ex.retry_count = (ex.retry_count or 0) + 1
        ex.completed_at = None
        db.flush()
    else:
        ex = WorkflowExecution(
            organization_id=org_id,
            workflow_id=wf.id,
            workflow_name=wf.name,
            version_number=wf.current_version,
            trigger_type=trigger_type,
            event_key=event_key,
            idempotency_key=idempotency_key,
            status="running",
            triggered_by=user.full_name,
            assigned_to=wf.assigned_role,
            context_summary=str(input_data.get("message") or input_data.get("context_summary") or f"Executed {wf.name}")[:300],
            input_json=input_data,
            output_json={},
            started_at=now,
        )
        db.add(ex)
        db.flush()

    if event_key and not existing_execution:
        db.add(
            WorkflowEvent(
                organization_id=org_id,
                workflow_id=wf.id,
                execution_id=ex.id,
                event_key=event_key,
                event_type=trigger_type,
                payload_json=input_data,
                status="processed",
            )
        )

    t_start = time.perf_counter()
    nodes_by_id = {str(n["id"]): n for n in graph["nodes"]}
    edges = graph.get("edges", [])
    entry = next((n for n in graph["nodes"] if n.get("type") == "input"), graph["nodes"][0])
    current_id: Optional[str] = str(entry["id"])

    context: Dict[str, Any] = {"input": input_data, "nodes": {}}
    step_order = 0

    _log(db, org_id, ex.id, current_id, f"Started workflow '{wf.name}' v{wf.current_version} (trigger={trigger_type})")

    while current_id and step_order < MAX_STEPS_PER_EXECUTION:
        db.refresh(ex)
        if ex.is_cancelled:
            ex.status = "cancelled"
            ex.completed_at = datetime.now(timezone.utc)
            _log(db, org_id, ex.id, current_id, "Execution cancelled by user", "WARN")
            break

        if (time.perf_counter() - t_start) > timeout_seconds:
            ex.status = "failed"
            ex.error_message = f"Workflow execution exceeded timeout of {timeout_seconds}s"
            ex.completed_at = datetime.now(timezone.utc)
            _log(db, org_id, ex.id, current_id, ex.error_message, "ERROR")
            break

        node = nodes_by_id.get(current_id)
        if not node:
            break

        step_order += 1
        ex.current_node_id = current_id
        ntype = str(node.get("type"))
        node_result = None
        last_err = ""
        attempts_used = 0

        for attempt in range(max_retries + 1):
            attempts_used = attempt
            try:
                node_result = execute_node(db, user, node, context)
                break
            except Exception as exc:
                last_err = str(exc)
                _log(db, org_id, ex.id, current_id, f"Attempt {attempt + 1} failed: {last_err}", "WARN")

        if node_result is None:
            db.add(
                WorkflowExecutionStep(
                    organization_id=org_id,
                    execution_id=ex.id,
                    step_order=step_order,
                    node_key=current_id,
                    node_type=ntype,
                    status="failed",
                    input_json=input_data,
                    output_json={},
                    duration_ms=1,
                    retry_attempt=attempts_used,
                    error_message=last_err,
                )
            )
            ex.status = "failed"
            ex.error_message = f"Node '{current_id}' failed: {last_err}"
            ex.completed_at = datetime.now(timezone.utc)
            _log(db, org_id, ex.id, current_id, ex.error_message, "ERROR")
            break

        context["nodes"][current_id] = node_result["output"]
        db.add(
            WorkflowExecutionStep(
                organization_id=org_id,
                execution_id=ex.id,
                step_order=step_order,
                node_key=current_id,
                node_type=ntype,
                status=node_result["status"],
                input_json={"node_id": current_id},
                output_json=node_result["output"],
                duration_ms=node_result.get("duration_ms", 1),
                retry_attempt=attempts_used,
                agent_execution_id=node_result.get("agent_execution_id"),
            )
        )
        _log(db, org_id, ex.id, current_id, f"Node '{current_id}' ({ntype}) -> {node_result['status']}")

        if node_result.get("pause_for_approval"):
            from ..approvals.engine import create_approval_request

            contract = (node_result.get("output") or {}).get("approval_contract") or {}
            node_cfg = node.get("config") or node.get("data", {}).get("config") or {}
            appr = create_approval_request(
                db=db,
                org_id=org_id,
                requester_name=user.full_name,
                requested_by_user_id=user.id,
                title=str(contract.get("title") or f"Workflow Approval: {wf.name}"),
                category=str(node_cfg.get("category") or "maintenance_work_orders"),
                description=str(contract.get("reason") or f"Workflow '{wf.name}' paused at node '{current_id}'."),
                risk_level=str(node_cfg.get("risk_level") or "high"),
                amount=float(input_data.get("estimated_cost") or input_data.get("amount") or 0.0),
                proposed_action=node_cfg.get("proposed_action") or {
                    "workflow_id": wf.id,
                    "workflow_execution_id": ex.id,
                    "node_key": current_id,
                    "integration_slug": node_cfg.get("integration_slug"),
                    "operation": node_cfg.get("operation"),
                    "payload": input_data,
                },
                ai_explanation=str(context.get("nodes", {})),
                workflow_execution_id=ex.id,
            )
            ex.approval_id = appr.id
            ex.status = "awaiting_approval"
            ex.output_json = context["nodes"]
            _log(db, org_id, ex.id, current_id, f"Paused for human approval (Approval #{appr.id})")
            break

        if ntype == "end":
            ex.status = "completed"
            ex.output_json = context["nodes"]
            ex.completed_at = datetime.now(timezone.utc)
            break

        current_id = _select_next_node(edges, current_id, node_result.get("branch", "default"))
        if not current_id:
            ex.status = "completed"
            ex.output_json = context["nodes"]
            ex.completed_at = datetime.now(timezone.utc)

    ex.duration_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    wf.run_count = (wf.run_count or 0) + 1
    db.commit()
    db.refresh(ex)
    return ex


def execute_workflow_background(workflow_id: int, user_id: int, input_data: Dict[str, Any], execution_id: int) -> None:
    db = SessionLocal()
    try:
        wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        user = db.query(User).filter(User.id == user_id).first()
        ex = db.query(WorkflowExecution).filter(WorkflowExecution.id == execution_id).first()
        if wf and user and ex:
            execute_workflow_sync(db, wf, user, input_data, existing_execution=ex)
    finally:
        db.close()
