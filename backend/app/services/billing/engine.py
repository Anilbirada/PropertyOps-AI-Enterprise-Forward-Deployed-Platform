"""
Phase 12 SaaS Subscription, Sandbox Payment Adapter, Usage Metering,
Invoice Generation & Centralized Entitlement Engine.
All payment processing defaults to clearly labeled SANDBOX mode until live
Stripe/Razorpay credentials are configured. Zero raw card data is ever stored.
"""
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...models import (
    BillingAccount,
    InvoiceRecord,
    KnowledgeDocument,
    MonthlyUsageSummary,
    Notification,
    Organization,
    OrganizationSubscription,
    PaymentRecord,
    PaymentWebhookEvent,
    PlanEntitlement,
    Property,
    SubscriptionHistory,
    SubscriptionPlan,
    UsageEvent,
    User,
    WorkflowExecution,
)

PLAN_CATALOG: List[Dict[str, Any]] = [
    {
        "slug": "starter",
        "name": "Starter",
        "description": "Basic property management, limited users, basic AI assistant & reporting.",
        "monthly_price_usd": 49.0,
        "annual_price_usd": 490.0,
        "is_custom": False,
        "display_order": 1,
        "entitlements": {
            "max_users": (5, True),
            "max_properties": (10, True),
            "max_documents": (25, True),
            "monthly_ai_requests": (500, True),
            "monthly_tokens": (100000, True),
            "workflow_executions": (100, True),
            "rag_enabled": (1, False),
            "multi_agent_enabled": (1, False),
            "enterprise_integrations": (1, False),
        },
    },
    {
        "slug": "professional",
        "name": "Professional",
        "description": "Expanded team limits, RAG document intelligence, AI agents & workflow automation.",
        "monthly_price_usd": 199.0,
        "annual_price_usd": 1990.0,
        "is_custom": False,
        "display_order": 2,
        "entitlements": {
            "max_users": (25, True),
            "max_properties": (75, True),
            "max_documents": (250, True),
            "monthly_ai_requests": (5000, True),
            "monthly_tokens": (1000000, True),
            "workflow_executions": (1500, True),
            "rag_enabled": (1, True),
            "multi_agent_enabled": (1, True),
            "enterprise_integrations": (1, False),
        },
    },
    {
        "slug": "business",
        "name": "Business",
        "description": "Multiple AI agents, advanced workflows, enterprise integrations & approval governance.",
        "monthly_price_usd": 499.0,
        "annual_price_usd": 4990.0,
        "is_custom": False,
        "display_order": 3,
        "entitlements": {
            "max_users": (100, True),
            "max_properties": (500, True),
            "max_documents": (2000, True),
            "monthly_ai_requests": (25000, True),
            "monthly_tokens": (5000000, True),
            "workflow_executions": (10000, True),
            "rag_enabled": (1, True),
            "multi_agent_enabled": (1, True),
            "enterprise_integrations": (1, True),
        },
    },
    {
        "slug": "enterprise",
        "name": "Enterprise",
        "description": "Custom limits, dedicated integrations, SLA support & enterprise security configuration.",
        "monthly_price_usd": 1499.0,
        "annual_price_usd": 14990.0,
        "is_custom": True,
        "display_order": 4,
        "entitlements": {
            "max_users": (-1, True),
            "max_properties": (-1, True),
            "max_documents": (-1, True),
            "monthly_ai_requests": (-1, True),
            "monthly_tokens": (-1, True),
            "workflow_executions": (-1, True),
            "rag_enabled": (1, True),
            "multi_agent_enabled": (1, True),
            "enterprise_integrations": (1, True),
        },
    },
]


