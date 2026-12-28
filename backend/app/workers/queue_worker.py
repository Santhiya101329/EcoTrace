"""Standalone database-backed background worker process.
Run with: python -m app.workers.queue_worker
Safely resumes queued jobs after worker restarts on free-tier hosting.
"""
import logging
import time

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.services.job_queue import claim_next_job, execute_job

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ecotrace.worker")


def run_worker_loop() -> None:
    init_db()
    logger.info("EcoTrace background queue worker started.")
    while True:
        db = SessionLocal()
        try:
            job = claim_next_job(db)
            if job:
                logger.info("Claimed job %s (%s) attempt=%s", job.id, job.job_type, job.attempts)
                outcome = execute_job(db, job)
                logger.info("Finished job %s -> %s", job.id, outcome)
                continue
        except Exception as exc:
            logger.exception("Worker loop error: %s", exc)
        finally:
            db.close()

        time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    run_worker_loop()
