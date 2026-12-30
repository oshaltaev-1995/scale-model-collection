"""PostgreSQL durable queue with short claims, renewable fenced leases, and retries."""

import asyncio
import logging
import random
import time
from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidTag
from sqlalchemy import CursorResult, and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.auth import audit
from scale_model_collection.catalogue_batch_publication import (
    BATCH_PUBLICATION_JOB_KIND,
    execute_batch_publication,
    mark_batch_publication_worker_failure,
)
from scale_model_collection.catalogue_ingestion import (
    CatalogueIngestionError,
    apply_catalogue_record,
    mark_catalogue_job_terminal_failure,
    process_ingestion_batch,
)
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    delete_catalogue_media_objects,
    expire_catalogue_media_upload,
    process_catalogue_media,
)
from scale_model_collection.catalogue_quick_publish import (
    execute_quick_publish,
    mark_quick_publish_terminal,
    mark_quick_publish_worker_failure,
)
from scale_model_collection.collection_item_recovery import deletion_purpose
from scale_model_collection.community_media import (
    PostMediaError,
    delete_post_media_objects,
    expire_post_media_upload,
    process_post_media,
)
from scale_model_collection.community_recommendations import purge_expired_post_impressions
from scale_model_collection.community_reports import (
    CommunityReportError,
    purge_community_report_evidence,
)
from scale_model_collection.config import Settings
from scale_model_collection.direct_message_reports import (
    MAX_PURGE_BATCH_SIZE,
    purge_due_direct_message_report_evidence,
)
from scale_model_collection.email import (
    AmbiguousEmailError,
    EmailCommand,
    EmailService,
    PermanentEmailError,
    TransientEmailError,
)
from scale_model_collection.import_service import (
    apply_import,
    expire_import,
    mark_import_terminal_failure,
    parse_import,
    preview_import,
)
from scale_model_collection.media_jobs import enqueue_media_job
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueMediaQuickPublishIntent,
    CollectionItem,
    JobStatus,
    Media,
    MediaDerivative,
    MediaReplacement,
    MediaStatus,
    WorkerInstance,
    WorkerState,
)
from scale_model_collection.moderation_email import (
    ACCOUNT_ACCESS_EMAIL_JOB_KIND,
    MODERATION_EMAIL_JOB_KIND,
    process_moderation_email,
)
from scale_model_collection.notification_email import (
    NOTIFICATION_EMAIL_JOB_KIND,
    process_notification_email,
)
from scale_model_collection.portable_export import (
    expire_export,
    generate_export,
    mark_export_terminal_failure,
)
from scale_model_collection.portable_restore import (
    apply_restore,
    expire_restore,
    inspect_restore,
    mark_restore_terminal_failure,
)
from scale_model_collection.r7_handoff import (
    R7D_RESULT_JOB_KIND,
    R7HandoffError,
    R7LeaseLostError,
    R7TransientHandoffError,
    execute_result_ingress,
)
from scale_model_collection.r7_recovery import (
    R7G_CLEANUP_JOB_KIND,
    R7G_ROLLBACK_JOB_KIND,
    R7RecoveryError,
    R7RecoveryService,
)
from scale_model_collection.security import decrypt_job_payload
from scale_model_collection.storage import ObjectStorage, StorageError, UnavailableStorage

LOGGER = logging.getLogger("scale_model_collection.worker")
RETRY_DELAYS_SECONDS = (60, 300, 1_800, 7_200, 28_800)
OPERATIONAL_HISTORY_PRUNE_SECONDS = 86_400

# Pending social deliveries and publication work stay unclaimed. Expiry and
# erasure must still run for old uploads, deleted accounts and report evidence.
PRIVATE_WEB_JOB_KINDS = frozenset(
    {
        ACCOUNT_ACCESS_EMAIL_JOB_KIND,
        "send_verification_email",
        "send_password_reset_email",
        "send_email_change_email",
        "send_account_deletion_email",
        "purge_collection_item",
        "process_media",
        "expire_sync_upload",
        "expire_media_upload",
        "delete_media_objects",
        "expire_post_media_upload",
        "delete_post_media_objects",
        "purge_community_report_evidence",
        "process_catalogue_media",
        R7D_RESULT_JOB_KIND,
        R7G_CLEANUP_JOB_KIND,
        R7G_ROLLBACK_JOB_KIND,
        "catalogue_media_quick_publish",
        BATCH_PUBLICATION_JOB_KIND,
        "expire_catalogue_media_upload",
        "delete_catalogue_media_objects",
        "catalogue_ingest_batch",
        "catalogue_apply_record",
        "parse_import",
        "preview_import",
        "apply_import",
        "expire_import",
        "generate_export",
        "expire_export",
        "inspect_restore",
        "apply_restore",
        "expire_restore",
    }
)


@dataclass(frozen=True)
class ClaimedJob:
    id: UUID
    kind: str
    payload_encrypted: bytes
    r7_authority_payload: dict[str, object] | None
    lease_token: UUID
    attempts: int
    max_attempts: int
    first_attempted_at: datetime
    claimed_at: datetime


class LeaseLostError(RuntimeError):
    """Stop a handler whose process no longer owns the job fencing token."""


async def database_now(session: AsyncSession) -> datetime:
    """Use PostgreSQL's wall clock for every lease and retry scheduling decision."""

    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


async def register_worker(session: AsyncSession, *, worker_id: str) -> None:
    """Register one uniquely identified process before it starts polling."""

    now = await database_now(session)
    session.add(
        WorkerInstance(
            worker_id=worker_id,
            started_at=now,
            last_heartbeat_at=now,
            state=WorkerState.RUNNING,
        )
    )


async def update_worker_state(session: AsyncSession, *, worker_id: str, state: WorkerState) -> bool:
    """Update heartbeat/state without treating a disappeared row as healthy."""

    now = await database_now(session)
    values: dict[str, object] = {
        "last_heartbeat_at": now,
        "state": state,
        "stopped_at": now if state is WorkerState.STOPPED else None,
    }
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(WorkerInstance).where(WorkerInstance.worker_id == worker_id).values(**values)
        ),
    )
    return result.rowcount == 1


async def prune_operational_history(session: AsyncSession, *, settings: Settings) -> None:
    """Apply bounded terminal-job and stopped-heartbeat retention."""

    now = await database_now(session)
    await session.execute(
        delete(BackgroundJob).where(
            BackgroundJob.status == JobStatus.SUCCEEDED,
            BackgroundJob.r7_authority_payload.is_(None),
            BackgroundJob.completed_at
            < now - timedelta(days=settings.worker_succeeded_retention_days),
        )
    )
    await session.execute(
        delete(BackgroundJob).where(
            BackgroundJob.status == JobStatus.DEAD,
            BackgroundJob.r7_authority_payload.is_(None),
            BackgroundJob.completed_at < now - timedelta(days=settings.worker_dead_retention_days),
        )
    )
    await session.execute(
        delete(WorkerInstance).where(
            WorkerInstance.state == WorkerState.STOPPED,
            WorkerInstance.stopped_at
            < now - timedelta(days=settings.worker_instance_retention_days),
        )
    )
    purged_evidence = await purge_due_direct_message_report_evidence(
        session,
        batch_size=MAX_PURGE_BATCH_SIZE,
        now=now,
    )
    if purged_evidence:
        LOGGER.info(
            "expired direct-message report evidence purged",
            extra={
                "event": "maintenance.direct_message_evidence_purged",
                "count": purged_evidence,
            },
        )
    purged_impressions = await purge_expired_post_impressions(
        session,
        batch_size=MAX_PURGE_BATCH_SIZE,
        now=now,
    )
    if purged_impressions:
        LOGGER.info(
            "expired Community recommendation impressions purged",
            extra={
                "event": "maintenance.community_impressions_purged",
                "count": purged_impressions,
            },
        )


