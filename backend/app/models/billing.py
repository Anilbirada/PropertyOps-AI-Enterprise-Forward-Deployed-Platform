"""
Phase 12 Normalized SaaS Subscription, Billing, Metering, Invoice & Payment Webhook Models.
Never stores raw card details. Provider secrets remain outside the database.
"""
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from ..database.base import Base, TimestampMixin


class SubscriptionPlan(Base, TimestampMixin):
    __tablename__ = "subscription_plans"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(60), unique=True, nullable=False, index=True)  # starter, professional, business, enterprise
    name = Column(String(120), nullable=False)
    description = Column(Text, default="", nullable=False)
    monthly_price_usd = Column(Float, default=0.0, nullable=False)
    annual_price_usd = Column(Float, default=0.0, nullable=False)
    currency = Column(String(10), default="USD", nullable=False)
    is_custom = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    display_order = Column(Integer, default=1, nullable=False)


class PlanEntitlement(Base, TimestampMixin):
    __tablename__ = "plan_entitlements"
    __table_args__ = (
        UniqueConstraint("plan_id", "entitlement_key", name="uq_plan_entitlement_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("subscription_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    entitlement_key = Column(String(80), nullable=False)
    limit_value = Column(Integer, default=0, nullable=False)  # -1 means unlimited
    feature_enabled = Column(Boolean, default=True, nullable=False)


class OrganizationSubscription(Base, TimestampMixin):
    __tablename__ = "organization_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    plan_id = Column(Integer, ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False)
    plan_slug = Column(String(60), nullable=False)
    billing_cycle = Column(String(20), default="monthly", nullable=False)  # monthly, annual
    status = Column(String(30), default="trial", nullable=False)  # trial, active, past_due, suspended, cancelled, expired
    trial_ends_at = Column(DateTime(timezone=True), nullable=True)
    current_period_start = Column(DateTime(timezone=True), nullable=True)
    current_period_end = Column(DateTime(timezone=True), nullable=True)
    grace_period_ends_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    provider = Column(String(40), default="stripe_sandbox", nullable=False)
    mode = Column(String(20), default="sandbox", nullable=False)  # sandbox, live


class SubscriptionHistory(Base, TimestampMixin):
    __tablename__ = "subscription_history"
    __table_args__ = (
        Index("ix_sub_hist_org_created", "organization_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id = Column(Integer, ForeignKey("organization_subscriptions.id", ondelete="CASCADE"), nullable=False)
    from_plan = Column(String(60), default="", nullable=False)
    to_plan = Column(String(60), default="", nullable=False)
    from_status = Column(String(30), default="", nullable=False)
    to_status = Column(String(30), default="", nullable=False)
    actor = Column(String(150), default="System", nullable=False)
    reason = Column(Text, default="", nullable=False)


class BillingAccount(Base, TimestampMixin):
    __tablename__ = "billing_accounts"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    legal_name = Column(String(200), default="", nullable=False)
    billing_email = Column(String(200), default="", nullable=False)
    tax_id = Column(String(80), default="", nullable=False)
    currency = Column(String(10), default="USD", nullable=False)
    address = Column(Text, default="", nullable=False)


class PaymentRecord(Base, TimestampMixin):
    __tablename__ = "payment_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_payment_org_idemp"),
        UniqueConstraint("provider_tx_id", name="uq_payment_provider_tx"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id = Column(Integer, ForeignKey("organization_subscriptions.id", ondelete="SET NULL"), nullable=True)
    provider = Column(String(40), default="stripe", nullable=False)
    mode = Column(String(20), default="sandbox", nullable=False)  # sandbox, live
    provider_tx_id = Column(String(150), nullable=False)
    idempotency_key = Column(String(120), nullable=False)
    amount_usd = Column(Float, default=0.0, nullable=False)
    currency = Column(String(10), default="USD", nullable=False)
    status = Column(String(30), default="succeeded", nullable=False)  # pending, succeeded, failed, refunded
    refund_status = Column(String(30), default="none", nullable=False)
    failure_reason = Column(Text, default="", nullable=False)
    metadata_json = Column(JSON, default=dict, nullable=False)


class InvoiceRecord(Base, TimestampMixin):
    __tablename__ = "invoice_records"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_id = Column(Integer, ForeignKey("payment_records.id", ondelete="SET NULL"), nullable=True)
    invoice_number = Column(String(80), unique=True, nullable=False, index=True)
    plan_slug = Column(String(60), nullable=False)
    subtotal_usd = Column(Float, default=0.0, nullable=False)
    tax_usd = Column(Float, default=0.0, nullable=False)
    total_usd = Column(Float, default=0.0, nullable=False)
    currency = Column(String(10), default="USD", nullable=False)
    status = Column(String(30), default="paid", nullable=False)  # paid, open, void, refunded
    mode = Column(String(20), default="sandbox", nullable=False)
    line_items_json = Column(JSON, default=list, nullable=False)


class UsageEvent(Base, TimestampMixin):
    __tablename__ = "usage_events"
    __table_args__ = (
        UniqueConstraint("organization_id", "event_id", name="uq_usage_event_org_id"),
        Index("ix_usage_events_org_metric", "organization_id", "metric_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True)
    event_id = Column(String(120), nullable=False)
    metric_name = Column(String(80), nullable=False)  # llm_input_tokens, llm_output_tokens, rag_query, workflow_exec, api_call
    quantity = Column(Float, default=1.0, nullable=False)
    period_month = Column(String(7), nullable=False)  # YYYY-MM
    source_ref = Column(String(120), default="", nullable=False)
    estimated_provider_cost_usd = Column(Float, default=0.0, nullable=False)
    commercial_charge_usd = Column(Float, default=0.0, nullable=False)


class MonthlyUsageSummary(Base, TimestampMixin):
    __tablename__ = "monthly_usage_summaries"
    __table_args__ = (
        UniqueConstraint("organization_id", "period_month", "metric_name", name="uq_monthly_usage_org_month_metric"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    period_month = Column(String(7), nullable=False)
    metric_name = Column(String(80), nullable=False)
    total_quantity = Column(Float, default=0.0, nullable=False)
    total_provider_cost_usd = Column(Float, default=0.0, nullable=False)
    total_commercial_charge_usd = Column(Float, default=0.0, nullable=False)


class PaymentWebhookEvent(Base, TimestampMixin):
    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_pay_webhook_provider_evt"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    provider = Column(String(40), nullable=False)
    event_id = Column(String(150), nullable=False)
    event_type = Column(String(100), nullable=False)
    signature_valid = Column(Boolean, default=False, nullable=False)
    payload_json = Column(JSON, default=dict, nullable=False)
    status = Column(String(30), default="processed", nullable=False)
