"""
Strict Workflow Graph & Configuration Validator.
Prevents malformed graphs, infinite self-loops, unknown node types, and injection payloads.
"""
from typing import Any, Dict, List

SUPPORTED_TRIGGER_TYPES = {
    "manual",
    "scheduled",
    "schedule",  # legacy alias
    "event",     # legacy alias
    "customer_created",
    "property_created",
    "ticket_created",
    "ticket_status_changed",
    "document_uploaded",
    "agent_task_completed",
    "business_rule_matched",
}

SUPPORTED_NODE_TYPES = {
    "input",
    "ai_agent",
    "rag_retrieval",
    "condition",
    "transform",
    "delay",
    "notification_prep",
    "approval_required",
    "end",
}

MAX_NODES_PER_WORKFLOW = 30
DISALLOWED_CONFIG_PATTERNS = ("__import__", "eval(", "exec(", "os.system", "subprocess")


def _contains_code_injection(obj: Any) -> bool:
    if isinstance(obj, str):
        low = obj.lower()
        return any(p in low for p in DISALLOWED_CONFIG_PATTERNS)
    if isinstance(obj, dict):
        return any(_contains_code_injection(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_contains_code_injection(v) for v in obj)
    return False


def validate_workflow_graph(
    graph_json: Dict[str, Any],
    trigger_type: str = "manual",
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    if trigger_type not in SUPPORTED_TRIGGER_TYPES:
        errors.append(f"Unsupported trigger_type '{trigger_type}'.")

    nodes = graph_json.get("nodes") if isinstance(graph_json, dict) else None
    edges = graph_json.get("edges") if isinstance(graph_json, dict) else None

    if not isinstance(nodes, list) or len(nodes) == 0:
        errors.append("Workflow graph must contain at least one node.")
        return {"valid": False, "errors": errors, "warnings": warnings}

    if len(nodes) > MAX_NODES_PER_WORKFLOW:
        errors.append(f"Workflow exceeds maximum allowed node count ({MAX_NODES_PER_WORKFLOW}).")

    if not isinstance(edges, list):
        errors.append("Workflow graph 'edges' must be a list.")
        edges = []

    node_ids: set[str] = set()
    node_types_present: set[str] = set()

    for n in nodes:
        if not isinstance(n, dict):
            errors.append("Each node must be a JSON object.")
            continue
        nid = str(n.get("id") or n.get("node_key") or "").strip()
        ntype = str(n.get("type") or n.get("node_type") or "").strip()
        if not nid:
            errors.append("Every node must have a non-empty 'id'.")
            continue
        if nid in node_ids:
            errors.append(f"Duplicate node id '{nid}'.")
        node_ids.add(nid)

        if ntype not in SUPPORTED_NODE_TYPES:
            errors.append(f"Node '{nid}' has unsupported type '{ntype}'.")
        else:
            node_types_present.add(ntype)

        cfg = n.get("config") or n.get("data", {}).get("config") or {}
        if _contains_code_injection(cfg):
            errors.append(f"Node '{nid}' contains prohibited code-execution pattern.")

    if "input" not in node_types_present:
        errors.append("Workflow must include an 'input' entry node.")
    if "end" not in node_types_present:
        errors.append("Workflow must include an 'end' completion node.")

    for e in edges:
        if not isinstance(e, dict):
            errors.append("Each edge must be a JSON object.")
            continue
        src = str(e.get("source") or e.get("source_node_key") or "")
        tgt = str(e.get("target") or e.get("target_node_key") or "")
        if src not in node_ids:
            errors.append(f"Edge references unknown source node '{src}'.")
        if tgt not in node_ids:
            errors.append(f"Edge references unknown target node '{tgt}'.")
        if src and src == tgt:
            errors.append(f"Self-loop detected on node '{src}'.")

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}