async def claim_job(
    session: AsyncSession,
    *,
    worker_id: str,
    lease_seconds: int,
    only_kinds: frozenset[str] | None = None,
) -> ClaimedJob | None:
    """Claim one due/reclaimable job without holding a lock during processing."""

    now = await database_now(session)
    statement = (
        select(BackgroundJob)
        .where(
            or_(
                and_(
                    BackgroundJob.status.in_([JobStatus.QUEUED, JobStatus.RETRY_WAIT]),
                    BackgroundJob.run_after <= now,
                ),
                and_(
                    BackgroundJob.status == JobStatus.RUNNING,
                    BackgroundJob.lease_expires_at < now,
                ),
            )
        )
        .order_by(BackgroundJob.run_after, BackgroundJob.created_at, BackgroundJob.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if only_kinds is not None:
        statement = statement.where(BackgroundJob.kind.in_(only_kinds))
    job = (await session.execute(statement)).scalar_one_or_none()
    if job is None:
        return None
    token = uuid4()
    job.status = JobStatus.RUNNING
    job.attempts += 1
    job.lease_owner = worker_id
    job.lease_token = token
    job.lease_expires_at = now + timedelta(seconds=lease_seconds)
    if job.first_attempted_at is None:
        job.first_attempted_at = now
    await session.flush()
    return ClaimedJob(
        id=job.id,
        kind=job.kind,
        # A corrupt runnable row must become a safe terminal failure instead of
        # rolling back its claim and wedging the polling loop forever.
        payload_encrypted=job.payload_encrypted or b"",
        r7_authority_payload=job.r7_authority_payload,
        lease_token=token,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        first_attempted_at=job.first_attempted_at,
        claimed_at=now,
    )


async def renew_lease(
    session: AsyncSession,
    *,
    job_id: UUID,
    worker_id: str,
    lease_token: UUID,
    lease_seconds: int,
) -> bool:
    now = await database_now(session)
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == job_id,
                BackgroundJob.status == JobStatus.RUNNING,
                BackgroundJob.lease_owner == worker_id,
                BackgroundJob.lease_token == lease_token,
                BackgroundJob.lease_expires_at >= now,
            )
            .values(lease_expires_at=now + timedelta(seconds=lease_seconds))
        ),
    )
    return result.rowcount == 1


def _fenced_job(job: ClaimedJob, worker_id: str) -> ColumnElement[bool]:
    return and_(
        BackgroundJob.id == job.id,
        BackgroundJob.status == JobStatus.RUNNING,
        BackgroundJob.lease_owner == worker_id,
        BackgroundJob.lease_token == job.lease_token,
    )


async def complete_job(
    session: AsyncSession, *, job: ClaimedJob, worker_id: str, provider_message_id: str
) -> bool:
    now = await database_now(session)
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(BackgroundJob)
            .where(_fenced_job(job, worker_id))
            .values(
                status=JobStatus.SUCCEEDED,
                provider_message_id=provider_message_id,
                completed_at=now,
                payload_encrypted=None,
                lease_owner=None,
                lease_token=None,
                lease_expires_at=None,
                last_error_summary=None,
            )
        ),
    )
    return result.rowcount == 1


async def fail_job(
    session: AsyncSession,
    *,
    job: ClaimedJob,
    worker_id: str,
    summary: str,
    permanent: bool,
    retry_after_seconds: int | None = None,
) -> bool:
    now = await database_now(session)
    dead = permanent or job.attempts >= job.max_attempts
    delay_index = min(max(job.attempts - 1, 0), len(RETRY_DELAYS_SECONDS) - 1)
    jittered = (
        max(1, min(retry_after_seconds, 86_400))
        if retry_after_seconds is not None
        else RETRY_DELAYS_SECONDS[delay_index] * random.uniform(0.75, 1.0)  # noqa: S311 - bounded scheduling jitter
    )
    values: dict[str, object] = {
        "status": JobStatus.DEAD if dead else JobStatus.RETRY_WAIT,
        "run_after": now + timedelta(seconds=jittered),
        "last_error_summary": summary[:500],
        "lease_owner": None,
        "lease_token": None,
        "lease_expires_at": None,
    }
    if dead:
        values.update(completed_at=now, payload_encrypted=None)
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(BackgroundJob).where(_fenced_job(job, worker_id)).values(**values)
        ),
    )
    return result.rowcount == 1


