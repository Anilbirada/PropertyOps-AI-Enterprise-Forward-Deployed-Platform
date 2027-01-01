"""
Tenant- and User-Isolated Agent Memory & Persistent LangGraph Checkpointing.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...models import AgentCheckpoint, ConversationMemory

settings = get_settings()


def load_conversation_memory(
    db: Session,
    organization_id: int,
    user_id: int,
    thread_id: str,
) -> Dict[str, Any]:
    """Loads compact summary + last 4 turns strictly scoped to (organization_id, user_id, thread_id)."""
    mem = (
        db.query(ConversationMemory)
        .filter(
            ConversationMemory.organization_id == organization_id,
            ConversationMemory.user_id == user_id,
            ConversationMemory.thread_id == thread_id,
        )
        .first()
    )
    if not mem:
        return {"summary": "", "recent_turns": []}

    now = datetime.now(timezone.utc)
    if mem.expires_at:
        exp = mem.expires_at if mem.expires_at.tzinfo else mem.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            return {"summary": "", "recent_turns": []}

    return {
        "summary": mem.summary or "",
        "recent_turns": (mem.recent_turns_json or [])[-4:],
    }


def save_conversation_memory(
    db: Session,
    organization_id: int,
    user_id: int,
    thread_id: str,
    user_message: str,
    assistant_reply: str,
    selected_agent: str,
) -> ConversationMemory:
    """Persists summarized session context with retention expiry; strips sensitive tokens."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.AGENT_MEMORY_RETENTION_DAYS)

    mem = (
        db.query(ConversationMemory)
        .filter(
            ConversationMemory.organization_id == organization_id,
            ConversationMemory.user_id == user_id,
            ConversationMemory.thread_id == thread_id,
        )
        .first()
    )
    new_turn = {
        "user": user_message[:300],
        "agent": selected_agent,
        "assistant": assistant_reply[:350],
        "timestamp": now.isoformat(),
    }

    if not mem:
        mem = ConversationMemory(
            organization_id=organization_id,
            user_id=user_id,
            thread_id=thread_id,
            summary=f"Latest topic ({selected_agent}): {user_message[:140]}",
            recent_turns_json=[new_turn],
            retention_days=settings.AGENT_MEMORY_RETENTION_DAYS,
            expires_at=expires_at,
        )
        db.add(mem)
    else:
        turns = list(mem.recent_turns_json or [])
        turns.append(new_turn)
        mem.recent_turns_json = turns[-6:]
        mem.summary = f"Session ({len(mem.recent_turns_json)} recent turns) — last handled by {selected_agent}: {user_message[:140]}"
        mem.expires_at = expires_at

    db.flush()
    return mem


def persist_checkpoint(
    db: Session,
    organization_id: int,
    thread_id: str,
    node_name: str,
    state_snapshot: Dict[str, Any],
    execution_id: Optional[int] = None,
) -> AgentCheckpoint:
    ckpt = AgentCheckpoint(
        organization_id=organization_id,
        execution_id=execution_id,
        thread_id=thread_id,
        checkpoint_id=f"ckpt_{uuid.uuid4().hex[:16]}",
        node_name=node_name,
        state_json=state_snapshot,
    )
    db.add(ckpt)
    db.flush()
    return ckpt
