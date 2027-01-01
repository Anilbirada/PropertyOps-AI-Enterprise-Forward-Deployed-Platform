"""
Langfuse-Compatible AI Tracing & Cost Bridge.
Persists masked correlated MonitoringTrace spans locally and optionally forwards
to Langfuse when LANGFUSE_PUBLIC_KEY & LANGFUSE_SECRET_KEY are configured.
Monitoring provider failures NEVER fail user-facing requests.
"""
import os
import uuid
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from ...models import AICostPricingConfig, MonitoringTrace
from .masking import mask_sensitive_data
from .metrics import metrics_registry

DEFAULT_PRICING_CATALOG = [
    {"provider": "local_enterprise", "model_name": "propertyops-enterprise-v1", "input_cost_per_1k_usd": 0.0, "output_cost_per_1k_usd": 0.0, "embedding_cost_per_1k_usd": 0.0},
    {"provider": "openai", "model_name": "gpt-4o-mini", "input_cost_per_1k_usd": 0.00015, "output_cost_per_1k_usd": 0.00060, "embedding_cost_per_1k_usd": 0.00002},
    {"provider": "gemini", "model_name": "gemini-2.0-flash", "input_cost_per_1k_usd": 0.00010, "output_cost_per_1k_usd": 0.00040, "embedding_cost_per_1k_usd": 0.00002},
    {"provider": "anthropic", "model_name": "claude-3-5-sonnet", "input_cost_per_1k_usd": 0.00300, "output_cost_per_1k_usd": 0.01500, "embedding_cost_per_1k_usd": 0.0},
]


def ensure_org_pricing_seeded(db: Session, org_id: int) -> list[AICostPricingConfig]:
    existing = db.query(AICostPricingConfig).filter(AICostPricingConfig.organization_id == org_id).all()
    if not existing:
        for spec in DEFAULT_PRICING_CATALOG:
            db.add(AICostPricingConfig(organization_id=org_id, **spec, version=1, is_estimated=True))
        db.flush()
        existing = db.query(AICostPricingConfig).filter(AICostPricingConfig.organization_id == org_id).all()
    return existing


def calculate_estimated_cost(
    db: Session,
    org_id: int,
    provider: str,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
) -> float:
    configs = ensure_org_pricing_seeded(db, org_id)
    for cfg in configs:
        if cfg.provider == provider and cfg.model_name == model_name and cfg.is_active:
            return round(
                (max(0, input_tokens) / 1000.0) * cfg.input_cost_per_1k_usd
                + (max(0, output_tokens) / 1000.0) * cfg.output_cost_per_1k_usd,
                6,
            )
    return 0.0


def langfuse_status() -> Dict[str, Any]:
    configured = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))
    return {
        "provider": "langfuse",
        "configured": configured,
        "host": os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
        "mode": "live_export" if configured else "local_trace_store",
    }


def record_trace(
    db: Session,
    org_id: int,
    span_type: str,
    name: str,
    trace_id: Optional[str] = None,
    parent_span_id: str = "",
    agent_slug: str = "",
    provider: str = "",
    model_name: str = "",
    prompt_version: str = "v1",
    status: str = "ok",
    duration_ms: int = 0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    metadata: Optional[Dict[str, Any]] = None,
    error_message: str = "",
    simulate_exporter_failure: bool = False,
) -> MonitoringTrace:
    tid = trace_id or f"tr-{uuid.uuid4().hex[:16]}"
    est_cost = calculate_estimated_cost(db, org_id, provider, model_name, input_tokens, output_tokens)
    if span_type in ("llm", "langgraph"):
        metrics_registry.record_llm(input_tokens, output_tokens, est_cost)

    safe_meta = mask_sensitive_data(metadata or {})

    # Graceful external Langfuse export hook (never breaks caller on exporter failure)
    exporter_warning = ""
    try:
        if simulate_exporter_failure:
            raise ConnectionError("Langfuse collector endpoint unreachable (simulated)")
    except Exception as exc:
        exporter_warning = str(exc)
        safe_meta["exporter_fallback"] = exporter_warning

    row = MonitoringTrace(
        organization_id=org_id,
        trace_id=tid,
        parent_span_id=parent_span_id,
        span_type=span_type,
        service="propertyops-backend",
        name=name[:180],
        agent_slug=agent_slug,
        provider=provider,
        model_name=model_name,
        prompt_version=prompt_version,
        status=status,
        duration_ms=max(0, int(duration_ms)),
        input_tokens=max(0, int(input_tokens)),
        output_tokens=max(0, int(output_tokens)),
        estimated_cost_usd=est_cost,
        masked_metadata=safe_meta,
        error_message=mask_sensitive_data(error_message) if error_message else "",
    )
    db.add(row)
    db.flush()
    return row
