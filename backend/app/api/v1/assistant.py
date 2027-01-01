from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import AIConversation, AIMessage, ApprovalRequest, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import ChatRequest, EscalateRequest, MessageFeedbackRequest
from ...services.audit_service import record_user_audit
from ...services.rag.qa_engine import answer_question_with_rag

router = APIRouter(tags=["AI Assistant & RAG Q&A"])


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    repo = TenantRepository(db, AIConversation, current_user.organization_id)
    convs = repo.base_query().order_by(AIConversation.updated_at.desc()).limit(30).all()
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
    current_user: User = Depends(require_permissions("assistant.use")),
):
    repo = TenantRepository(db, AIConversation, current_user.organization_id)
    conv = repo.get_by_id(conversation_id)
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
                "prompt_tokens": m.prompt_tokens,
                "completion_tokens": m.completion_tokens,
                "total_tokens": m.total_tokens,
                "latency_ms": m.latency_ms,
                "feedback": m.feedback,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    repo = TenantRepository(db, AIConversation, current_user.organization_id)
    conv = repo.get_by_id(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    repo.delete(conv)
    record_user_audit(
        db,
        current_user,
        action="AI_CONVERSATION_DELETED",
        resource=f"Conversation #{conversation_id}",
        details="Deleted conversation history",
    )
    db.commit()
    return {"message": "Conversation deleted", "id": conversation_id}


@router.post("/chat")
def chat_with_assistant(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    org_id = current_user.organization_id
    repo = TenantRepository(db, AIConversation, org_id)

    history = []
    if payload.conversation_id:
        conv = repo.get_by_id(payload.conversation_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        prior_msgs = (
            db.query(AIMessage)
            .filter(AIMessage.conversation_id == conv.id)
            .order_by(AIMessage.created_at.asc())
            .all()
        )
        history = [{"role": m.role, "content": m.content} for m in prior_msgs]
    else:
        title = payload.message.strip()[:72] + ("..." if len(payload.message.strip()) > 72 else "")
        conv = AIConversation(organization_id=org_id, user_id=current_user.id, title=title, status="active")
        db.add(conv)
        db.flush()

    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.message.strip(),
            citations=[],
            agent_used="User",
            confidence=1.0,
        )
    )

    rag_result = answer_question_with_rag(
        db=db,
        organization_id=org_id,
        question=payload.message.strip(),
        conversation_history=history,
    )
    ai_msg = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=rag_result["answer"],
        citations=rag_result["citations"],
        agent_used=rag_result["agent_used"],
        confidence=rag_result["confidence"],
        prompt_tokens=rag_result["prompt_tokens"],
        completion_tokens=rag_result["completion_tokens"],
        total_tokens=rag_result["total_tokens"],
        latency_ms=rag_result["latency_ms"],
    )
    db.add(ai_msg)
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ai_msg)

    return {
        "conversation_id": conv.id,
        "title": conv.title,
        "status": conv.status,
        "grounded": rag_result["grounded"],
        "prompt_injection_blocked": rag_result["prompt_injection_blocked"],
        "reply": {
            "id": ai_msg.id,
            "role": ai_msg.role,
            "content": ai_msg.content,
            "citations": ai_msg.citations,
            "agent_used": ai_msg.agent_used,
            "confidence": ai_msg.confidence,
            "prompt_tokens": ai_msg.prompt_tokens,
            "completion_tokens": ai_msg.completion_tokens,
            "total_tokens": ai_msg.total_tokens,
            "latency_ms": ai_msg.latency_ms,
            "feedback": ai_msg.feedback,
            "created_at": ai_msg.created_at.isoformat(),
        },
    }


@router.post("/messages/{message_id}/feedback")
def submit_message_feedback(
    message_id: int,
    payload: MessageFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    msg = (
        db.query(AIMessage)
        .join(AIConversation, AIMessage.conversation_id == AIConversation.id)
        .filter(
            AIMessage.id == message_id,
            AIConversation.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.feedback = payload.feedback
    db.commit()
    return {"id": msg.id, "feedback": msg.feedback}


@router.post("/conversations/{conversation_id}/escalate")
def escalate_conversation(
    conversation_id: int,
    payload: EscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    repo = TenantRepository(db, AIConversation, current_user.organization_id)
    conv = repo.get_by_id(conversation_id)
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
            content=f"Conversation escalated to {payload.escalate_to}. Reason: {payload.reason}. Logged in Approval Centre.",
            citations=[],
            agent_used="Human Escalation Router",
            confidence=1.0,
        )
    )
    db.add(
        ApprovalRequest(
            organization_id=current_user.organization_id,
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
    record_user_audit(
        db,
        current_user,
        action="AI_CONVERSATION_ESCALATED",
        resource=f"Conversation #{conv.id}",
        details=f"Escalated to {payload.escalate_to}",
    )
    db.commit()
    return {"message": "Conversation escalated to human specialist", "status": conv.status, "escalated_to": conv.escalated_to}
