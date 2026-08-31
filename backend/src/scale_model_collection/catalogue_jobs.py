"""Durable queue intents for internal Catalogue ingestion operations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.config import Settings
from scale_model_collection.models import BackgroundJob, JobStatus
from scale_model_collection.security import encrypt_job_payload, utcnow


def _enqueue(
    session: AsyncSession,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, str],
    settings: Settings,
    run_after: datetime | None = None,
) -> BackgroundJob:
    job_id = uuid4()
    job = BackgroundJob(
        id=job_id,
        kind=kind,
        payload_encrypted=encrypt_job_payload(payload, job_id=str(job_id), settings=settings),
        idempotency_key=idempotency_key,
        status=JobStatus.QUEUED,
        attempts=0,
        max_attempts=settings.worker_max_attempts,
        run_after=run_after or utcnow(),
    )
    session.add(job)
    return job


def enqueue_catalogue_ingestion(
    session: AsyncSession, *, batch_id: UUID, settings: Settings
) -> BackgroundJob:
    return _enqueue(
        session,
        kind="catalogue_ingest_batch",
        idempotency_key=f"catalogue-ingest:{batch_id}",
        payload={"batch_id": str(batch_id)},
        settings=settings,
    )


def enqueue_catalogue_apply(
    session: AsyncSession,
    *,
    record_id: UUID,
    candidate_hash: bytes,
    operator_ref: str,
    settings: Settings,
) -> BackgroundJob:
    digest = candidate_hash.hex()
    return _enqueue(
        session,
        kind="catalogue_apply_record",
        idempotency_key=f"catalogue-apply:{record_id}:{digest}",
        payload={
            "record_id": str(record_id),
            "candidate_hash": digest,
            "operator_ref": operator_ref,
        },
        settings=settings,
    )
