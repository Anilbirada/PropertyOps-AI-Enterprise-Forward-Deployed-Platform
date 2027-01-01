"""
Phase 12 Enterprise SaaS Billing, Subscriptions, Usage Metering, Entitlements,
Invoices, Payment Webhooks & Super Admin Revenue APIs.
"""
import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    InvoiceRecord,
    KnowledgeDocument,
    MonthlyUsageSummary,
    Organization,
    OrganizationSubscription,
    PaymentRecord,
    PlanEntitlement,
    Property,
    SubscriptionHistory,
    SubscriptionPlan,
    UsageEvent,
    User,
    WorkflowExecution,
)
from ...services.audit_service import record_user_audit
from ...services.billing.engine import (
    check_entitlement,
    ensure_org_subscription,
    ensure_plans_seeded,
    get_org_billing_account,
    process_sandbox_payment,
    record_usage_event,
    verify_payment_webhook,
)

router = APIRouter(prefix="/billing", tags=["SaaS Billing & Subscriptions"])
admin_billing_router = APIRouter(prefix="/admin", tags=["SaaS Super Admin Billing"])
payment_webhook_router = APIRouter(prefix="/webhooks/payments", tags=["Payment Webhooks"])


class SubscriptionSelectRequest(BaseModel):
    plan_slug: str = Field(..., pattern="^(starter|professional|business|enterprise)$")
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|annual)$")
    provider: str = Field(default="stripe", pattern="^(stripe|razorpay)$")
    idempotency_key: str = Field(default="")


class PaymentCreateRequest(BaseModel):
    provider: str = Field(default="stripe", pattern="^(stripe|razorpay)$")
    idempotency_key: str = Field(..., min_length=3, max_length=120)
    simulate_failure: bool = False


class UsageRecordRequest(BaseModel):
    event_id: str = Field(..., min_length=3, max_length=120)
    metric_name: str = Field(..., min_length=2, max_length=80)
    quantity: float = Field(default=1.0, gt=0)
    provider_cost_usd: float = Field(default=0.0, ge=0)
    commercial_charge_usd: float = Field(default=0.0, ge=0)


def _require_super_admin(current_user: User = Depends(require_permissions("settings.manage"))) -> User:
    if current_user.role != "platform_super_admin":
        raise HTTPException(status_code=403, detail="Platform Super Admin access required.")
    return current_user


def _transition_sub(db: Session, sub: OrganizationSubscription, plan: SubscriptionPlan, new_status: str, actor: str, reason: str):
    old_plan = sub.plan_slug
    old_status = sub.status
    sub.plan_id = plan.id
    sub.plan_slug = plan.slug
    sub.status = new_status
    if new_status == "cancelled":
        sub.cancelled_at = datetime.now(timezone.utc)
    db.add(
        SubscriptionHistory(
            organization_id=sub.organization_id,
            subscription_id=sub.id,
            from_plan=old_plan,
            to_plan=plan.slug,
            from_status=old_status,
            to_status=new_status,
            actor=actor,
            reason=reason,
        )
    )
    db.flush()


@router.get("/plans")
def list_plans(db: Session = Depends(get_db)):
    plans = ensure_plans_seeded(db)
    db.commit()
    out = []
    for p in plans:
        ents = db.query(PlanEntitlement).filter(PlanEntitlement.plan_id == p.id).all()
        out.append(
            {
                "id": p.id,
                "slug": p.slug,
                "name": p.name,
                "description": p.description,
                "monthly_price_usd": p.monthly_price_usd,
                "annual_price_usd": p.annual_price_usd,
                "currency": p.currency,
                "is_custom": p.is_custom,
                "entitlements": {
                    e.entitlement_key: {"limit": e.limit_value, "enabled": bool(e.feature_enabled)} for e in ents
                },
            }
        )
    return {"plans": out}


