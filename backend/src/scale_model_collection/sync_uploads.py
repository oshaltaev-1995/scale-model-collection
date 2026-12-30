"""Private photo uploads staged before the device commits a shelf change."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.media_processing import DERIVATIVE_SPECS
from scale_model_collection.models import BackgroundJob, JobStatus

EXPIRY_JOB = "expire_sync_upload"


def prefix(owner: UUID) -> str:
    return f"sync-photo:{owner}:"


def original(owner: UUID, media: UUID) -> str:
    return f"originals/{owner}/{media}/original"


def derivative(owner: UUID, media: UUID, kind: str) -> str:
    return f"derivatives/{owner}/{media}/v1/{kind}.webp"


def upload_keys(owner: UUID, media: UUID) -> set[str]:
    return {original(owner, media), *(derivative(owner, media, kind) for kind in DERIVATIVE_SPECS)}


async def unclaimed_keys(session: AsyncSession, owner: UUID) -> set[str]:
    # Account erasure clears encrypted job payloads before collecting objects.
    # The server-generated intent key survives cancellation for the inventory.
    intents = await session.scalars(
        select(BackgroundJob.idempotency_key).where(
            BackgroundJob.kind == EXPIRY_JOB,
            BackgroundJob.status != JobStatus.SUCCEEDED,
            BackgroundJob.idempotency_key.startswith(prefix(owner)),
        )
    )
    keys: set[str] = set()
    for intent in intents:
        keys.update(upload_keys(owner, UUID(intent.removeprefix(prefix(owner)))))
    return keys
