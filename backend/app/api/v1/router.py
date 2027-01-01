from fastapi import APIRouter

from . import (
    admin,
    agents,
    analytics,
    approvals,
    assistant,
    auth,
    customers,
    dashboard,
    integrations,
    knowledge,
    notifications,
    properties,
    tickets,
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
    assistant.router,
    workflows.router,
    integrations.router,
    analytics.router,
    notifications.router,
    admin.router,
]:
    api_v1_router.include_router(sub_router)