class Worker:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        settings: Settings,
        email_service: EmailService,
        storage: ObjectStorage | None = None,
        *,
        worker_id: str | None = None,
    ) -> None:
        self.sessions = sessions
        self.settings = settings
        self.email_service = email_service
        self.storage = storage or UnavailableStorage()
        label = settings.worker_id.rstrip(":")
        self.worker_id = worker_id or f"{label}:{uuid4().hex[:12]}"

    async def run_once(self, *, only_kinds: frozenset[str] | None = None) -> bool:
        if self.settings.private_web_release:
            only_kinds = (
                PRIVATE_WEB_JOB_KINDS if only_kinds is None else PRIVATE_WEB_JOB_KINDS & only_kinds
            )
        async with self.sessions.begin() as session:
            job = await claim_job(
                session,
                worker_id=self.worker_id,
                lease_seconds=self.settings.worker_lease_seconds,
                only_kinds=only_kinds,
            )
        if job is None:
            return False
        started = time.monotonic()
        context = {
            "job_id": str(job.id),
            "job_kind": job.kind,
            "worker_id": self.worker_id,
            "attempt": job.attempts,
            "max_attempts": job.max_attempts,
        }
        LOGGER.info("job claimed", extra={"event": "job.claimed", **context})
        LOGGER.info("job handler started", extra={"event": "job.started", **context})
        try:
            if job.kind in {R7G_CLEANUP_JOB_KIND, R7G_ROLLBACK_JOB_KIND}:
                if job.r7_authority_payload is None:
                    raise PermanentEmailError("invalid R7 authority payload")
                payload = job.r7_authority_payload
            else:
                payload = self._decrypt_payload(job)
            if job.kind == "purge_collection_item":
                provider_id = await self._purge_collection_item(payload)
            elif job.kind == "process_media":
                provider_id = await self._with_lease_renewal(job, self._process_media(payload))
            elif job.kind == "expire_sync_upload":
                # Applying a photo completes this job under a row lock. A claimed
                # job cannot be adopted, even during a retry of the cleanup.
                media_id, owner_user_id = self._media_payload(payload)
                await self._delete_deterministic_media_keys(media_id, owner_user_id)
                provider_id = "sync-upload-expired"
            elif job.kind == "expire_media_upload":
                provider_id = await self._expire_media_upload(payload)
            elif job.kind == "delete_media_objects":
                provider_id = await self._delete_media_objects(payload)
            elif job.kind == "process_post_media":
                media_id, owner_user_id = self._post_media_payload(payload)
                provider_id = await self._with_lease_renewal(
                    job,
                    process_post_media(
                        self.sessions,
                        self.storage,
                        self.settings,
                        media_id=media_id,
                        owner_user_id=owner_user_id,
                    ),
                )
            elif job.kind == "expire_post_media_upload":
                media_id, owner_user_id = self._post_media_payload(payload)
                try:
                    expected_expiry = datetime.fromisoformat(str(payload["upload_expires_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Post media expiry payload") from exc
                try:
                    provider_id = await expire_post_media_upload(
                        self.sessions,
                        self.storage,
                        media_id=media_id,
                        owner_user_id=owner_user_id,
                        expected_expiry=expected_expiry,
                    )
                except PostMediaError as exc:
                    if exc.code == "POST_MEDIA_EXPIRY_NOT_DUE":
                        raise TransientEmailError(exc.code) from exc
                    raise PermanentEmailError(exc.code) from exc
            elif job.kind == "delete_post_media_objects":
                media_id, owner_user_id = self._post_media_payload(payload)
                try:
                    expected_deleted_at = datetime.fromisoformat(str(payload["deleted_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Post media delete payload") from exc
                provider_id = await delete_post_media_objects(
                    self.sessions,
                    self.storage,
                    media_id=media_id,
                    owner_user_id=owner_user_id,
                    expected_deleted_at=expected_deleted_at,
                )
            elif job.kind == "purge_community_report_evidence":
                try:
                    report_id = UUID(str(payload["community_report_id"]))
                    expected_purge_after = datetime.fromisoformat(str(payload["purge_after"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Community report purge payload") from exc
                if expected_purge_after.tzinfo is None:
                    raise PermanentEmailError("invalid Community report purge timestamp")
                try:
                    provider_id = await purge_community_report_evidence(
                        self.sessions,
                        self.storage,
                        report_id=report_id,
                        expected_purge_after=expected_purge_after,
                    )
                except CommunityReportError as exc:
                    if exc.code == "COMMUNITY_REPORT_PURGE_NOT_DUE":
                        raise TransientEmailError(exc.code) from exc
                    raise PermanentEmailError(exc.code) from exc
            elif job.kind == "process_catalogue_media":
                (
                    media_id,
                    submitter_user_id,
                    storage_namespace_id,
                ) = self._catalogue_media_processing_payload(payload)
                provider_id = await self._with_lease_renewal(
                    job,
                    process_catalogue_media(
                        self.sessions,
                        self.storage,
                        self.settings,
                        media_id=media_id,
                        submitter_user_id=submitter_user_id,
                        storage_namespace_id=storage_namespace_id,
                    ),
                )
            elif job.kind == R7D_RESULT_JOB_KIND:
                provider_id = await self._with_lease_renewal(
                    job,
                    execute_result_ingress(
                        self.sessions,
                        self.storage,
                        self.settings,
                        background_job_id=job.id,
                        worker_id=self.worker_id,
                        lease_token=job.lease_token,
                    ),
                )
            elif job.kind in {R7G_CLEANUP_JOB_KIND, R7G_ROLLBACK_JOB_KIND}:
                try:
                    event_id = UUID(str(payload["event_id"]))
                    authorization_id = UUID(str(payload["authorization_id"]))
                    event_kind = str(payload["event_kind"])
                    manifest_fingerprint = bytes.fromhex(str(payload["manifest_fingerprint"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise R7RecoveryError("recovery_payload_invalid") from exc
                if len(manifest_fingerprint) != 32 or event_kind != (
                    "cleanup" if job.kind == R7G_CLEANUP_JOB_KIND else "rollback"
                ):
                    raise R7RecoveryError("recovery_payload_invalid")
                await self._with_lease_renewal(
                    job,
                    R7RecoveryService(self.sessions, self.storage, self.settings).execute(
                        background_job_id=job.id,
                        event_id=event_id,
                        event_kind=event_kind,
                        authorization_id=authorization_id,
                        expected_manifest_fingerprint=manifest_fingerprint,
                        worker_id=self.worker_id,
                        lease_token=job.lease_token,
                    ),
                )
                provider_id = f"r7-{event_kind}:{event_id}"
            elif job.kind == "catalogue_media_quick_publish":
                intent_id, verify_only = self._quick_publish_payload(payload)
                provider_id = await self._with_lease_renewal(
                    job,
                    execute_quick_publish(
                        self.sessions,
                        self.storage,
                        self.settings,
                        intent_id=intent_id,
                        verify_only=verify_only,
                    ),
                )
            elif job.kind == BATCH_PUBLICATION_JOB_KIND:
                batch_id = self._batch_publication_payload(payload)
                provider_id = await self._with_lease_renewal(
                    job,
                    execute_batch_publication(
                        self.sessions,
                        self.storage,
                        self.settings,
                        batch_id=batch_id,
                    ),
                )
            elif job.kind == "expire_catalogue_media_upload":
                media_id, submitter_user_id = self._catalogue_media_payload(payload)
                try:
                    expected_expiry = datetime.fromisoformat(str(payload["upload_expires_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Catalogue media expiry payload") from exc
                if expected_expiry.tzinfo is None:
                    raise PermanentEmailError("invalid Catalogue media expiry timestamp")
                try:
                    provider_id = await expire_catalogue_media_upload(
                        self.sessions,
                        self.storage,
                        media_id=media_id,
                        submitter_user_id=submitter_user_id,
                        expected_expiry=expected_expiry,
                    )
                except CatalogueMediaError as exc:
                    if exc.code in {
                        "CATALOGUE_MEDIA_EXPIRY_NOT_DUE",
                        "CATALOGUE_MEDIA_PROCESSING_RECOVERABLE",
                    }:
                        raise TransientEmailError(exc.code) from exc
                    raise PermanentEmailError(exc.code) from exc
            elif job.kind == "delete_catalogue_media_objects":
                media_id, submitter_user_id = self._catalogue_media_payload(payload)
                provider_id = await delete_catalogue_media_objects(
                    self.sessions,
                    self.storage,
                    media_id=media_id,
                    submitter_user_id=submitter_user_id,
                )
            elif job.kind == "parse_import":
                import_id, owner_user_id = self._transfer_payload(payload, "import_id")
                provider_id = await self._with_lease_renewal(
                    job,
                    parse_import(
                        self.sessions,
                        self.storage,
                        self.settings,
                        import_id=import_id,
                        owner_user_id=owner_user_id,
                    ),
                )
            elif job.kind == "preview_import":
                import_id, owner_user_id = self._transfer_payload(payload, "import_id")
                try:
                    mapping_revision_value = payload["mapping_revision"]
                    if not isinstance(mapping_revision_value, (str, bytes, bytearray, int)):
                        raise TypeError
                    mapping_revision = int(mapping_revision_value)
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid import preview payload") from exc
                provider_id = await self._with_lease_renewal(
                    job,
                    preview_import(
                        self.sessions,
                        self.storage,
                        self.settings,
                        import_id=import_id,
                        owner_user_id=owner_user_id,
                        mapping_revision=mapping_revision,
                    ),
                )
            elif job.kind == "apply_import":
                import_id, owner_user_id = self._transfer_payload(payload, "import_id")
                try:
                    snapshot_hash = bytes.fromhex(str(payload["preview_hash"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid import apply payload") from exc
                if len(snapshot_hash) != 32:
                    raise PermanentEmailError("invalid import apply payload")
                provider_id = await self._with_lease_renewal(
                    job,
                    apply_import(
                        self.sessions,
                        import_id=import_id,
                        owner_user_id=owner_user_id,
                        expected_snapshot_hash=snapshot_hash,
                    ),
                )
            elif job.kind == "expire_import":
                import_id, owner_user_id = self._transfer_payload(payload, "import_id")
                try:
                    source_expires_at = datetime.fromisoformat(str(payload["source_expires_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid import expiry payload") from exc
                provider_id = await expire_import(
                    self.sessions,
                    self.storage,
                    import_id=import_id,
                    owner_user_id=owner_user_id,
                    expected_expiry=source_expires_at,
                )
            elif job.kind == "catalogue_ingest_batch":
                try:
                    batch_id = UUID(str(payload["batch_id"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Catalogue ingestion payload") from exc
                provider_id = await self._with_lease_renewal(
                    job,
                    process_ingestion_batch(self.sessions, batch_id=batch_id),
                )
            elif job.kind == "catalogue_apply_record":
                try:
                    record_id = UUID(str(payload["record_id"]))
                    candidate_hash = bytes.fromhex(str(payload["candidate_hash"]))
                    operator_ref = str(payload["operator_ref"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid Catalogue apply payload") from exc
                if len(candidate_hash) != 32:
                    raise PermanentEmailError("invalid Catalogue apply payload")
                provider_id = await self._with_lease_renewal(
                    job,
                    apply_catalogue_record(
                        self.sessions,
                        record_id=record_id,
                        expected_candidate_hash=candidate_hash,
                        operator_ref=operator_ref,
                    ),
                )
            elif job.kind == "generate_export":
                export_id, owner_user_id = self._transfer_payload(payload, "export_id")
                provider_id = await self._with_lease_renewal(
                    job,
                    generate_export(
                        self.sessions,
                        self.storage,
                        self.settings,
                        export_id=export_id,
                        owner_user_id=owner_user_id,
                    ),
                )
            elif job.kind == "expire_export":
                export_id, owner_user_id = self._transfer_payload(payload, "export_id")
                try:
                    expires_at = datetime.fromisoformat(str(payload["expires_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid export expiry payload") from exc
                provider_id = await expire_export(
                    self.sessions,
                    self.storage,
                    export_id=export_id,
                    owner_user_id=owner_user_id,
                    expected_expiry=expires_at,
                )
            elif job.kind == "inspect_restore":
                restore_id, owner_user_id = self._transfer_payload(payload, "restore_id")
                provider_id = await self._with_lease_renewal(
                    job,
                    inspect_restore(
                        self.sessions,
                        self.storage,
                        self.settings,
                        restore_id=restore_id,
                        owner_user_id=owner_user_id,
                    ),
                )
            elif job.kind == "apply_restore":
                restore_id, owner_user_id = self._transfer_payload(payload, "restore_id")
                try:
                    source_sha256 = bytes.fromhex(str(payload["source_sha256"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid restore apply payload") from exc
                if len(source_sha256) != 32:
                    raise PermanentEmailError("invalid restore apply payload")
                provider_id = await self._with_lease_renewal(
                    job,
                    apply_restore(
                        self.sessions,
                        self.storage,
                        self.settings,
                        restore_id=restore_id,
                        owner_user_id=owner_user_id,
                        expected_sha256=source_sha256,
                    ),
                )
            elif job.kind == "expire_restore":
                restore_id, owner_user_id = self._transfer_payload(payload, "restore_id")
                try:
                    source_expires_at = datetime.fromisoformat(str(payload["source_expires_at"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid restore expiry payload") from exc
                provider_id = await expire_restore(
                    self.sessions,
                    self.storage,
                    restore_id=restore_id,
                    owner_user_id=owner_user_id,
                    expected_expiry=source_expires_at,
                )
            elif job.kind in {MODERATION_EMAIL_JOB_KIND, ACCOUNT_ACCESS_EMAIL_JOB_KIND}:
                provider_id = await process_moderation_email(
                    self.sessions,
                    job_id=job.id,
                    payload=payload,
                    email_service=self.email_service,
                    settings=self.settings,
                )
            elif job.kind == NOTIFICATION_EMAIL_JOB_KIND:
                try:
                    delivery_id = UUID(str(payload["delivery_id"]))
                except (KeyError, TypeError, ValueError) as exc:
                    raise PermanentEmailError("invalid notification email payload") from exc
                outcome = await process_notification_email(
                    self.sessions,
                    delivery_id=delivery_id,
                    email_service=self.email_service,
                    settings=self.settings,
                )
                provider_id = outcome.provider_message_id
            else:
                expires_at = datetime.fromisoformat(str(payload["expires_at"]))
                if expires_at.tzinfo is None or expires_at <= job.claimed_at:
                    raise PermanentEmailError("authentication email intent expired")
                command = EmailCommand(
                    intent_id=job.id,
                    recipient=str(payload["recipient"]),
                    locale=str(payload["locale"]),
                    link=str(payload["link"]),
                )
                if job.kind == "send_verification_email":
                    provider_id = await self.email_service.send_verification_email(command)
                elif job.kind == "send_password_reset_email":
                    provider_id = await self.email_service.send_password_reset_email(command)
                elif job.kind in {"send_email_change_email", "send_account_deletion_email"}:
                    kind = (
                        "email_change"
                        if job.kind == "send_email_change_email"
                        else "account_deletion"
                    )
                    provider_id = await self.email_service.send_account_email(kind, command)
                else:
                    raise PermanentEmailError("unsupported job kind")
        except CatalogueIngestionError as exc:
            await self._fail(job, exc.code, permanent=True, error_category="catalogue_invalid")
        except CatalogueMediaError as exc:
            await self._fail(job, exc.code, permanent=True, error_category="media_invalid")
        except PostMediaError as exc:
            await self._fail(job, exc.code, permanent=True, error_category="media_invalid")
        except PermanentEmailError as exc:
            await self._fail(job, str(exc), permanent=True, error_category="email_permanent")
        except AmbiguousEmailError:
            # Never expose provider details or claim exactly-once delivery. A retry keeps the
            # stable intent key; exhausted/late work becomes operator-visible dead state.
            outside_provider_window = job.claimed_at - job.first_attempted_at >= timedelta(
                minutes=25
            )
            await self._fail(
                job,
                "email delivery outcome unknown",
                permanent=outside_provider_window,
                error_category="email_ambiguous",
            )
        except TransientEmailError as exc:
            await self._fail(
                job,
                str(exc),
                permanent=False,
                retry_after_seconds=exc.retry_after_seconds,
                error_category="email_transient",
            )
        except R7TransientHandoffError as exc:
            await self._fail(
                job,
                exc.code,
                permanent=False,
                error_category="r7_ingress_transient",
            )
        except R7LeaseLostError:
            LOGGER.warning(
                "worker lost job lease; stale R7 handler result discarded",
                extra={"event": "job.ownership_lost", **context},
            )
        except R7HandoffError as exc:
            await self._fail(
                job,
                exc.code,
                permanent=True,
                error_category="r7_ingress_invalid",
            )
        except R7RecoveryError as exc:
            if exc.code == "recovery_lease_lost":
                LOGGER.warning(
                    "worker lost job lease; stale R7 recovery handler discarded",
                    extra={"event": "job.ownership_lost", **context},
                )
            else:
                await self._fail(
                    job,
                    exc.code,
                    permanent=True,
                    error_category="r7_recovery_invalid",
                )
        except OSError as exc:
            await self._fail(job, str(exc), permanent=False, error_category="network_or_io")
        except StorageError:
            await self._fail(
                job,
                "private storage operation failed",
                permanent=False,
                error_category="storage_unavailable",
            )
        except LeaseLostError:
            LOGGER.warning(
                "worker lost job lease; stale handler result discarded",
                extra={"event": "job.ownership_lost", **context},
            )
        except Exception:
            LOGGER.exception(
                "job handler failed",
                extra={"event": "job.handler_failed", "error_category": "unexpected", **context},
            )
            await self._fail(
                job,
                "unexpected handler failure",
                permanent=False,
                error_category="unexpected",
            )
        else:
            async with self.sessions.begin() as session:
                completed = await complete_job(
                    session,
                    job=job,
                    worker_id=self.worker_id,
                    provider_message_id=provider_id,
                )
                if not completed:
                    LOGGER.warning(
                        "stale worker could not complete job",
                        extra={"event": "job.ownership_lost", **context},
                    )
                else:
                    LOGGER.info(
                        "job succeeded",
                        extra={
                            "event": "job.succeeded",
                            "duration_ms": round((time.monotonic() - started) * 1000, 3),
                            **context,
                        },
                    )
        return True

    def _decrypt_payload(self, job: ClaimedJob) -> dict[str, Any]:
        try:
            return decrypt_job_payload(
                job.payload_encrypted, job_id=str(job.id), settings=self.settings
            )
        except InvalidTag, ValueError:
            raise PermanentEmailError("invalid encrypted job payload") from None

    async def _with_lease_renewal(self, job: ClaimedJob, operation: Awaitable[Any]) -> str:
        """Renew a long handler's fenced lease until it finishes."""

        stopped = asyncio.Event()

        async def renew() -> None:
            interval = max(self.settings.worker_lease_seconds / 3, 1)
            while True:
                try:
                    await asyncio.wait_for(stopped.wait(), timeout=interval)
                    return
                except TimeoutError:
                    async with self.sessions.begin() as session:
                        current = await renew_lease(
                            session,
                            job_id=job.id,
                            worker_id=self.worker_id,
                            lease_token=job.lease_token,
                            lease_seconds=self.settings.worker_lease_seconds,
                        )
                    if not current:
                        raise LeaseLostError("job lease is no longer current") from None

        renewal = asyncio.create_task(renew())
        operation_task = asyncio.ensure_future(operation)
        try:
            done, _ = await asyncio.wait(
                {operation_task, renewal}, return_when=asyncio.FIRST_COMPLETED
            )
            if renewal in done:
                await renewal
                raise LeaseLostError("job lease renewal stopped unexpectedly")
            return str(await operation_task)
        finally:
            stopped.set()
            if not operation_task.done():
                operation_task.cancel()
                await asyncio.gather(operation_task, return_exceptions=True)
            await asyncio.gather(renewal, return_exceptions=True)

    @staticmethod
    def _media_payload(payload: dict[str, Any]) -> tuple[UUID, UUID]:
        try:
            return UUID(str(payload["media_id"])), UUID(str(payload["owner_user_id"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid media job payload") from exc

    @staticmethod
    def _catalogue_media_payload(payload: dict[str, Any]) -> tuple[UUID, UUID]:
        try:
            return (
                UUID(str(payload["catalogue_media_id"])),
                UUID(str(payload["submitter_user_id"])),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid Catalogue media job payload") from exc

    @staticmethod
    def _catalogue_media_processing_payload(
        payload: dict[str, Any],
    ) -> tuple[UUID, UUID | None, UUID]:
        try:
            media_id = UUID(str(payload["catalogue_media_id"]))
            raw_submitter = payload.get("submitter_user_id")
            submitter_user_id = UUID(str(raw_submitter)) if raw_submitter is not None else None
            raw_namespace = payload.get("storage_namespace_id")
            storage_namespace_id = (
                UUID(str(raw_namespace)) if raw_namespace is not None else submitter_user_id
            )
            if storage_namespace_id is None:
                raise ValueError("missing storage namespace")
            if submitter_user_id is not None and storage_namespace_id != submitter_user_id:
                raise ValueError("manual storage namespace mismatch")
            return media_id, submitter_user_id, storage_namespace_id
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid Catalogue media processing payload") from exc

    @staticmethod
    def _quick_publish_payload(payload: dict[str, Any]) -> tuple[UUID, bool]:
        try:
            intent_id = UUID(str(payload["intent_id"]))
            verify_only = payload.get("verify_only", False)
            if not isinstance(verify_only, bool):
                raise ValueError("invalid verify_only")
            return intent_id, verify_only
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid Quick Publish job payload") from exc

    @staticmethod
    def _batch_publication_payload(payload: dict[str, Any]) -> UUID:
        try:
            return UUID(str(payload["batch_id"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid Catalogue batch publication payload") from exc

    @staticmethod
    def _post_media_payload(payload: dict[str, Any]) -> tuple[UUID, UUID]:
        try:
            return UUID(str(payload["post_media_id"])), UUID(str(payload["owner_user_id"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid Post media job payload") from exc

    @staticmethod
    def _transfer_payload(payload: dict[str, Any], resource_key: str) -> tuple[UUID, UUID]:
        try:
            return UUID(str(payload[resource_key])), UUID(str(payload["owner_user_id"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid transfer job payload") from exc

    async def _delete_deterministic_media_keys(self, media_id: UUID, owner_user_id: UUID) -> None:
        keys = [
            f"quarantine/{owner_user_id}/{media_id}/upload",
            f"originals/{owner_user_id}/{media_id}/original",
            *(
                f"derivatives/{owner_user_id}/{media_id}/v1/{kind}.webp"
                for kind in ("thumbnail", "gallery", "detail")
            ),
        ]
        for key in keys:
            await self.storage.delete(key=key)

    async def _promote_replacement(
        self,
        session: AsyncSession,
        item: CollectionItem,
        candidate: MediaReplacement,
    ) -> Media | None:
        # The item lock serializes reordering, cover changes, deletion and this swap.
        old = await session.scalar(
            select(Media)
            .where(
                Media.id == candidate.target_id,
                Media.collection_item_id == item.id,
                Media.owner_user_id == item.owner_user_id,
                Media.deleted_at.is_(None),
                Media.processing_status == MediaStatus.READY,
            )
            .with_for_update()
        )
        if old is None or item.deleted_at is not None:
            candidate.processing_status = MediaStatus.FAILED
            candidate.error_code = "MEDIA_REPLACEMENT_CANCELLED"
            return None
        now = await database_now(session)
        new = Media(
            id=candidate.id,
            collection_item_id=item.id,
            owner_user_id=item.owner_user_id,
            original_filename=candidate.original_filename,
            declared_media_type=candidate.declared_media_type,
            quarantine_storage_key=candidate.quarantine_storage_key,
            upload_expires_at=candidate.upload_expires_at,
            photo_type=old.photo_type,
            frame=candidate.frame,
            sort_order=old.sort_order,
            processing_status=MediaStatus.PROCESSING,
        )
        old.is_primary = False
        old.deleted_at = now
        await session.delete(candidate)
        await session.flush()
        session.add(new)
        await session.flush()
        enqueue_media_job(
            session,
            kind="delete_media_objects",
            idempotency_key=f"media-delete:{old.id}:{now.isoformat()}",
            payload={
                "media_id": str(old.id),
                "owner_user_id": str(item.owner_user_id),
                "deleted_at": now.isoformat(),
            },
            run_after=now,
            settings=self.settings,
        )
        audit(
            session,
            action="media.replaced",
            target_user_id=item.owner_user_id,
            actor_user_id=item.owner_user_id,
            resource_type="media",
            resource_id=old.id,
            request_id=None,
            metadata={"replacement_id": str(new.id)},
        )
        return new

    async def _process_media(self, payload: dict[str, Any]) -> str:
        media_id, owner_user_id = self._media_payload(payload)
        cleanup_deleted = False
        item_id: UUID | None
        replacing = payload.get("replacement") == "yes"
        if replacing:
            async with self.sessions.begin() as session:
                pending = await session.scalar(
                    select(MediaReplacement)
                    .where(
                        MediaReplacement.id == media_id,
                        MediaReplacement.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
                if pending is None:
                    if await session.get(Media, media_id) is not None:
                        return "media-ready"
                    await self._delete_deterministic_media_keys(media_id, owner_user_id)
                    return "replacement-cancelled"
                if pending.processing_status not in {
                    MediaStatus.QUARANTINED,
                    MediaStatus.PROCESSING,
                }:
                    return "replacement-inactive"
                pending.processing_status = MediaStatus.PROCESSING
                item_id = pending.collection_item_id
                quarantine_key = pending.quarantine_storage_key
                declared_media_type = pending.declared_media_type
        else:
            async with self.sessions.begin() as session:
                item_id = await session.scalar(
                    select(Media.collection_item_id).where(
                        Media.id == media_id, Media.owner_user_id == owner_user_id
                    )
                )
                if item_id is None:
                    await self._delete_deterministic_media_keys(media_id, owner_user_id)
                    return "media-missing"
                item = (
                    await session.execute(
                        select(CollectionItem)
                        .where(
                            CollectionItem.id == item_id,
                            CollectionItem.owner_user_id == owner_user_id,
                        )
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if item is None:
                    await self._delete_deterministic_media_keys(media_id, owner_user_id)
                    return "item-missing"
                row = (
                    await session.execute(
                        select(Media)
                        .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if row is None:
                    await self._delete_deterministic_media_keys(media_id, owner_user_id)
                    return "media-missing"
                if row.deleted_at is not None:
                    cleanup_deleted = True
                else:
                    if row.processing_status == MediaStatus.READY:
                        return "media-ready"
                    if row.processing_status == MediaStatus.FAILED:
                        return "media-failed"
                    if row.processing_status not in {
                        MediaStatus.QUARANTINED,
                        MediaStatus.PROCESSING,
                    }:
                        raise PermanentEmailError("media upload was not finalized")
                    row.processing_status = MediaStatus.PROCESSING
                    quarantine_key = row.quarantine_storage_key
                    declared_media_type = row.declared_media_type
        if cleanup_deleted:
            keys = await self._media_object_keys(media_id, owner_user_id)
            for key in dict.fromkeys(keys):
                await self.storage.delete(key=key)
            await self._delete_deterministic_media_keys(media_id, owner_user_id)
            return "media-deleted"
        LOGGER.info("media processing started", extra={"media_id": str(media_id)})

        data = await self.storage.get(key=quarantine_key)
        try:
            processed = await asyncio.to_thread(
                process_image, data, declared_media_type, self.settings
            )
        except ImageRejected as exc:
            await self.storage.delete(key=quarantine_key)
            async with self.sessions.begin() as session:
                if replacing:
                    await session.execute(
                        update(MediaReplacement)
                        .where(
                            MediaReplacement.id == media_id,
                            MediaReplacement.owner_user_id == owner_user_id,
                        )
                        .values(processing_status=MediaStatus.FAILED, error_code=exc.code)
                    )
                    return f"rejected:{exc.code}"
                row = (
                    await session.execute(
                        select(Media)
                        .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if row is not None and row.deleted_at is None:
                    row.processing_status = MediaStatus.FAILED
                    row.error_code = exc.code
                    row.is_primary = False
            LOGGER.info(
                "media processing rejected",
                extra={"media_id": str(media_id), "error_code": exc.code},
            )
            return f"rejected:{exc.code}"

        original_key = f"originals/{owner_user_id}/{media_id}/original"
        derivative_keys = {
            derivative.kind: (f"derivatives/{owner_user_id}/{media_id}/v1/{derivative.kind}.webp")
            for derivative in processed.derivatives
        }
        await self.storage.put(
            key=original_key,
            body=data,
            content_type=processed.detected_media_type,
        )
        for derivative in processed.derivatives:
            await self.storage.put(
                key=derivative_keys[derivative.kind],
                body=derivative.body,
                content_type=derivative.media_type,
            )
        remove_generated = False
        completion = "media-ready"
        async with self.sessions.begin() as session:
            item = (
                await session.execute(
                    select(CollectionItem)
                    .where(
                        CollectionItem.id == item_id,
                        CollectionItem.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if item is None:
                remove_generated = True
                completion = "item-missing"
            row = (
                await session.execute(
                    select(Media)
                    .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if replacing and item is not None:
                if row is not None:
                    return "media-ready"
                candidate = await session.get(MediaReplacement, media_id, with_for_update=True)
                if (
                    candidate is not None
                    and candidate.collection_item_id == item.id
                    and candidate.owner_user_id == owner_user_id
                ):
                    row = await self._promote_replacement(session, item, candidate)
            if row is None or row.deleted_at is not None or item is None:
                remove_generated = True
                if completion == "media-ready":
                    completion = "media-deleted-during-processing"
            else:
                existing = {
                    derivative.kind: derivative
                    for derivative in (
                        (
                            await session.execute(
                                select(MediaDerivative).where(MediaDerivative.media_id == media_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                }
                for generated in processed.derivatives:
                    stored_derivative = existing.get(generated.kind)
                    if stored_derivative is None:
                        stored_derivative = MediaDerivative(media_id=media_id, kind=generated.kind)
                        session.add(stored_derivative)
                    stored_derivative.storage_key = derivative_keys[generated.kind]
                    stored_derivative.media_type = generated.media_type
                    stored_derivative.byte_size = len(generated.body)
                    stored_derivative.width = generated.width
                    stored_derivative.height = generated.height
                has_primary = bool(
                    await session.scalar(
                        select(Media.id).where(
                            Media.collection_item_id == row.collection_item_id,
                            Media.owner_user_id == owner_user_id,
                            Media.deleted_at.is_(None),
                            Media.is_primary.is_(True),
                        )
                    )
                )
                row.original_storage_key = original_key
                row.detected_media_type = processed.detected_media_type
                row.byte_size = processed.byte_size
                row.width = processed.width
                row.height = processed.height
                row.processing_status = MediaStatus.READY
                row.error_code = None
                if not has_primary:
                    row.is_primary = True
        await self.storage.delete(key=quarantine_key)
        if remove_generated:
            await self.storage.delete(key=original_key)
            for key in derivative_keys.values():
                await self.storage.delete(key=key)
        LOGGER.info("media processing completed", extra={"media_id": str(media_id)})
        return completion

    async def _expire_media_upload(self, payload: dict[str, Any]) -> str:
        media_id, owner_user_id = self._media_payload(payload)
        try:
            expected_expiry = datetime.fromisoformat(str(payload["upload_expires_at"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid media expiry payload") from exc
        if expected_expiry.tzinfo is None:
            raise PermanentEmailError("invalid media expiry timestamp")
        if payload.get("replacement") == "yes":
            async with self.sessions.begin() as session:
                candidate = await session.scalar(
                    select(MediaReplacement)
                    .where(
                        MediaReplacement.id == media_id,
                        MediaReplacement.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
                if candidate is None:
                    # A completed swap now has a normal media row. Superseded
                    # candidates have only their quarantine object left.
                    if await session.get(Media, media_id) is None:
                        await self._delete_deterministic_media_keys(media_id, owner_user_id)
                        return "replacement-expired"
                else:
                    if candidate.upload_expires_at > await database_now(session):
                        raise TransientEmailError("media upload expiry is not due")
                    if candidate.processing_status in {
                        MediaStatus.QUARANTINED,
                        MediaStatus.PROCESSING,
                    }:
                        job_status = await session.scalar(
                            select(BackgroundJob.status).where(
                                BackgroundJob.idempotency_key == f"media-process:{media_id}"
                            )
                        )
                        if job_status != JobStatus.DEAD:
                            raise TransientEmailError("media processing is still recoverable")
                    await self._delete_deterministic_media_keys(media_id, owner_user_id)
                    await session.delete(candidate)
                    return "replacement-expired"
        settled_result: str | None = None
        expired_status: str | None = None
        async with self.sessions.begin() as session:
            row = (
                await session.execute(
                    select(Media)
                    .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None or row.upload_expires_at != expected_expiry:
                return "stale-media-expiry"
            now = await database_now(session)
            if row.upload_expires_at > now:
                raise TransientEmailError("media upload expiry is not due")
            quarantine_key = row.quarantine_storage_key
            if row.deleted_at is not None:
                settled_result = "media-already-deleted"
            elif row.processing_status in {MediaStatus.READY, MediaStatus.FAILED}:
                settled_result = "media-upload-settled"
            elif row.processing_status in {MediaStatus.QUARANTINED, MediaStatus.PROCESSING}:
                process_status = await session.scalar(
                    select(BackgroundJob.status).where(
                        BackgroundJob.idempotency_key == f"media-process:{media_id}"
                    )
                )
                if process_status != JobStatus.DEAD:
                    raise TransientEmailError("media processing is still recoverable")
            if settled_result is None:
                expired_status = row.processing_status
        await self.storage.delete(key=quarantine_key)
        if settled_result is not None:
            LOGGER.info(
                "settled media quarantine cleaned",
                extra={"media_id": str(media_id)},
            )
            return settled_result
        original_key = f"originals/{owner_user_id}/{media_id}/original"
        derivative_keys = [
            f"derivatives/{owner_user_id}/{media_id}/v1/{kind}.webp"
            for kind in ("thumbnail", "gallery", "detail")
        ]
        for key in (original_key, *derivative_keys):
            await self.storage.delete(key=key)
        if expired_status is None:
            raise PermanentEmailError("media expiry state was not captured")
        async with self.sessions.begin() as session:
            row = (
                await session.execute(
                    select(Media)
                    .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is not None and row.processing_status == expired_status:
                prior_status = expired_status
                row.processing_status = MediaStatus.FAILED
                row.error_code = (
                    "MEDIA_UPLOAD_EXPIRED"
                    if prior_status == MediaStatus.AWAITING_UPLOAD
                    else "MEDIA_PROCESSING_FAILED"
                )
                row.is_primary = False
        LOGGER.info("stale media cleaned", extra={"media_id": str(media_id)})
        return "media-upload-expired"

    async def _media_object_keys(self, media_id: UUID, owner_user_id: UUID) -> list[str]:
        async with self.sessions() as session:
            row = (
                await session.execute(
                    select(Media).where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                )
            ).scalar_one_or_none()
            if row is None:
                return []
            derivative_keys = (
                await session.execute(
                    select(MediaDerivative.storage_key).where(MediaDerivative.media_id == media_id)
                )
            ).scalars()
            return list(
                dict.fromkeys(
                    [
                        row.quarantine_storage_key,
                        *([row.original_storage_key] if row.original_storage_key else []),
                        *derivative_keys,
                    ]
                )
            )

    async def _delete_media_objects(self, payload: dict[str, Any]) -> str:
        media_id, owner_user_id = self._media_payload(payload)
        try:
            deleted_at = datetime.fromisoformat(str(payload["deleted_at"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid media deletion payload") from exc
        keys = await self._media_object_keys(media_id, owner_user_id)
        for key in keys:
            await self.storage.delete(key=key)
        async with self.sessions.begin() as session:
            row = (
                await session.execute(
                    select(Media)
                    .where(Media.id == media_id, Media.owner_user_id == owner_user_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                return "media-already-purged"
            if row.deleted_at != deleted_at:
                return "stale-media-delete"
            row.objects_deleted_at = await database_now(session)
        LOGGER.info("media objects deleted", extra={"media_id": str(media_id)})
        return "media-objects-deleted"

    async def _purge_collection_item(self, payload: dict[str, Any]) -> str:
        """Idempotently purge the matching expired soft-delete generation."""

        try:
            item_id = UUID(str(payload["item_id"]))
            owner_user_id = UUID(str(payload["owner_user_id"]))
            deleted_at = datetime.fromisoformat(str(payload["deleted_at"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid collection-item purge payload") from exc
        if deleted_at.tzinfo is None:
            raise PermanentEmailError("invalid collection-item purge timestamp")
        raw_generation_id = payload.get("deletion_generation_id")
        raw_purpose = payload.get("purpose")
        try:
            generation_id = UUID(str(raw_generation_id)) if raw_generation_id is not None else None
        except (TypeError, ValueError) as exc:
            raise PermanentEmailError("invalid collection-item purge generation") from exc
        if generation_id is not None and raw_purpose not in {
            "mistaken_entry",
            "terminal_archive",
        }:
            raise PermanentEmailError("invalid collection-item purge purpose")

        def generation_matches(item: CollectionItem) -> bool:
            if item.deleted_at != deleted_at:
                return False
            if generation_id is None:
                return item.deletion_generation_id is None
            return (
                item.deletion_generation_id == generation_id
                and deletion_purpose(item) == raw_purpose
            )

        async with self.sessions.begin() as session:
            item = (
                await session.execute(
                    select(CollectionItem)
                    .where(
                        CollectionItem.id == item_id,
                        CollectionItem.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if item is None:
                return "already-purged"
            if not generation_matches(item):
                return "stale-delete-generation"
            now = await database_now(session)
            if item.purge_after is None or item.purge_after > now:
                raise TransientEmailError("collection-item purge is not due")
            unsettled_media = int(
                (
                    await session.scalar(
                        select(func.count())
                        .select_from(Media)
                        .where(
                            Media.collection_item_id == item_id,
                            Media.owner_user_id == owner_user_id,
                            Media.processing_status.in_(
                                [
                                    MediaStatus.AWAITING_UPLOAD,
                                    MediaStatus.QUARANTINED,
                                    MediaStatus.PROCESSING,
                                ]
                            ),
                        )
                    )
                )
                or 0
            )
            if unsettled_media:
                raise TransientEmailError("collection-item media cleanup is not settled")
            media_ids = list(
                (
                    await session.execute(
                        select(Media.id).where(
                            Media.collection_item_id == item_id,
                            Media.owner_user_id == owner_user_id,
                        )
                    )
                ).scalars()
            )
        for media_id in media_ids:
            for key in await self._media_object_keys(media_id, owner_user_id):
                await self.storage.delete(key=key)
        async with self.sessions.begin() as session:
            item = (
                await session.execute(
                    select(CollectionItem)
                    .where(
                        CollectionItem.id == item_id,
                        CollectionItem.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if item is None:
                return "already-purged"
            if not generation_matches(item):
                return "stale-delete-generation"
            now = await database_now(session)
            if item.purge_after is None or item.purge_after > now:
                raise TransientEmailError("collection-item purge is not due")
            await session.delete(item)
        return "purged"

    async def _fail(
        self,
        job: ClaimedJob,
        summary: str,
        *,
        permanent: bool,
        error_category: str,
        retry_after_seconds: int | None = None,
    ) -> None:
        terminal = permanent or job.attempts >= job.max_attempts
        import_identity: tuple[UUID, UUID] | None = None
        import_mapping_revision: int | None = None
        import_preview_hash: str | None = None
        export_identity: tuple[UUID, UUID] | None = None
        restore_identity: tuple[UUID, UUID] | None = None
        catalogue_identity: UUID | None = None
        quick_publish_identity: UUID | None = None
        quick_publish_media_identity: UUID | None = None
        batch_publication_identity: UUID | None = None
        r7_recovery_identity: tuple[UUID, str] | None = None
        if terminal and job.kind in {"parse_import", "preview_import", "apply_import"}:
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                import_identity = (
                    UUID(str(payload["import_id"])),
                    UUID(str(payload["owner_user_id"])),
                )
                if job.kind == "preview_import":
                    import_mapping_revision = int(payload["mapping_revision"])
                elif job.kind == "apply_import":
                    candidate_hash = str(payload["preview_hash"])
                    if len(bytes.fromhex(candidate_hash)) != 32:
                        raise ValueError("invalid preview hash")
                    import_preview_hash = candidate_hash
            except InvalidTag, KeyError, TypeError, ValueError:
                import_identity = None
        if terminal and job.kind == "generate_export":
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                export_identity = (
                    UUID(str(payload["export_id"])),
                    UUID(str(payload["owner_user_id"])),
                )
            except InvalidTag, KeyError, TypeError, ValueError:
                export_identity = None
        if terminal and job.kind in {"inspect_restore", "apply_restore"}:
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                restore_identity = (
                    UUID(str(payload["restore_id"])),
                    UUID(str(payload["owner_user_id"])),
                )
            except InvalidTag, KeyError, TypeError, ValueError:
                restore_identity = None
        if terminal and job.kind in {"catalogue_ingest_batch", "catalogue_apply_record"}:
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                resource_key = "batch_id" if job.kind == "catalogue_ingest_batch" else "record_id"
                catalogue_identity = UUID(str(payload[resource_key]))
            except InvalidTag, KeyError, TypeError, ValueError:
                catalogue_identity = None
        if terminal and job.kind == "catalogue_media_quick_publish":
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                quick_publish_identity = UUID(str(payload["intent_id"]))
            except InvalidTag, KeyError, TypeError, ValueError:
                quick_publish_identity = None
        if terminal and job.kind == "process_catalogue_media":
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                quick_publish_media_identity = UUID(str(payload["catalogue_media_id"]))
            except InvalidTag, KeyError, TypeError, ValueError:
                quick_publish_media_identity = None
        if terminal and job.kind == BATCH_PUBLICATION_JOB_KIND:
            try:
                payload = decrypt_job_payload(
                    job.payload_encrypted, job_id=str(job.id), settings=self.settings
                )
                batch_publication_identity = UUID(str(payload["batch_id"]))
            except InvalidTag, KeyError, TypeError, ValueError:
                batch_publication_identity = None
        if terminal and job.kind in {R7G_CLEANUP_JOB_KIND, R7G_ROLLBACK_JOB_KIND}:
            try:
                if job.r7_authority_payload is None:
                    raise ValueError("missing R7 authority payload")
                payload = job.r7_authority_payload
                event_kind = str(payload["event_kind"])
                expected_kind = "cleanup" if job.kind == R7G_CLEANUP_JOB_KIND else "rollback"
                if event_kind != expected_kind:
                    raise ValueError("R7 recovery event kind mismatch")
                r7_recovery_identity = (UUID(str(payload["event_id"])), event_kind)
            except InvalidTag, KeyError, TypeError, ValueError:
                r7_recovery_identity = None
        artifact_to_delete: str | None = None
        async with self.sessions.begin() as session:
            updated = await fail_job(
                session,
                job=job,
                worker_id=self.worker_id,
                summary=summary,
                permanent=permanent,
                retry_after_seconds=retry_after_seconds,
            )
            if updated and terminal and import_identity is not None:
                await mark_import_terminal_failure(
                    session,
                    import_id=import_identity[0],
                    owner_user_id=import_identity[1],
                    job_kind=job.kind,
                    mapping_revision=import_mapping_revision,
                    preview_hash=import_preview_hash,
                )
            if updated and terminal and restore_identity is not None:
                await mark_restore_terminal_failure(
                    session,
                    restore_id=restore_identity[0],
                    owner_user_id=restore_identity[1],
                    job_kind=job.kind,
                )
            if updated and terminal and export_identity is not None:
                artifact_to_delete = await mark_export_terminal_failure(
                    session,
                    export_id=export_identity[0],
                    owner_user_id=export_identity[1],
                )
            if updated and terminal and catalogue_identity is not None:
                await mark_catalogue_job_terminal_failure(
                    session,
                    job_kind=job.kind,
                    resource_id=catalogue_identity,
                )
            if updated and terminal and quick_publish_media_identity is not None:
                quick_publish_identity = await session.scalar(
                    select(CatalogueMediaQuickPublishIntent.id).where(
                        CatalogueMediaQuickPublishIntent.catalogue_media_id
                        == quick_publish_media_identity
                    )
                )
        if updated and terminal and quick_publish_identity is not None:
            if job.kind == "process_catalogue_media":
                await mark_quick_publish_terminal(
                    self.sessions,
                    intent_id=quick_publish_identity,
                    status="failed",
                    error_code="CATALOGUE_QUICK_PUBLISH_PROCESSING_RETRIES_EXHAUSTED",
                )
            else:
                await mark_quick_publish_worker_failure(
                    self.sessions,
                    intent_id=quick_publish_identity,
                    error_code="CATALOGUE_QUICK_PUBLISH_WORKER_RETRIES_EXHAUSTED",
                )
        if updated and terminal and batch_publication_identity is not None:
            await mark_batch_publication_worker_failure(
                self.sessions,
                batch_id=batch_publication_identity,
                error_code="CATALOGUE_BATCH_WORKER_RETRIES_EXHAUSTED",
            )
        if updated and terminal and r7_recovery_identity is not None:
            await R7RecoveryService(
                self.sessions, self.storage, self.settings
            ).mark_terminal_failure(
                event_id=r7_recovery_identity[0],
                event_kind=r7_recovery_identity[1],
            )
        if artifact_to_delete is not None:
            try:
                await self.storage.delete(key=artifact_to_delete)
            except Exception:
                LOGGER.exception(
                    "terminal export artifact cleanup failed",
                    extra={
                        "event": "job.cleanup_failed",
                        "job_id": str(job.id),
                        "job_kind": job.kind,
                        "error_category": "storage_unavailable",
                    },
                )
        if updated:
            log = LOGGER.error if terminal else LOGGER.warning
            log(
                "job reached terminal failure" if terminal else "job retry scheduled",
                extra={
                    "event": "job.dead" if terminal else "job.retry_scheduled",
                    "job_id": str(job.id),
                    "job_kind": job.kind,
                    "worker_id": self.worker_id,
                    "attempt": job.attempts,
                    "max_attempts": job.max_attempts,
                    "error_category": error_category,
                },
            )

    async def run_forever(self, stop_event: asyncio.Event | None = None) -> None:
        """Poll until asked to drain, then finish the active job and stop."""

        stop = stop_event or asyncio.Event()
        async with self.sessions.begin() as session:
            await prune_operational_history(session, settings=self.settings)
            await register_worker(session, worker_id=self.worker_id)
        LOGGER.info(
            "worker started", extra={"event": "worker.started", "worker_id": self.worker_id}
        )

        async def heartbeat() -> None:
            loop = asyncio.get_running_loop()
            next_prune_at = loop.time() + OPERATIONAL_HISTORY_PRUNE_SECONDS
            while not stop.is_set():
                try:
                    await asyncio.wait_for(
                        stop.wait(), timeout=self.settings.worker_heartbeat_seconds
                    )
                except TimeoutError:
                    try:
                        async with self.sessions.begin() as session:
                            await update_worker_state(
                                session,
                                worker_id=self.worker_id,
                                state=WorkerState.RUNNING,
                            )
                            if loop.time() >= next_prune_at:
                                await prune_operational_history(session, settings=self.settings)
                                next_prune_at = loop.time() + OPERATIONAL_HISTORY_PRUNE_SECONDS
                    except Exception:
                        LOGGER.exception(
                            "worker heartbeat failed", extra={"worker_id": self.worker_id}
                        )
            try:
                async with self.sessions.begin() as session:
                    await update_worker_state(
                        session, worker_id=self.worker_id, state=WorkerState.DRAINING
                    )
                LOGGER.info(
                    "worker draining",
                    extra={"event": "worker.draining", "worker_id": self.worker_id},
                )
            except Exception:
                LOGGER.exception(
                    "worker draining heartbeat failed", extra={"worker_id": self.worker_id}
                )

        heartbeat_task = asyncio.create_task(heartbeat())
        try:
            while not stop.is_set():
                try:
                    worked = await self.run_once()
                except Exception:
                    # Missing migrations or a temporary database outage must not lose queued work.
                    LOGGER.exception("worker polling failed")
                    worked = False
                if not worked and not stop.is_set():
                    try:
                        await asyncio.wait_for(
                            stop.wait(), timeout=self.settings.worker_poll_seconds
                        )
                    except TimeoutError:
                        pass
        finally:
            stop.set()
            await heartbeat_task
            try:
                async with self.sessions.begin() as session:
                    await update_worker_state(
                        session, worker_id=self.worker_id, state=WorkerState.STOPPED
                    )
            except Exception:
                LOGGER.exception(
                    "worker stopped heartbeat failed", extra={"worker_id": self.worker_id}
                )
            LOGGER.info(
                "worker stopped", extra={"event": "worker.stopped", "worker_id": self.worker_id}
            )
