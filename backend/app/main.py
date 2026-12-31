from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import (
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
    maintenance,
    properties,
    workflows,
)
from .seed import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.SEED_DEV_DATA:
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "dev_seed_enabled": settings.SEED_DEV_DATA,
    }


for r in [
    auth.router,
    dashboard.router,
    customers.router,
    properties.router,
    maintenance.router,
    knowledge.router,
    assistant.router,
    agents.router,
    workflows.router,
    approvals.router,
    integrations.router,
    analytics.router,
    admin.router,
]:
    app.include_router(r, prefix=settings.API_PREFIX)