def ensure_plans_seeded(db: Session) -> List[SubscriptionPlan]:
    existing = {p.slug: p for p in db.query(SubscriptionPlan).all()}
    for spec in PLAN_CATALOG:
        plan = existing.get(spec["slug"])
        if not plan:
            plan = SubscriptionPlan(
                slug=spec["slug"],
                name=spec["name"],
                description=spec["description"],
                monthly_price_usd=spec["monthly_price_usd"],
                annual_price_usd=spec["annual_price_usd"],
                currency="USD",
                is_custom=spec["is_custom"],
                display_order=spec["display_order"],
                is_active=True,
            )
            db.add(plan)
            db.flush()
            existing[plan.slug] = plan
            for ek, (lim, enabled) in spec["entitlements"].items():
                db.add(
                    PlanEntitlement(
                        plan_id=plan.id,
                        entitlement_key=ek,
                        limit_value=lim,
                        feature_enabled=enabled,
                    )
                )
    db.flush()
    return db.query(SubscriptionPlan).order_by(SubscriptionPlan.display_order.asc()).all()


def _notify_org(db: Session, org_id: int, title: str, message: str, severity: str = "info") -> None:
    db.add(
        Notification(
            organization_id=org_id,
            title=title[:200],
            message=message,
            severity=severity,
            link_path="/billing",
        )
    )


def ensure_org_subscription(db: Session, org_id: int) -> OrganizationSubscription:
    ensure_plans_seeded(db)
    sub = db.query(OrganizationSubscription).filter(OrganizationSubscription.organization_id == org_id).first()
    if not sub:
        starter = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == "starter").first()
        now = datetime.now(timezone.utc)
        sub = OrganizationSubscription(
            organization_id=org_id,
            plan_id=starter.id,
            plan_slug=starter.slug,
            billing_cycle="monthly",
            status="trial",
            trial_ends_at=now + timedelta(days=14),
            current_period_start=now,
            current_period_end=now + timedelta(days=14),
            provider="stripe_sandbox",
            mode="sandbox",
        )
        db.add(sub)
        db.flush()
        db.add(
            SubscriptionHistory(
                organization_id=org_id,
                subscription_id=sub.id,
                from_plan="",
                to_plan=starter.slug,
                from_status="",
                to_status="trial",
                actor="System",
                reason="14-day trial started",
            )
        )
        _notify_org(db, org_id, "Trial Started", f"Your 14-day trial on the {starter.name} plan is active.", "info")
    return sub


def get_org_billing_account(db: Session, org_id: int) -> BillingAccount:
    acct = db.query(BillingAccount).filter(BillingAccount.organization_id == org_id).first()
    if not acct:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        acct = BillingAccount(
            organization_id=org_id,
            legal_name=org.name if org else "PropertyOps Tenant",
            billing_email=f"billing@org-{org_id}.example",
            currency="USD",
        )
        db.add(acct)
        db.flush()
    return acct


def get_payment_webhook_secret(provider: str) -> str:
    return os.getenv(f"PAYMENT_WEBHOOK_SECRET_{provider.upper()}") or get_settings().JWT_SECRET_KEY


def compute_payment_signature(provider: str, raw_body: bytes) -> str:
    secret = get_payment_webhook_secret(provider).encode("utf-8")
    return f"sha256={hmac.new(secret, raw_body, hashlib.sha256).hexdigest()}"


