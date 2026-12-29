"""Persistent PostgreSQL/SQLite-backed Job Queue with idempotent claiming & retries."""
import socket
import json
from uuid import UUID
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.entities import BackgroundJob, PickupRequest
from app.repositories.audit_repo import record_status_change
from app.services.assignment_engine import auto_assign_collector
from app.services.validation_engine import validate_pickup_request
from app.utils.json_safe import make_json_safe

WORKER_ID = f"worker-{socket.gethostname()}"


def enqueue_job(
    db: Session,
    *,
    job_type: str,
    idempotency_key: str,
    payload: Dict[str, Any],
    max_attempts: int = 3,
) -> BackgroundJob:
    """Idempotently inserts a job; returns existing job if idempotency_key already exists."""
    existing = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.idempotency_key == idempotency_key)
        .first()
    )
    if existing:
        return existing

    job = BackgroundJob(
        job_type=job_type,
        idempotency_key=idempotency_key,
        payload_json=make_json_safe(payload),
        status="queued",
        max_attempts=max_attempts,
        run_after=datetime.now(timezone.utc),
    )
    db.add(job)
    try:
        db.commit()
        db.refresh(job)
        return job
    except IntegrityError:
        db.rollback()
        return (
            db.query(BackgroundJob)
            .filter(BackgroundJob.idempotency_key == idempotency_key)
            .first()
        )


def claim_next_job(db: Session, worker_id: str = WORKER_ID) -> Optional[BackgroundJob]:
    """Safely claims one queued job using conditional update to prevent duplicate execution."""
    now = datetime.now(timezone.utc)
    candidate = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.status == "queued", BackgroundJob.run_after <= now)
        .order_by(BackgroundJob.created_at.asc())
        .first()
    )
    if not candidate:
        return None

    updated = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == candidate.id, BackgroundJob.status == "queued")
        .update(
            {
                "status": "processing",
                "locked_by": worker_id,
                "locked_at": now,
                "attempts": BackgroundJob.attempts + 1,
            }
        )
    )
    db.commit()
    if updated == 0:
        return None
    db.refresh(candidate)
    return candidate


def execute_job(db: Session, job: BackgroundJob) -> Dict[str, Any]:
    """Processes one claimed job and handles retries or dead-letter failure tracking."""
    try:
        payload = job.payload_json or {}
        if job.job_type == "validate_and_assign_pickup":
            pickup_id = payload.get("pickup_request_id")
            pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
            if not pickup:
                raise ValueError(f"PickupRequest '{pickup_id}' not found.")

            # Idempotency: skip if already progressed beyond pending/approved
            if pickup.status in ("assigned", "on_the_way", "collected", "received", "processed", "cancelled"):
                result = {"status": "skipped_already_processed", "pickup_status": pickup.status}
            else:
                outcome, val_record = validate_pickup_request(
                    db,
                    pickup,
                    image_predicted_label=payload.get("image_predicted_label"),
                    image_confidence=payload.get("image_confidence"),
                )
                old_status = pickup.status
                pickup.validation_status = outcome
                pickup.validation_notes = val_record.summary

                if outcome == "valid":
                    pickup.status = "approved"
                    for item in pickup.items:
                        item.passport_status = "approved"
                    record_status_change(
                        db,
                        pickup_request_id=pickup.id,
                        from_status=old_status,
                        to_status="approved",
                        actor_role="system",
                        reason=val_record.summary,
                    )
                    db.commit()
                    assignment = auto_assign_collector(db, pickup, actor_role="system")
                    result = {
                        "validation_outcome": outcome,
                        "assigned": assignment is not None,
                        "pickup_status": pickup.status,
                    }
                elif outcome == "needs_review":
                    pickup.status = "needs_review"
                    for item in pickup.items:
                        item.passport_status = "needs_review"
                    record_status_change(
                        db,
                        pickup_request_id=pickup.id,
                        from_status=old_status,
                        to_status="needs_review",
                        actor_role="system",
                        reason=val_record.summary,
                    )
                    db.commit()
                    result = {"validation_outcome": outcome, "pickup_status": pickup.status}
                else:
                    pickup.status = "rejected"
                    for item in pickup.items:
                        item.passport_status = "rejected"
                    record_status_change(
                        db,
                        pickup_request_id=pickup.id,
                        from_status=old_status,
                        to_status="rejected",
                        actor_role="system",
                        reason=val_record.summary,
                    )
                    db.commit()
                    result = {"validation_outcome": outcome, "pickup_status": pickup.status}

        elif job.job_type == "assign_collector":
            pickup = db.query(PickupRequest).filter(PickupRequest.id == payload.get("pickup_request_id")).first()
            if not pickup:
                raise ValueError("Pickup request not found for assignment.")
            excluded = set(payload.get("exclude_collector_ids", []))
            assignment = auto_assign_collector(db, pickup, exclude_collector_ids=excluded, actor_role="system")
            result = {"assigned": assignment is not None, "pickup_status": pickup.status}
        else:
            raise ValueError(f"Unknown job_type: {job.job_type}")

        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.last_error = None
        db.commit()
        return result

    except Exception as exc:
        db.rollback()
        job_row = db.query(BackgroundJob).filter(BackgroundJob.id == job.id).first()
        if job_row:
            job_row.last_error = str(exc)[:500]
            if job_row.attempts >= job_row.max_attempts:
                job_row.status = "failed"
            else:
                backoff_seconds = 10 * (2 ** max(0, job_row.attempts - 1))
                job_row.status = "queued"
                job_row.run_after = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
            db.commit()
        return {"error": str(exc)}


def drain_queue(db: Session, max_jobs: int = 50) -> int:
    processed = 0
    while processed < max_jobs:
        job = claim_next_job(db)
        if not job:
            break
        execute_job(db, job)
        processed += 1
    return processed
