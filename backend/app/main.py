from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .api.v1.router import api_v1_router
from .core.config import get_settings
from .database.base import Base
from .database.seed import ensure_rbac_catalog, seed_dev_data
from .database.session import SessionLocal, engine
from .middleware.security import RateLimitMiddleware, SecurityHeadersMiddleware
from .services.observability.langfuse_bridge import langfuse_status
from .services.observability.metrics import TelemetryMiddleware, metrics_registry
import app.models  # noqa: F401

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_rbac_catalog(db)
        if settings.SEED_DEV_DATA:
            seed_dev_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(TelemetryMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)},
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    messages = [f"{'.'.join(str(loc) for loc in e.get('loc', []))}: {e.get('msg')}" for e in exc.errors()]
    return JSONResponse(
        status_code=422,
        content={
            "detail": "; ".join(messages),
            "error": {"code": "VALIDATION_ERROR", "message": "; ".join(messages), "fields": exc.errors()},
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(_request: Request, _exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={
            "detail": "Database constraint violation (duplicate or invalid reference).",
            "error": {"code": "CONFLICT", "message": "Database constraint violation."},
        },
    )


@app.get("/api/v1/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "dev_seed_enabled": settings.SEED_DEV_DATA,
    }


@app.get("/api/v1/health/live", tags=["Health"])
def liveness_probe():
    return {"status": "alive", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/api/v1/health/ready", tags=["Health"])
def readiness_probe():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "unreachable"})
    return {"status": "ready", "database": "connected", "dialect": engine.dialect.name}


@app.get("/api/v1/health/dependencies", tags=["Health"])
def dependency_health_check():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": {"healthy": db_ok, "dialect": engine.dialect.name},
        "observability": langfuse_status(),
        "metrics_endpoint": "/metrics",
    }


@app.get("/metrics", tags=["Observability"], response_class=PlainTextResponse)
def prometheus_metrics():
    return PlainTextResponse(metrics_registry.to_prometheus_text(), media_type="text/plain; version=0.0.4")


app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