def process_sandbox_payment(
    db: Session,
    org_id: int,
    sub: OrganizationSubscription,
    plan: SubscriptionPlan,
    provider: str,
    idempotency_key: str,
    simulate_failure: bool = False,
) -> Dict[str, Any]:
    existing = (
        db.query(PaymentRecord)
        .filter(PaymentRecord.organization_id == org_id, PaymentRecord.idempotency_key == idempotency_key)
        .first()
    )
    if existing:
        return {
            "duplicate_prevented": True,
            "payment_id": existing.id,
            "provider_tx_id": existing.provider_tx_id,
            "status": existing.status,
            "amount_usd": existing.amount_usd,
            "mode": existing.mode,
            "simulated": True,
        }

    amount = plan.annual_price_usd if sub.billing_cycle == "annual" else plan.monthly_price_usd
    tx_id = f"sbx_{provider}_{uuid.uuid4().hex[:12]}"
    status = "failed" if simulate_failure else "succeeded"

    pay = PaymentRecord(
        organization_id=org_id,
        subscription_id=sub.id,
        provider=provider,
        mode="sandbox",
        provider_tx_id=tx_id,
        idempotency_key=idempotency_key,
        amount_usd=amount,
        currency=plan.currency,
        status=status,
        failure_reason="Simulated sandbox card decline" if simulate_failure else "",
        metadata_json={"simulated": True, "plan_slug": plan.slug, "billing_cycle": sub.billing_cycle},
    )
    db.add(pay)
    db.flush()

    inv = None
    if status == "succeeded":
        tax = round(amount * 0.0, 2)
        inv = InvoiceRecord(
            organization_id=org_id,
            payment_id=pay.id,
            invoice_number=f"INV-{org_id}-{uuid.uuid4().hex[:8].upper()}",
            plan_slug=plan.slug,
            subtotal_usd=amount,
            tax_usd=tax,
            total_usd=round(amount + tax, 2),
            currency=plan.currency,
            status="paid",
            mode="sandbox",
            line_items_json=[
                {
                    "description": f"PropertyOps AI {plan.name} Plan ({sub.billing_cycle}) [SANDBOX]",
                    "quantity": 1,
                    "unit_price_usd": amount,
                    "amount_usd": amount,
                }
            ],
        )
        db.add(inv)
        sub.status = "active"
        sub.current_period_start = datetime.now(timezone.utc)
        sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=365 if sub.billing_cycle == "annual" else 30)
        _notify_org(db, org_id, "Payment Succeeded", f"Sandbox payment {tx_id} succeeded for {plan.name}.", "success")
    else:
        sub.status = "past_due"
        sub.grace_period_ends_at = datetime.now(timezone.utc) + timedelta(days=7)
        _notify_org(db, org_id, "Payment Failed", f"Sandbox payment failed for {plan.name}. Grace period: 7 days.", "warning")

    db.flush()
    return {
        "duplicate_prevented": False,
        "payment_id": pay.id,
        "provider_tx_id": pay.provider_tx_id,
        "status": pay.status,
        "amount_usd": pay.amount_usd,
        "invoice_id": inv.id if inv else None,
        "invoice_number": inv.invoice_number if inv else None,
        "mode": "sandbox",
        "simulated": True,
        "failure_reason": pay.failure_reason,
    }


def record_usage_event(
    db: Session,
    org_id: int,
    event_id: str,
    metric_name: str,
    quantity: float = 1.0,
    user_id: Optional[int] = None,
    source_ref: str = "",
    provider_cost_usd: float = 0.0,
    commercial_charge_usd: float = 0.0,
) -> Dict[str, Any]:
    dup = (
        db.query(UsageEvent)
        .filter(UsageEvent.organization_id == org_id, UsageEvent.event_id == event_id)
        .first()
    )
    if dup:
        return {"duplicate_prevented": True, "id": dup.id, "metric_name": dup.metric_name}

    period = datetime.now(timezone.utc).strftime("%Y-%m")
    ev = UsageEvent(
        organization_id=org_id,
        user_id=user_id,
        event_id=event_id,
        metric_name=metric_name,
        quantity=quantity,
        period_month=period,
        source_ref=source_ref,
        estimated_provider_cost_usd=provider_cost_usd,
        commercial_charge_usd=commercial_charge_usd,
    )
    db.add(ev)

    summary = (
        db.query(MonthlyUsageSummary)
        .filter(
            MonthlyUsageSummary.organization_id == org_id,
            MonthlyUsageSummary.period_month == period,
            MonthlyUsageSummary.metric_name == metric_name,
        )
        .first()
    )
    if summary:
        summary.total_quantity += quantity
        summary.total_provider_cost_usd = round(summary.total_provider_cost_usd + provider_cost_usd, 6)
        summary.total_commercial_charge_usd = round(summary.total_commercial_charge_usd + commercial_charge_usd, 6)
    else:
        db.add(
            MonthlyUsageSummary(
                organization_id=org_id,
                period_month=period,
                metric_name=metric_name,
                total_quantity=quantity,
                total_provider_cost_usd=round(provider_cost_usd, 6),
                total_commercial_charge_usd=round(commercial_charge_usd, 6),
            )
        )
    db.flush()
    return {"duplicate_prevented": False, "id": ev.id, "metric_name": metric_name, "period_month": period}


