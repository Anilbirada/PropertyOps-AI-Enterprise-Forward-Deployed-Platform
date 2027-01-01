"""
Phase 6 Reusable Workflow Node Library (9 Production Node Types).
All nodes respect organization isolation, user RBAC, and strict Phase 6 non-destructive rules.
"""
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from sqlalchemy.orm import Session

from ...models import User
from ..orchestrator.graph import execute_langgraph_chat
from ..rag.retriever import hybrid_retrieve
from .conditions import _resolve_field, evaluate_condition


def _interpolate_template(template: str, context: Dict[str, Any]) -> str:
    """Safe {{field.path}} string interpolation without eval."""
    result = template
    import re

    for match in re.findall(r"\{\{\s*([a-zA-Z0-9_.-]+)\s*\}\}", template):
        val = _resolve_field(context, match)
        result = result.replace("{{" + match + "}}", "" if val is None else str(val))
        result = result.replace("{{ " + match + " }}", "" if val is None else str(val))
    return result


def execute_node(
    db: Session,
    user: User,
    node: Dict[str, Any],
    context: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Executes one workflow node and returns:
      { status, output, branch, agent_execution_id, pause_for_approval, delay_seconds, error }
    """
    ntype = str(node.get("type") or node.get("node_type") or "")
    cfg = node.get("config") or node.get("data", {}).get("config") or {}
    t0 = time.perf_counter()

    # Simulated failure hook for deterministic retry/failure-recovery testing
    if cfg.get("simulate_error"):
        raise RuntimeError(str(cfg["simulate_error"]))

    if ntype == "input":
        required_fields = cfg.get("required_fields") or []
        inp = context.get("input") or {}
        missing = [
            f
            for f in required_fields
            if (inp.get(f) in (None, "") and _resolve_field(context, f) in (None, ""))
        ]
        if missing:
            raise ValueError(f"Missing mandatory workflow input field(s): {', '.join(missing)}")
        return {
            "status": "completed",
            "output": {"validated_input": context.get("input", {}), "required_fields_checked": required_fields},
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "ai_agent":
        agent_slug = cfg.get("agent_slug") or None
        prompt_tpl = str(cfg.get("prompt_template") or "{{input.message}}")
        prompt = _interpolate_template(prompt_tpl, context).strip() or str(context.get("input", {}).get("message", "Analyze request"))
        res = execute_langgraph_chat(
            db=db,
            user=user,
            message=prompt,
            forced_agent=agent_slug,
            provider_override=cfg.get("provider"),
            model_override=cfg.get("model"),
        )
        if res["status"] == "failed":
            raise RuntimeError(res.get("error_message") or "AI Agent execution failed")
        return {
            "status": "completed",
            "output": {
                "selected_agent": res["selected_agent"],
                "response": res["response"],
                "structured_data": res["structured_data"],
                "citations": res["citations"],
                "tokens": res["usage"]["total_tokens"],
            },
            "agent_execution_id": res.get("execution_id"),
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "rag_retrieval":
        q_tpl = str(cfg.get("query_template") or "{{input.query}}")
        query = _interpolate_template(q_tpl, context).strip() or str(context.get("input", {}).get("message", "policy"))
        top_k = int(cfg.get("top_k", 3))
        hits = hybrid_retrieve(
            db=db,
            organization_id=user.organization_id,
            query=query,
            top_k=top_k,
            mode=str(cfg.get("mode", "hybrid")),
            category=cfg.get("category"),
            min_score=float(cfg.get("min_score", 0.22)),
        )
        return {
            "status": "completed",
            "output": {
                "query": query,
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
            },
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "condition":
        ev = evaluate_condition(context, cfg)
        return {
            "status": "completed",
            "output": ev,
            "branch": ev["branch"],
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "transform":
        mappings = cfg.get("mappings") or cfg.get("mapping") or {}
        transformed: Dict[str, Any] = {}
        for out_key, expr in mappings.items():
            if isinstance(expr, str) and "{{" in expr:
                transformed[out_key] = _interpolate_template(expr, context)
            elif isinstance(expr, str):
                resolved = _resolve_field(context, expr)
                transformed[out_key] = resolved if resolved is not None else expr
            else:
                transformed[out_key] = expr
        return {
            "status": "completed",
            "output": {"transformed": transformed},
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "delay":
        delay_seconds = max(0, int(cfg.get("delay_seconds", 60)))
        resume_at = (datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)).isoformat()
        return {
            "status": "completed",
            "output": {"delay_seconds": delay_seconds, "scheduled_resume_at": resume_at},
            "delay_seconds": delay_seconds,
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "notification_prep":
        recipient = _interpolate_template(str(cfg.get("recipient", "ops@propertyops.ai")), context)
        channel = str(cfg.get("channel", "email"))
        subject = _interpolate_template(str(cfg.get("subject", "PropertyOps AI Workflow Update")), context)
        body = _interpolate_template(str(cfg.get("body", "Workflow completed.")), context)
        if not recipient or "@" not in recipient and channel == "email":
            raise ValueError(f"Invalid email recipient '{recipient}'")
        return {
            "status": "completed",
            "output": {
                "pending_integration": True,
                "dispatched_externally": False,
                "payload": {"channel": channel, "recipient": recipient, "subject": subject, "body": body},
            },
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "approval_required":
        title = _interpolate_template(str(cfg.get("title", "Workflow Approval Required")), context)
        reason = _interpolate_template(str(cfg.get("reason", "Policy threshold requires human review.")), context)
        return {
            "status": "awaiting_approval",
            "pause_for_approval": True,
            "output": {
                "approval_contract": {
                    "title": title,
                    "reason": reason,
                    "required_role": str(cfg.get("required_role", "org_admin")),
                    "status": "awaiting_approval",
                }
            },
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    if ntype == "end":
        return {
            "status": "completed",
            "output": {"final_status": "completed", "summary": str(cfg.get("summary", "Workflow finished successfully"))},
            "branch": "default",
            "duration_ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }

    raise ValueError(f"Unsupported node type '{ntype}'")
