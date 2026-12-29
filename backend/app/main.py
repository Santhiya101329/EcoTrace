"""EcoTrace FastAPI application entrypoint."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    admin,
    ai,
    auth,
    bulk,
    collector,
    complaints,
    health,
    impact,
    pickups,
    recycler,
    safety,
    verification,
)
import logging

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.services.job_queue import drain_queue

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("ecotrace.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.app_env.lower() == "production":
        if settings.jwt_secret_key.startswith("dev-only-"):
            logger.critical("SECURITY WARNING: Default development JWT_SECRET_KEY is active in production mode!")
        if not (settings.supabase_url or "").strip():
            logger.warning("CONFIGURATION WARNING: SUPABASE_URL is empty; Supabase Auth/Storage will fail.")
        if not (settings.supabase_service_role_key or "").strip():
            logger.warning("CONFIGURATION WARNING: SUPABASE_SERVICE_ROLE_KEY is empty; private Storage uploads will fail.")
        bootstrap_len = len(auth.normalize_bootstrap_token(settings.admin_bootstrap_token))
        if bootstrap_len == 0:
            logger.info("ADMIN_BOOTSTRAP_TOKEN: unconfigured (POST /api/auth/bootstrap-admin disabled).")
        elif bootstrap_len < 24:
            logger.warning(
                "CONFIGURATION WARNING: ADMIN_BOOTSTRAP_TOKEN length is %d (< 24); bootstrap endpoint remains disabled.",
                bootstrap_len,
            )
        else:
            logger.info("ADMIN_BOOTSTRAP_TOKEN: configured and enabled (length=%d).", bootstrap_len)
    init_db()
    try:
        from sqlalchemy import inspect
        from app.core.database import engine

        cols = {c["name"] for c in inspect(engine).get_columns("users")}
        if "city" not in cols:
            logger.critical(
                "SCHEMA WARNING: Column 'users.city' is missing. Apply database/migrations/004_add_user_city.sql."
            )
    except Exception as exc:
        logger.warning("Startup schema inspection skipped: %s", exc)
    Path(settings.local_upload_dir).mkdir(parents=True, exist_ok=True)
    # Free-tier resilience: resume any jobs left queued while the service was asleep
    try:
        db = SessionLocal()
        try:
            processed = drain_queue(db, max_jobs=50)
            if processed:
                logger.info("Startup queue drain processed %d pending job(s).", processed)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Startup queue drain skipped: %s", exc)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Smart E-Waste Collection, Verification, and Tracking Platform API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Mount local uploads strictly in non-production mode (in production use private Supabase Storage signed URLs)
    if settings.app_env.lower() != "production":
        upload_path = Path(settings.local_upload_dir)
        upload_path.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

    prefix = settings.api_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(pickups.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(collector.router, prefix=prefix)
    app.include_router(verification.router, prefix=prefix)
    app.include_router(recycler.router, prefix=prefix)
    app.include_router(complaints.router, prefix=prefix)
    app.include_router(safety.router, prefix=prefix)
    app.include_router(bulk.router, prefix=prefix)
    app.include_router(impact.router, prefix=prefix)
    app.include_router(ai.router, prefix=prefix)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal server error occurred."},
        )

    @app.get("/")
    def root():
        return {"service": settings.app_name, "docs": "/docs", "health": f"{prefix}/health"}

    return app


app = create_app()