def check_entitlement(db: Session, org_id: int, entitlement_key: str) -> Dict[str, Any]:
    sub = ensure_org_subscription(db, org_id)
    if sub.status == "suspended":
        return {"allowed": False, "reason": "Organization subscription is suspended.", "plan_slug": sub.plan_slug}

    ent = (
        db.query(PlanEntitlement)
        .filter(PlanEntitlement.plan_id == sub.plan_id, PlanEntitlement.entitlement_key == entitlement_key)
        .first()
    )
    if not ent:
        return {"allowed": True, "limit": -1, "used": 0, "plan_slug": sub.plan_slug}
    if not ent.feature_enabled:
        return {
            "allowed": False,
            "reason": f"Feature '{entitlement_key}' is not included in the '{sub.plan_slug}' plan. Upgrade required.",
            "plan_slug": sub.plan_slug,
        }

    used = 0
    if entitlement_key == "max_users":
        used = db.query(User).filter(User.organization_id == org_id).count()
    elif entitlement_key == "max_properties":
        used = db.query(Property).filter(Property.organization_id == org_id).count()
    elif entitlement_key == "max_documents":
        used = db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id).count()
    elif entitlement_key == "workflow_executions":
        used = db.query(WorkflowExecution).filter(WorkflowExecution.organization_id == org_id).count()
    else:
        period = datetime.now(timezone.utc).strftime("%Y-%m")
        row = (
            db.query(MonthlyUsageSummary)
            .filter(
                MonthlyUsageSummary.organization_id == org_id,
                MonthlyUsageSummary.period_month == period,
                MonthlyUsageSummary.metric_name == entitlement_key,
            )
            .first()
        )
        used = int(row.total_quantity) if row else 0

    if ent.limit_value == -1:
        return {"allowed": True, "limit": -1, "used": used, "plan_slug": sub.plan_slug}
    allowed = used < ent.limit_value
    return {
        "allowed": allowed,
        "limit": ent.limit_value,
        "used": used,
        "remaining": max(0, ent.limit_value - used),
        "plan_slug": sub.plan_slug,
        "reason": "" if allowed else f"Plan limit reached for '{entitlement_key}' ({used}/{ent.limit_value}).",
    }


def verify_payment_webhook(
    db: Session,
    provider: str,
    raw_body: bytes,
    payload: Dict[str, Any],
    signature_header: str,
) -> Dict[str, Any]:
    expected = compute_payment_signature(provider, raw_body)
    if not signature_header or not hmac.compare_digest(signature_header.strip(), expected):
        raise PermissionError("Invalid payment webhook HMAC-SHA256 signature")

    event_id = str(payload.get("event_id") or payload.get("id") or "").strip()
    if not event_id:
        raise ValueError("Missing event_id in payment webhook payload")

    existing = (
        db.query(PaymentWebhookEvent)
        .filter(PaymentWebhookEvent.provider == provider, PaymentWebhookEvent.event_id == event_id)
        .first()
    )
    if existing:
        raise LookupError(f"Duplicate payment webhook event '{event_id}'")

    evt = PaymentWebhookEvent(
        organization_id=payload.get("organization_id"),
        provider=provider,
        event_id=event_id,
        event_type=str(payload.get("event_type") or "payment.succeeded"),
        signature_valid=True,
        payload_json=payload,
        status="processed",
    )
    db.add(evt)
    db.commit()
    return {"provider": provider, "event_id": event_id, "signature_valid": True, "status": "processed"}