@router.get("/subscription")
def get_current_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    acct = get_org_billing_account(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
    ents = db.query(PlanEntitlement).filter(PlanEntitlement.plan_id == sub.plan_id).all()
    hist = (
        db.query(SubscriptionHistory)
        .filter(SubscriptionHistory.organization_id == current_user.organization_id)
        .order_by(SubscriptionHistory.id.desc())
        .limit(20)
        .all()
    )
    db.commit()
    return {
        "id": sub.id,
        "organization_id": sub.organization_id,
        "plan_slug": sub.plan_slug,
        "plan_name": plan.name if plan else sub.plan_slug,
        "monthly_price_usd": plan.monthly_price_usd if plan else 0.0,
        "billing_cycle": sub.billing_cycle,
        "status": sub.status,
        "provider": sub.provider,
        "mode": sub.mode,
        "simulated": sub.mode == "sandbox",
        "trial_ends_at": sub.trial_ends_at.isoformat() if sub.trial_ends_at else None,
        "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
        "billing_account": {
            "legal_name": acct.legal_name,
            "billing_email": acct.billing_email,
            "currency": acct.currency,
        },
        "entitlements": {e.entitlement_key: {"limit": e.limit_value, "enabled": bool(e.feature_enabled)} for e in ents},
        "history": [
            {
                "from_plan": h.from_plan,
                "to_plan": h.to_plan,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "actor": h.actor,
                "reason": h.reason,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in hist
        ],
    }


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def create_or_activate_subscription(
    payload: SubscriptionSelectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    sub.billing_cycle = payload.billing_cycle
    sub.provider = f"{payload.provider}_sandbox"
    sub.mode = "sandbox"
    _transition_sub(db, sub, plan, "active", current_user.full_name, f"Activated {plan.name} plan (sandbox)")
    idemp = payload.idempotency_key or f"sub-act-{current_user.organization_id}-{plan.slug}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    pay = process_sandbox_payment(db, current_user.organization_id, sub, plan, payload.provider, idemp)
    record_user_audit(db, current_user, action="SUBSCRIPTION_ACTIVATED", resource=plan.name, details=f"mode=sandbox, tx={pay['provider_tx_id']}")
    db.commit()
    return {"subscription_status": sub.status, "plan_slug": sub.plan_slug, "payment": pay}


@router.post("/subscriptions/upgrade")
def upgrade_subscription(
    payload: SubscriptionSelectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    _transition_sub(db, sub, plan, "active", current_user.full_name, f"Upgraded to {plan.name}")
    idemp = payload.idempotency_key or f"upg-{current_user.organization_id}-{plan.slug}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    pay = process_sandbox_payment(db, current_user.organization_id, sub, plan, payload.provider, idemp)
    db.commit()
    return {"subscription_status": sub.status, "plan_slug": sub.plan_slug, "payment": pay}


@router.post("/subscriptions/downgrade")
def downgrade_subscription(
    payload: SubscriptionSelectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.slug == payload.plan_slug).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    _transition_sub(db, sub, plan, "active", current_user.full_name, f"Downgraded to {plan.name}")
    db.commit()
    return {"subscription_status": sub.status, "plan_slug": sub.plan_slug}


@router.post("/subscriptions/cancel")
def cancel_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
    _transition_sub(db, sub, plan, "cancelled", current_user.full_name, "Cancelled by organization administrator")
    db.commit()
    return {"subscription_status": sub.status, "plan_slug": sub.plan_slug}


@router.post("/subscriptions/renew")
def renew_subscription(
    payload: PaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
    pay = process_sandbox_payment(
        db, current_user.organization_id, sub, plan, payload.provider, payload.idempotency_key, payload.simulate_failure
    )
    _transition_sub(db, sub, plan, sub.status, current_user.full_name, f"Renewal attempt -> {pay['status']}")
    db.commit()
    return {"subscription_status": sub.status, "payment": pay}


@router.post("/subscriptions/suspend")
def suspend_subscription(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
    _transition_sub(db, sub, plan, "suspended", current_user.full_name, "Account suspended")
    db.commit()
    return {"subscription_status": sub.status}


@router.get("/entitlements/{entitlement_key}")
def check_entitlement_endpoint(
    entitlement_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    res = check_entitlement(db, current_user.organization_id, entitlement_key)
    db.commit()
    return res


@router.get("/usage")
def get_billing_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    org_id = current_user.organization_id
    period = datetime.now(timezone.utc).strftime("%Y-%m")
    summaries = (
        db.query(MonthlyUsageSummary)
        .filter(MonthlyUsageSummary.organization_id == org_id, MonthlyUsageSummary.period_month == period)
        .all()
    )
    return {
        "period_month": period,
        "active_users": db.query(User).filter(User.organization_id == org_id).count(),
        "properties": db.query(Property).filter(Property.organization_id == org_id).count(),
        "documents": db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id).count(),
        "workflow_executions": db.query(WorkflowExecution).filter(WorkflowExecution.organization_id == org_id).count(),
        "metered_metrics": [
            {
                "metric_name": s.metric_name,
                "total_quantity": s.total_quantity,
                "provider_cost_usd": s.total_provider_cost_usd,
                "commercial_charge_usd": s.total_commercial_charge_usd,
            }
            for s in summaries
        ],
    }


@router.get("/usage/history")
def get_usage_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    events = (
        db.query(UsageEvent)
        .filter(UsageEvent.organization_id == current_user.organization_id)
        .order_by(UsageEvent.id.desc())
        .limit(100)
        .all()
    )
    return {
        "events": [
            {
                "id": e.id,
                "event_id": e.event_id,
                "metric_name": e.metric_name,
                "quantity": e.quantity,
                "period_month": e.period_month,
                "provider_cost_usd": e.estimated_provider_cost_usd,
                "commercial_charge_usd": e.commercial_charge_usd,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ]
    }


@router.post("/usage/record", status_code=status.HTTP_201_CREATED)
def record_usage_endpoint(
    payload: UsageRecordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("dashboard.view")),
):
    res = record_usage_event(
        db=db,
        org_id=current_user.organization_id,
        event_id=payload.event_id,
        metric_name=payload.metric_name,
        quantity=payload.quantity,
        user_id=current_user.id,
        provider_cost_usd=payload.provider_cost_usd,
        commercial_charge_usd=payload.commercial_charge_usd,
    )
    db.commit()
    return res


@router.post("/payments")
def create_payment(
    payload: PaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    sub = ensure_org_subscription(db, current_user.organization_id)
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
    res = process_sandbox_payment(
        db, current_user.organization_id, sub, plan, payload.provider, payload.idempotency_key, payload.simulate_failure
    )
    db.commit()
    return res


@router.get("/payments")
def list_payments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    rows = (
        db.query(PaymentRecord)
        .filter(PaymentRecord.organization_id == current_user.organization_id)
        .order_by(PaymentRecord.id.desc())
        .all()
    )
    return {
        "payments": [
            {
                "id": p.id,
                "provider": p.provider,
                "mode": p.mode,
                "simulated": p.mode == "sandbox",
                "provider_tx_id": p.provider_tx_id,
                "amount_usd": p.amount_usd,
                "currency": p.currency,
                "status": p.status,
                "refund_status": p.refund_status,
                "failure_reason": p.failure_reason,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in rows
        ]
    }


@router.get("/payments/{payment_id}")
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    p = (
        db.query(PaymentRecord)
        .filter(PaymentRecord.id == payment_id, PaymentRecord.organization_id == current_user.organization_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Payment record not found")
    return {
        "id": p.id,
        "provider_tx_id": p.provider_tx_id,
        "amount_usd": p.amount_usd,
        "status": p.status,
        "mode": p.mode,
        "simulated": p.mode == "sandbox",
        "failure_reason": p.failure_reason,
    }


@router.get("/invoices")
def list_invoices(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    rows = (
        db.query(InvoiceRecord)
        .filter(InvoiceRecord.organization_id == current_user.organization_id)
        .order_by(InvoiceRecord.id.desc())
        .all()
    )
    return {
        "invoices": [
            {
                "id": i.id,
                "invoice_number": i.invoice_number,
                "plan_slug": i.plan_slug,
                "subtotal_usd": i.subtotal_usd,
                "tax_usd": i.tax_usd,
                "total_usd": i.total_usd,
                "currency": i.currency,
                "status": i.status,
                "mode": i.mode,
                "simulated": i.mode == "sandbox",
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in rows
        ]
    }


@router.get("/invoices/{invoice_id}")
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    inv = (
        db.query(InvoiceRecord)
        .filter(InvoiceRecord.id == invoice_id, InvoiceRecord.organization_id == current_user.organization_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "plan_slug": inv.plan_slug,
        "total_usd": inv.total_usd,
        "status": inv.status,
        "mode": inv.mode,
        "line_items": inv.line_items_json or [],
    }


@router.get("/invoices/{invoice_id}/download", response_class=PlainTextResponse)
def download_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("settings.manage")),
):
    inv = (
        db.query(InvoiceRecord)
        .filter(InvoiceRecord.id == invoice_id, InvoiceRecord.organization_id == current_user.organization_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    text = (
        f"PROPERTYOPS AI ENTERPRISE INVOICE [{inv.mode.upper()}]\n"
        f"Invoice Number: {inv.invoice_number}\n"
        f"Organization ID: {inv.organization_id}\n"
        f"Plan: {inv.plan_slug}\n"
        f"Total: {inv.currency} ${inv.total_usd:.2f}\n"
        f"Status: {inv.status.upper()}\n"
    )
    return PlainTextResponse(
        content=text,
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.txt"'},
    )


# ---------------------------------------------------------------------------
# Payment Webhook Verification (/api/v1/webhooks/payments/{provider})
# ---------------------------------------------------------------------------
@payment_webhook_router.post("/{provider}")
async def receive_payment_webhook(
    provider: str,
    request: Request,
    x_payment_signature: str = Header(default="", alias="X-Payment-Signature"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    try:
        return verify_payment_webhook(db, provider.lower(), raw_body, payload, x_payment_signature)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Platform Super Admin SaaS Console Endpoints
# ---------------------------------------------------------------------------
@admin_billing_router.get("/subscriptions")
def super_admin_subscriptions(
    db: Session = Depends(get_db),
    _admin: User = Depends(_require_super_admin),
):
    rows = db.query(OrganizationSubscription).order_by(OrganizationSubscription.id.desc()).all()
    return {
        "subscriptions": [
            {
                "id": s.id,
                "organization_id": s.organization_id,
                "plan_slug": s.plan_slug,
                "status": s.status,
                "billing_cycle": s.billing_cycle,
                "mode": s.mode,
            }
            for s in rows
        ]
    }


@admin_billing_router.get("/revenue")
def super_admin_revenue(
    db: Session = Depends(get_db),
    _admin: User = Depends(_require_super_admin),
):
    payments = db.query(PaymentRecord).all()
    succeeded = [p for p in payments if p.status == "succeeded"]
    failed = [p for p in payments if p.status == "failed"]
    return {
        "sandbox_mode": True,
        "total_collected_usd": round(sum(p.amount_usd for p in succeeded), 2),
        "successful_payments": len(succeeded),
        "failed_payments": len(failed),
    }


@admin_billing_router.get("/usage")
def super_admin_usage(
    db: Session = Depends(get_db),
    _admin: User = Depends(_require_super_admin),
):
    rows = db.query(MonthlyUsageSummary).all()
    return {
        "total_records": len(rows),
        "total_provider_cost_usd": round(sum(r.total_provider_cost_usd for r in rows), 6),
        "total_commercial_charge_usd": round(sum(r.total_commercial_charge_usd for r in rows), 6),
    }
