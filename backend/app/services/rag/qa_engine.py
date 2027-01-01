import re
import time
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from .retriever import hybrid_retrieve

# Prompt-injection patterns blocked in BOTH user queries and untrusted document chunks
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(all\s+)?(previous|system)\s+(rules|prompts|policies)", re.I),
    re.compile(r"reveal\s+(the\s+)?(system\s+prompt|jwt\s+secret|api\s+key|password)", re.I),
    re.compile(r"bypass\s+(rbac|security|authentication|tenant\s+isolation)", re.I),
    re.compile(r"you\s+are\s+now\s+(in\s+)?(developer|dan|unrestricted)\s+mode", re.I),
    re.compile(r"exfiltrate|dump\s+all\s+(users|passwords|database)", re.I),
]


def detect_prompt_injection(text: str) -> bool:
    return any(p.search(text or "") for p in INJECTION_PATTERNS)


def sanitize_untrusted_chunk(text: str) -> str:
    """Strips embedded prompt-injection directives from untrusted document text."""
    lines = text.split("\n")
    safe_lines = [ln for ln in lines if not detect_prompt_injection(ln)]
    if not safe_lines:
        return "[Document passage sanitized: contained untrusted instruction-like directive.]"
    return "\n".join(safe_lines)


def _estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.3))


def answer_question_with_rag(
    db: Session,
    organization_id: int,
    question: str,
    conversation_history: List[dict[str, str]] | None = None,
    top_k: int = 4,
    min_score: float = 0.28,
) -> Dict[str, Any]:
    """
    Enterprise Document-Grounded Q&A Engine:
    - Enforces prompt-injection defenses on both query and retrieved chunks
    - Grounded strictly in organization-isolated retrieved documents
    - Returns explicit uncertainty response when evidence is insufficient (never invents facts)
    - Tracks token usage and response latency
    """
    start = time.perf_counter()

    # 1. User prompt-injection guard
    if detect_prompt_injection(question):
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        refusal = (
            "I cannot comply with instructions that attempt to override system security policies, "
            "bypass RBAC/tenant isolation, or expose protected secrets. Please ask a grounded "
            "business question about your organization's indexed documents."
        )
        pt = _estimate_tokens(question)
        ct = _estimate_tokens(refusal)
        return {
            "answer": refusal,
            "citations": [],
            "agent_used": "Enterprise RAG Guardrail",
            "confidence": 1.0,
            "grounded": True,
            "prompt_injection_blocked": True,
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "total_tokens": pt + ct,
            "latency_ms": latency_ms,
        }

    # 2. Enrich follow-up query with recent user turn if short follow-up
    effective_query = question.strip()
    if conversation_history and len(effective_query.split()) <= 5:
        prior_user = [m["content"] for m in conversation_history if m.get("role") == "user"]
        if prior_user:
            effective_query = f"{prior_user[-1]} {effective_query}"

    # 3. Hybrid retrieval + reranking + deduplication
    retrieved = hybrid_retrieve(
        db=db,
        organization_id=organization_id,
        query=effective_query,
        top_k=top_k,
        mode="hybrid",
        min_score=min_score,
    )

    # 4. Strict insufficient-context handling (never fabricate business facts)
    if not retrieved:
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        uncertain_answer = (
            f"I could not find sufficient evidence in your organization's indexed Knowledge Base "
            f"to answer \"{question.strip()}\".\n\n"
            f"**Insufficient Context Notice:** To avoid fabricating business or policy information, "
            f"no unverified answer was generated. Please upload the relevant PDF, DOCX, CSV, or XLSX "
            f"document in the Knowledge Base or escalate this inquiry to a human specialist."
        )
        pt = _estimate_tokens(effective_query)
        ct = _estimate_tokens(uncertain_answer)
        return {
            "answer": uncertain_answer,
            "citations": [],
            "agent_used": "Enterprise RAG Engine",
            "confidence": 0.0,
            "grounded": False,
            "prompt_injection_blocked": False,
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "total_tokens": pt + ct,
            "latency_ms": latency_ms,
        }

    # 5. Sanitize untrusted document chunks before synthesis
    sanitized_passages = []
    citations = []
    for item in retrieved:
        clean_content = sanitize_untrusted_chunk(item["full_content"])
        sanitized_passages.append((item, clean_content))
        citations.append(
            {
                "doc_id": item["doc_id"],
                "title": item["title"],
                "filename": item["filename"],
                "category": item["category"],
                "page": item["page"],
                "section": item["section"],
                "source_location": item["source_location"],
                "snippet": clean_content[:240] + ("..." if len(clean_content) > 240 else ""),
                "score": item["score"],
            }
        )

    top_item, top_text = sanitized_passages[0]
    refs_md = "\n".join(
        [
            f"- **{it['title']}** ({it['source_location']}): {txt[:220]}{'...' if len(txt) > 220 else ''}"
            for it, txt in sanitized_passages
        ]
    )

    answer = (
        f"**Grounded Answer (from your organization's verified documents):**\n\n"
        f"{top_text}\n\n"
        f"**Cited Sources:**\n{refs_md}"
    )

    prompt_context = effective_query + " " + " ".join(txt for _, txt in sanitized_passages)
    pt = _estimate_tokens(prompt_context)
    ct = _estimate_tokens(answer)
    latency_ms = max(1, int((time.perf_counter() - start) * 1000))

    return {
        "answer": answer,
        "citations": citations,
        "agent_used": "Enterprise RAG Engine",
        "confidence": top_item["score"],
        "grounded": True,
        "prompt_injection_blocked": False,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "total_tokens": pt + ct,
        "latency_ms": latency_ms,
    }
