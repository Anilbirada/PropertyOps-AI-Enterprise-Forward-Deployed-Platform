from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class OrchestratorState:
    """Shared state graph passed across Supervisor, Specialist Agents, Tools, and HITL Gates."""
    organization_id: int
    actor_name: str
    actor_role: str
    goal: str
    selected_agents: List[str] = field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    steps_trace: List[Dict[str, Any]] = field(default_factory=list)
    citations: List[Dict[str, Any]] = field(default_factory=list)
    requires_approval: bool = False
    approval_id: Optional[int] = None
    final_output: str = ""
    status: str = "completed"
    latency_ms: int = 0
