"""Durable private photo processing and cleanup tasks."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.config import Settings
from scale_model_collection.models import BackgroundJob, JobStatus
from scale_model_collection.security import encrypt_job_payload


def enqueue_media_job(
    session: AsyncSession,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, str],
    run_after: datetime,
    settings: Settings,
) -> None:
    job_id = uuid4()
    encrypted = encrypt_job_payload(payload, job_id=str(job_id), settings=settings)
    session.add(
        BackgroundJob(
            id=job_id,
            kind=kind,
            payload_encrypted=encrypted,
            idempotency_key=idempotency_key,
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=run_after,
        )
    )
