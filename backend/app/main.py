"""EcoTrace FastAPI application entrypoint."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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

logger = logging.getLogger("ecotrace.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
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

    # Mount local uploads strictly in local mode (in production use Supabase Storage)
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

    @app.get("/")
    def root():
        return {"service": settings.app_name, "docs": "/docs", "health": f"{prefix}/health"}

    return app


app = create_app()
