"""Exact-generation helpers for recoverable CollectionItem removal."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.config import Settings
from scale_model_collection.models import BackgroundJob, CollectionItem, JobStatus, LifecycleStatus
from scale_model_collection.security import encrypt_job_payload

DeletionPurpose = Literal["mistaken_entry", "terminal_archive"]

RECOVERY_PERIOD = timedelta(days=30)


def deletion_purpose(item: CollectionItem) -> DeletionPurpose | None:
    """Classify a coherent current tombstone without inventing legacy history."""

    if item.deleted_at is None or item.purge_after is None:
        return None
    if item.lifecycle_status == LifecycleStatus.OWNED and item.archived_at is None:
        return "mistaken_entry"
    if item.lifecycle_status != LifecycleStatus.OWNED and item.archived_at is not None:
        return "terminal_archive"
    return None


def purge_intent_key(
    item_id: UUID,
    *,
    generation_id: UUID | None = None,
    legacy_deleted_at: datetime | None = None,
) -> str:
    """Return the stable intent key for a new or pre-R4B deletion generation."""

    if generation_id is not None:
        return f"collection_item:{item_id}:generation:{generation_id}"
    if legacy_deleted_at is None:
        raise ValueError("a deletion generation or legacy timestamp is required")
    return f"collection_item:{item_id}:{legacy_deleted_at.isoformat()}"


def enqueue_collection_item_purge(
    session: AsyncSession,
    *,
    settings: Settings,
    item_id: UUID,
    owner_user_id: UUID,
    generation_id: UUID,
    purpose: DeletionPurpose,
    deleted_at: datetime,
    purge_after: datetime,
) -> BackgroundJob:
    """Add the one encrypted purge job belonging to an exact deletion generation."""

    job_id = uuid4()
    encrypted_payload = encrypt_job_payload(
        {
            "item_id": str(item_id),
            "owner_user_id": str(owner_user_id),
            "deletion_generation_id": str(generation_id),
            "purpose": purpose,
            "deleted_at": deleted_at.isoformat(),
        },
        job_id=str(job_id),
        settings=settings,
    )
    job = BackgroundJob(
        id=job_id,
        kind="purge_collection_item",
        payload_encrypted=encrypted_payload,
        idempotency_key=purge_intent_key(item_id, generation_id=generation_id),
        status=JobStatus.QUEUED,
        attempts=0,
        max_attempts=settings.worker_max_attempts,
        run_after=purge_after,
    )
    session.add(job)
    return job
