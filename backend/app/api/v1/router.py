from fastapi import APIRouter

from . import (
    admin,
    agents,
    analytics,
    approvals,
    assistant,
    auth,
    billing,
    customers,
    dashboard,
    enterprise,
    integrations,
    knowledge,
    notifications,
    observability,
    onboarding,
    properties,
    tickets,
    webhooks,
    workflows,
)

api_v1_router = APIRouter()

for sub_router in [
    auth.router,
    dashboard.router,
    customers.router,
    properties.router,
    tickets.router,
    knowledge.router,
    approvals.router,
    agents.router,
    workflows.router,
    workflows.executions_router,
    integrations.router,
    integrations.executions_router,
    webhooks.router,
    analytics.router,
    observability.router,
    onboarding.router,
    notifications.router,
    admin.router,
    enterprise.router,
    billing.router,
    billing.admin_billing_router,
    billing.payment_webhook_router,
]:
    api_v1_router.include_router(sub_router)

# Mount AI RAG Assistant under both /api/v1/ai (Phase 4 canonical) and /api/v1/assistant (backwards-compatible alias)
api_v1_router.include_router(assistant.router, prefix="/ai")
api_v1_router.include_router(assistant.router, prefix="/assistant")
