"""Durable, bounded orchestration for independently checked Catalogue publications."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.auth import audit
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    item_publication_readiness,
    publish_item,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    User,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError

BATCH_PUBLICATION_JOB_KIND = "catalogue_media_batch_publication"
BATCH_PUBLICATION_SCHEMA_VERSION = "catalogue-media-batch-publication-v1"


@dataclass(frozen=True, slots=True)
class BatchPublicationRequestItem:
    item_id: UUID
    expected_publication_fingerprint: bytes


@dataclass(frozen=True, slots=True)
class _PreparedItem:
    row_id: UUID
    item_id: UUID
    canonical_media_id: UUID
    derivative_id: UUID
    derivative_key: str
    derivative_size: int


def batch_publication_request_fingerprint(
    items: Sequence[BatchPublicationRequestItem],
) -> bytes:
    """Bind idempotency to the exact ordered item/fingerprint authorization."""

    document = {
        "items": [
            {
                "expected_publication_fingerprint": (item.expected_publication_fingerprint.hex()),
                "item_id": str(item.item_id),
            }
            for item in items
        ],
        "schema": BATCH_PUBLICATION_SCHEMA_VERSION,
    }
    return hashlib.sha256(
        json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


async def _assert_owner_current(
    session: AsyncSession, batch: CatalogueMediaBatchPublication
) -> None:
    owner = await session.get(User, batch.owner_user_id)
    if (
        owner is None
        or owner.status != "active"
        or owner.deleted_at is not None
        or not owner.is_owner_admin
    ):
        raise RuntimeError("CATALOGUE_BATCH_OWNER_AUTHORITY_REVOKED")


def _complete_item(
    row: CatalogueMediaBatchPublicationItem,
    *,
    result: str,
    outcome_code: str,
    blockers: Sequence[str] = (),
) -> None:
    now = utcnow()
    row.execution_state = "completed"
    row.result = result
    row.outcome_code = outcome_code[:100]
    row.blockers_json = list(blockers)
    row.completed_at = now


async def _lock_batch_item(
    session: AsyncSession, row_id: UUID
) -> CatalogueMediaBatchPublicationItem:
    row = await session.scalar(
        select(CatalogueMediaBatchPublicationItem)
        .where(CatalogueMediaBatchPublicationItem.id == row_id)
        .with_for_update()
    )
    if row is None:
        raise RuntimeError("CATALOGUE_BATCH_ITEM_UNKNOWN")
    return row


async def _selected_detail_derivative(
    session: AsyncSession, *, canonical_media_id: UUID
) -> CatalogueMediaDerivative | None:
    return cast(
        CatalogueMediaDerivative | None,
        await session.scalar(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == canonical_media_id,
                CatalogueMediaDerivative.kind == "detail",
            )
        ),
    )


async def _prepare_item(
    sessions: async_sessionmaker[AsyncSession], row_id: UUID
) -> _PreparedItem | None:
    """Lock and recheck one exact authorization before any publication mutation."""

    async with sessions.begin() as session:
        row = await _lock_batch_item(session, row_id)
        if row.execution_state == "completed":
            return None
        if row.execution_state == "verifying":
            if row.catalogue_media_id is None or row.public_derivative_id is None:
                _complete_item(
                    row,
                    result="failed",
                    outcome_code="CATALOGUE_BATCH_RECOVERY_EVIDENCE_MISSING",
                )
                return None
            derivative = await session.get(CatalogueMediaDerivative, row.public_derivative_id)
            if derivative is None:
                _complete_item(
                    row,
                    result="failed",
                    outcome_code="CATALOGUE_BATCH_DERIVATIVE_MISSING",
                )
                return None
            return _PreparedItem(
                row_id=row.id,
                item_id=row.catalogue_item_id,
                canonical_media_id=row.catalogue_media_id,
                derivative_id=derivative.id,
                derivative_key=derivative.storage_key,
                derivative_size=derivative.byte_size,
            )

        batch = await session.scalar(
            select(CatalogueMediaBatchPublication)
            .where(CatalogueMediaBatchPublication.id == row.batch_id)
            .with_for_update()
        )
        if batch is None:
            raise RuntimeError("CATALOGUE_BATCH_UNKNOWN")
        await _assert_owner_current(session, batch)
        now = utcnow()
        if batch.status == "queued":
            batch.status = "running"
            batch.started_at = now
        row.execution_state = "running"
        row.attempt_count += 1
        row.started_at = row.started_at or now

        try:
            readiness = await item_publication_readiness(
                session, row.catalogue_item_id, lock_for_publication=True
            )
        except CatalogueIllustrationReviewError:
            _complete_item(
                row,
                result="stale",
                outcome_code="CATALOGUE_BATCH_ITEM_UNKNOWN",
            )
            return None
        if readiness.publication_fingerprint != row.expected_publication_fingerprint:
            _complete_item(
                row,
                result="stale",
                outcome_code="CATALOGUE_BATCH_ITEM_STALE",
            )
            return None
        if not readiness.ready or readiness.selection is None:
            _complete_item(
                row,
                result="blocked",
                outcome_code="CATALOGUE_BATCH_ITEM_BLOCKED",
                blockers=readiness.blockers,
            )
            return None

        canonical_media_id = (
            readiness.selection.media.duplicate_of_id or readiness.selection.media.id
        )
        derivative = await _selected_detail_derivative(
            session, canonical_media_id=canonical_media_id
        )
        if derivative is None:
            _complete_item(
                row,
                result="blocked",
                outcome_code="CATALOGUE_BATCH_DERIVATIVE_MISSING",
                blockers=("derivatives_incomplete",),
            )
            return None
        row.catalogue_media_id = canonical_media_id
        row.public_derivative_id = derivative.id
        return _PreparedItem(
            row_id=row.id,
            item_id=row.catalogue_item_id,
            canonical_media_id=canonical_media_id,
            derivative_id=derivative.id,
            derivative_key=derivative.storage_key,
            derivative_size=derivative.byte_size,
        )


async def _storage_preflight(
    storage: ObjectStorage, settings: Settings, prepared: _PreparedItem
) -> None:
    await storage.create_read_grant(
        key=prepared.derivative_key,
        expires_seconds=settings.s3_read_grant_seconds,
    )
    metadata = await storage.head(key=prepared.derivative_key)
    if metadata.byte_size != prepared.derivative_size:
        raise RuntimeError("CATALOGUE_BATCH_DERIVATIVE_MISMATCH")


async def _publish_or_skip(
    sessions: async_sessionmaker[AsyncSession], prepared: _PreparedItem
) -> bool:
    """Persist an item checkpoint or a verified no-op plan in one item transaction."""

    async with sessions.begin() as session:
        row = await _lock_batch_item(session, prepared.row_id)
        if row.execution_state in {"completed", "verifying"}:
            return row.execution_state == "verifying"
        batch = await session.scalar(
            select(CatalogueMediaBatchPublication)
            .where(CatalogueMediaBatchPublication.id == row.batch_id)
            .with_for_update()
        )
        if batch is None:
            raise RuntimeError("CATALOGUE_BATCH_UNKNOWN")
        await _assert_owner_current(session, batch)
        try:
            readiness = await item_publication_readiness(
                session, row.catalogue_item_id, lock_for_publication=True
            )
        except CatalogueIllustrationReviewError:
            _complete_item(
                row,
                result="stale",
                outcome_code="CATALOGUE_BATCH_ITEM_UNKNOWN",
            )
            return False
        if readiness.publication_fingerprint != row.expected_publication_fingerprint:
            _complete_item(
                row,
                result="stale",
                outcome_code="CATALOGUE_BATCH_ITEM_STALE",
            )
            return False
        if not readiness.ready or readiness.selection is None:
            _complete_item(
                row,
                result="blocked",
                outcome_code="CATALOGUE_BATCH_ITEM_BLOCKED",
                blockers=readiness.blockers,
            )
            return False
        canonical_media_id = (
            readiness.selection.media.duplicate_of_id or readiness.selection.media.id
        )
        derivative = await _selected_detail_derivative(
            session, canonical_media_id=canonical_media_id
        )
        if (
            canonical_media_id != prepared.canonical_media_id
            or derivative is None
            or derivative.id != prepared.derivative_id
            or derivative.byte_size != prepared.derivative_size
        ):
            _complete_item(
                row,
                result="stale",
                outcome_code="CATALOGUE_BATCH_ITEM_STALE",
            )
            return False

        public_rows = await approved_primary_rows(
            session, [row.catalogue_item_id], derivative_kind="detail"
        )
        current = public_rows.get(row.catalogue_item_id)
        if current is not None and current[0].id == canonical_media_id:
            row.intended_result = "skipped"
            row.execution_state = "verifying"
            row.catalogue_media_id = canonical_media_id
            row.public_derivative_id = current[1].id
            return True

        previous = readiness.latest_publication
        try:
            publication = await publish_item(
                session,
                item_id=row.catalogue_item_id,
                expected_readiness_fingerprint=row.expected_publication_fingerprint,
                publisher_user_id=batch.owner_user_id,
            )
        except CatalogueIllustrationReviewError as exc:
            if exc.code == "CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE":
                _complete_item(
                    row,
                    result="stale",
                    outcome_code="CATALOGUE_BATCH_ITEM_STALE",
                )
            else:
                refreshed = await item_publication_readiness(session, row.catalogue_item_id)
                _complete_item(
                    row,
                    result="blocked",
                    outcome_code="CATALOGUE_BATCH_ITEM_BLOCKED",
                    blockers=refreshed.blockers,
                )
            return False
        row.intended_result = "success"
        row.execution_state = "verifying"
        row.catalogue_media_id = canonical_media_id
        row.publication_id = publication.id
        row.public_derivative_id = derivative.id
        if previous is None or previous.id != publication.id:
            audit(
                session,
                action="catalogue_illustration.batch_item_published",
                actor_user_id=batch.owner_user_id,
                target_user_id=None,
                resource_type="catalogue_media_item_publication",
                resource_id=publication.id,
                request_id=None,
                metadata={
                    "batch_id": str(batch.id),
                    "catalogue_item_id": str(row.catalogue_item_id),
                },
            )
        return True


async def _verify_item(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    prepared: _PreparedItem,
) -> None:
    """Verify the real public projection and object before recording terminal success."""

    async with sessions.begin() as session:
        row = await _lock_batch_item(session, prepared.row_id)
        if row.execution_state == "completed":
            return
        if row.execution_state != "verifying" or row.intended_result is None:
            raise RuntimeError("CATALOGUE_BATCH_RECOVERY_STATE_INVALID")
        await session.execute(
            select(CatalogueItem.id)
            .where(CatalogueItem.id == row.catalogue_item_id)
            .with_for_update()
        )
        projection = (
            await approved_primary_rows(session, [row.catalogue_item_id], derivative_kind="detail")
        ).get(row.catalogue_item_id)
        if (
            projection is None
            or projection[0].id != row.catalogue_media_id
            or projection[1].id != row.public_derivative_id
        ):
            _complete_item(
                row,
                result="failed",
                outcome_code="CATALOGUE_BATCH_PUBLIC_PROJECTION_MISMATCH",
            )
            return
        if row.intended_result == "success":
            latest = await session.scalar(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == row.catalogue_item_id)
                .order_by(CatalogueMediaItemPublication.event_number.desc())
                .limit(1)
            )
            if latest is None or latest.id != row.publication_id:
                _complete_item(
                    row,
                    result="failed",
                    outcome_code="CATALOGUE_BATCH_PUBLICATION_CHANGED",
                )
                return
        derivative_id = projection[1].id
        derivative_key = projection[1].storage_key
        derivative_size = projection[1].byte_size

    await storage.create_read_grant(
        key=derivative_key,
        expires_seconds=settings.s3_read_grant_seconds,
    )
    metadata = await storage.head(key=derivative_key)

    async with sessions.begin() as session:
        row = await _lock_batch_item(session, prepared.row_id)
        if row.execution_state == "completed":
            return
        await session.execute(
            select(CatalogueItem.id)
            .where(CatalogueItem.id == row.catalogue_item_id)
            .with_for_update()
        )
        projection = (
            await approved_primary_rows(session, [row.catalogue_item_id], derivative_kind="detail")
        ).get(row.catalogue_item_id)
        if (
            projection is None
            or projection[0].id != row.catalogue_media_id
            or projection[1].id != derivative_id
            or projection[1].byte_size != derivative_size
            or metadata.byte_size != derivative_size
        ):
            _complete_item(
                row,
                result="failed",
                outcome_code="CATALOGUE_BATCH_PUBLIC_VERIFICATION_FAILED",
            )
            return
        row.verified_at = utcnow()
        row.public_derivative_id = derivative_id
        _complete_item(
            row,
            result=row.intended_result or "failed",
            outcome_code=(
                "CATALOGUE_BATCH_ITEM_PUBLISHED"
                if row.intended_result == "success"
                else "CATALOGUE_BATCH_ITEM_ALREADY_PUBLIC"
            ),
        )


async def _finalize_batch(sessions: async_sessionmaker[AsyncSession], batch_id: UUID) -> bool:
    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueMediaBatchPublication)
            .where(CatalogueMediaBatchPublication.id == batch_id)
            .with_for_update()
        )
        if batch is None:
            raise RuntimeError("CATALOGUE_BATCH_UNKNOWN")
        count_rows = (
            await session.execute(
                select(
                    CatalogueMediaBatchPublicationItem.result,
                    func.count(CatalogueMediaBatchPublicationItem.id),
                )
                .where(CatalogueMediaBatchPublicationItem.batch_id == batch.id)
                .group_by(CatalogueMediaBatchPublicationItem.result)
            )
        ).all()
        counts: dict[str | None, int] = {result: count for result, count in count_rows}
        batch.success_count = int(counts.get("success", 0))
        batch.skipped_count = int(counts.get("skipped", 0))
        batch.stale_count = int(counts.get("stale", 0))
        batch.blocked_count = int(counts.get("blocked", 0))
        batch.failed_count = int(counts.get("failed", 0))
        completed = sum(
            (
                batch.success_count,
                batch.skipped_count,
                batch.stale_count,
                batch.blocked_count,
                batch.failed_count,
            )
        )
        if completed != batch.item_count:
            return False
        if batch.status != "completed":
            batch.status = "completed"
            batch.completed_at = utcnow()
            batch.failure_code = None
            audit(
                session,
                action="catalogue_illustration.batch_completed",
                actor_user_id=batch.owner_user_id,
                target_user_id=None,
                resource_type="catalogue_media_batch_publication",
                resource_id=batch.id,
                request_id=None,
                metadata={
                    "blocked": batch.blocked_count,
                    "failed": batch.failed_count,
                    "skipped": batch.skipped_count,
                    "stale": batch.stale_count,
                    "success": batch.success_count,
                },
            )
        return True


async def mark_batch_publication_worker_failure(
    sessions: async_sessionmaker[AsyncSession], *, batch_id: UUID, error_code: str
) -> None:
    """Close only unfinished members after the durable worker exhausts its retries."""

    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueMediaBatchPublication)
            .where(CatalogueMediaBatchPublication.id == batch_id)
            .with_for_update()
        )
        if batch is None or batch.status in {"completed", "failed"}:
            return
        rows = (
            await session.scalars(
                select(CatalogueMediaBatchPublicationItem)
                .where(
                    CatalogueMediaBatchPublicationItem.batch_id == batch.id,
                    CatalogueMediaBatchPublicationItem.execution_state != "completed",
                )
                .with_for_update()
            )
        ).all()
        for row in rows:
            _complete_item(
                row,
                result="failed",
                outcome_code=error_code,
            )
        await session.flush()
        count_rows = (
            await session.execute(
                select(
                    CatalogueMediaBatchPublicationItem.result,
                    func.count(CatalogueMediaBatchPublicationItem.id),
                )
                .where(CatalogueMediaBatchPublicationItem.batch_id == batch.id)
                .group_by(CatalogueMediaBatchPublicationItem.result)
            )
        ).all()
        counts: dict[str | None, int] = {result: count for result, count in count_rows}
        batch.success_count = int(counts.get("success", 0))
        batch.skipped_count = int(counts.get("skipped", 0))
        batch.stale_count = int(counts.get("stale", 0))
        batch.blocked_count = int(counts.get("blocked", 0))
        batch.failed_count = int(counts.get("failed", 0))
        batch.status = "failed"
        batch.failure_code = error_code[:100]
        batch.completed_at = utcnow()


async def execute_batch_publication(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    batch_id: UUID,
) -> str:
    """Resume a batch; each member commits, recovers, and verifies independently."""

    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueMediaBatchPublication)
            .where(CatalogueMediaBatchPublication.id == batch_id)
            .with_for_update()
        )
        if batch is None:
            raise RuntimeError("CATALOGUE_BATCH_UNKNOWN")
        if batch.status in {"completed", "failed"}:
            return f"catalogue-batch-{batch.status}"
        await _assert_owner_current(session, batch)
        if batch.status == "queued":
            batch.status = "running"
            batch.started_at = utcnow()
        row_ids = list(
            await session.scalars(
                select(CatalogueMediaBatchPublicationItem.id)
                .where(CatalogueMediaBatchPublicationItem.batch_id == batch.id)
                .order_by(CatalogueMediaBatchPublicationItem.ordinal)
            )
        )

    retryable_storage_error: StorageError | None = None
    for row_id in row_ids:
        prepared = await _prepare_item(sessions, row_id)
        if prepared is None:
            continue
        try:
            await _storage_preflight(storage, settings, prepared)
        except StorageError as exc:
            # Keep this exact item resumable, but do not let its storage outage prevent
            # independent later members from committing their own verified result.
            retryable_storage_error = retryable_storage_error or exc
            continue
        except RuntimeError as exc:
            async with sessions.begin() as session:
                row = await _lock_batch_item(session, row_id)
                if row.execution_state != "completed":
                    _complete_item(
                        row,
                        result="failed",
                        outcome_code=str(exc),
                    )
            continue
        if await _publish_or_skip(sessions, prepared):
            try:
                await _verify_item(sessions, storage, settings, prepared)
            except StorageError as exc:
                # A committed publication remains in ``verifying`` and is never blindly
                # re-published. Other items continue; a bounded worker retry verifies it.
                retryable_storage_error = retryable_storage_error or exc

    completed = await _finalize_batch(sessions, batch_id)
    if not completed and retryable_storage_error is not None:
        raise retryable_storage_error
    return "catalogue-batch-complete"
