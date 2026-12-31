from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..ai.agents import run_rag_assistant
from ..auth import get_current_user
from ..database import get_db
from ..models import AIConversation, AIMessage, ApprovalRequest, AuditLog, User
from ..schemas import ChatRequest, EscalateRequest

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    convs = db.query(AIConversation).order_by(AIConversation.updated_at.desc()).limit(30).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "status": c.status,
            "escalated_to": c.escalated_to,
            "message_count": len(c.messages),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in convs
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(AIConversation).filter(AIConversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = (
        db.query(AIMessage)
        .filter(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "status": conv.status,
        "escalated_to": conv.escalated_to,
        "escalation_reason": conv.escalation_reason,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": m.citations or [],
                "agent_used": m.agent_used,
                "confidence": m.confidence,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.post("/chat")
def chat_with_assistant(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.conversation_id:
        conv = db.query(AIConversation).filter(AIConversation.id == payload.conversation_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        title = payload.message.strip()[:72] + ("..." if len(payload.message.strip()) > 72 else "")
        conv = AIConversation(user_id=current_user.id, title=title, status="active")
        db.add(conv)
        db.flush()

    user_msg = AIMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
        citations=[],
        agent_used="User",
        confidence=1.0,
    )
    db.add(user_msg)

    rag_result = run_rag_assistant(db, payload.message.strip())
    ai_msg = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=rag_result["answer"],
        citations=rag_result["citations"],
        agent_used=rag_result["agent_used"],
        confidence=rag_result["confidence"],
    )
    db.add(ai_msg)
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ai_msg)

    return {
        "conversation_id": conv.id,
        "title": conv.title,
        "status": conv.status,
        "reply": {
            "id": ai_msg.id,
            "role": ai_msg.role,
            "content": ai_msg.content,
            "citations": ai_msg.citations,
            "agent_used": ai_msg.agent_used,
            "confidence": ai_msg.confidence,
            "created_at": ai_msg.created_at.isoformat(),
        },
    }


@router.post("/conversations/{conversation_id}/escalate")
def escalate_conversation(
    conversation_id: int,
    payload: EscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(AIConversation).filter(AIConversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conv.status = "escalated"
    conv.escalated_to = payload.escalate_to
    conv.escalation_reason = payload.reason
    conv.updated_at = datetime.now(timezone.utc)

    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="system",
            content=f"Conversation escalated to {payload.escalate_to}. Reason: {payload.reason}. An approval & review item has been logged in the Approval Centre.",
            citations=[],
            agent_used="Human Escalation Router",
            confidence=1.0,
        )
    )
    db.add(
        ApprovalRequest(
            title=f"AI Human Escalation: {conv.title}",
            category="AI Escalation",
            description=f"Escalated by {current_user.full_name} to {payload.escalate_to}. Reason: {payload.reason}",
            requested_by=current_user.full_name,
            priority="high",
            amount=0.0,
            status="pending",
            audit_trail=[
                {
                    "action": "escalated",
                    "actor": current_user.full_name,
                    "note": payload.reason,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ],
        )
    )
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="AI_CONVERSATION_ESCALATED",
            resource=f"Conversation #{conv.id}",
            details=f"Escalated to {payload.escalate_to}: {payload.reason}",
        )
    )
    db.commit()
    return {"message": "Conversation escalated to human specialist", "status": conv.status, "escalated_to": conv.escalated_to}
