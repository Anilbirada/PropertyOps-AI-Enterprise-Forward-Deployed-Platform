"""phase12_saas_billing

Revision ID: f8b2d4e6a130
Revises: e7a1c3f5b920
Create Date: 2027-01-01 12:38:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "f8b2d4e6a130"
down_revision = "e7a1c3f5b920"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "subscription_plans" not in existing:
        op.create_table(
            "subscription_plans",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("slug", sa.String(60), nullable=False, unique=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("monthly_price_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("annual_price_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("is_custom", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "plan_entitlements" not in existing:
        op.create_table(
            "plan_entitlements",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("subscription_plans.id", ondelete="CASCADE"), nullable=False),
            sa.Column("entitlement_key", sa.String(80), nullable=False),
            sa.Column("limit_value", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("feature_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("plan_id", "entitlement_key", name="uq_plan_entitlement_key"),
        )

    if "organization_subscriptions" not in existing:
        op.create_table(
            "organization_subscriptions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("plan_slug", sa.String(60), nullable=False),
            sa.Column("billing_cycle", sa.String(20), nullable=False, server_default="monthly"),
            sa.Column("status", sa.String(30), nullable=False, server_default="trial"),
            sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
            sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
            sa.Column("grace_period_ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("provider", sa.String(40), nullable=False, server_default="stripe_sandbox"),
            sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "subscription_history" not in existing:
        op.create_table(
            "subscription_history",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subscription_id", sa.Integer(), sa.ForeignKey("organization_subscriptions.id", ondelete="CASCADE"), nullable=False),
            sa.Column("from_plan", sa.String(60), nullable=False, server_default=""),
            sa.Column("to_plan", sa.String(60), nullable=False, server_default=""),
            sa.Column("from_status", sa.String(30), nullable=False, server_default=""),
            sa.Column("to_status", sa.String(30), nullable=False, server_default=""),
            sa.Column("actor", sa.String(150), nullable=False, server_default="System"),
            sa.Column("reason", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "billing_accounts" not in existing:
        op.create_table(
            "billing_accounts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("legal_name", sa.String(200), nullable=False, server_default=""),
            sa.Column("billing_email", sa.String(200), nullable=False, server_default=""),
            sa.Column("tax_id", sa.String(80), nullable=False, server_default=""),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("address", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "payment_records" not in existing:
        op.create_table(
            "payment_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subscription_id", sa.Integer(), sa.ForeignKey("organization_subscriptions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("provider", sa.String(40), nullable=False, server_default="stripe"),
            sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"),
            sa.Column("provider_tx_id", sa.String(150), nullable=False, unique=True),
            sa.Column("idempotency_key", sa.String(120), nullable=False),
            sa.Column("amount_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("status", sa.String(30), nullable=False, server_default="succeeded"),
            sa.Column("refund_status", sa.String(30), nullable=False, server_default="none"),
            sa.Column("failure_reason", sa.Text(), nullable=False, server_default=""),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_payment_org_idemp"),
        )

    if "invoice_records" not in existing:
        op.create_table(
            "invoice_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payment_records.id", ondelete="SET NULL"), nullable=True),
            sa.Column("invoice_number", sa.String(80), nullable=False, unique=True),
            sa.Column("plan_slug", sa.String(60), nullable=False),
            sa.Column("subtotal_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("tax_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("total_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("status", sa.String(30), nullable=False, server_default="paid"),
            sa.Column("mode", sa.String(20), nullable=False, server_default="sandbox"),
            sa.Column("line_items_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "usage_events" not in existing:
        op.create_table(
            "usage_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("event_id", sa.String(120), nullable=False),
            sa.Column("metric_name", sa.String(80), nullable=False),
            sa.Column("quantity", sa.Float(), nullable=False, server_default="1"),
            sa.Column("period_month", sa.String(7), nullable=False),
            sa.Column("source_ref", sa.String(120), nullable=False, server_default=""),
            sa.Column("estimated_provider_cost_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("commercial_charge_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "event_id", name="uq_usage_event_org_id"),
        )

    if "monthly_usage_summaries" not in existing:
        op.create_table(
            "monthly_usage_summaries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("period_month", sa.String(7), nullable=False),
            sa.Column("metric_name", sa.String(80), nullable=False),
            sa.Column("total_quantity", sa.Float(), nullable=False, server_default="0"),
            sa.Column("total_provider_cost_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("total_commercial_charge_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("organization_id", "period_month", "metric_name", name="uq_monthly_usage_org_month_metric"),
        )

    if "payment_webhook_events" not in existing:
        op.create_table(
            "payment_webhook_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("provider", sa.String(40), nullable=False),
            sa.Column("event_id", sa.String(150), nullable=False),
            sa.Column("event_type", sa.String(100), nullable=False),
            sa.Column("signature_valid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("payload_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="processed"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("provider", "event_id", name="uq_pay_webhook_provider_evt"),
        )

    if bind.dialect.name == "postgresql":
        for tbl in (
            "organization_subscriptions",
            "subscription_history",
            "billing_accounts",
            "payment_records",
            "invoice_records",
            "usage_events",
            "monthly_usage_summaries",
            "payment_webhook_events",
        ):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"CREATE POLICY {tbl}_tenant_isolation ON {tbl} "
                f"USING (organization_id::text = current_setting('app.current_org_id', true));"
            )


def downgrade() -> None:
    for tbl in (
        "payment_webhook_events",
        "monthly_usage_summaries",
        "usage_events",
        "invoice_records",
        "payment_records",
        "billing_accounts",
        "subscription_history",
        "organization_subscriptions",
        "plan_entitlements",
        "subscription_plans",
    ):
        op.drop_table(tbl)
