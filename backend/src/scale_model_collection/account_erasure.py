"""Host-authorized permanent account erasure with messaging-safe redaction."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from cryptography.exceptions import InvalidTag
from sqlalchemy import CursorResult, and_, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.erasure_journal import (
    ErasureJournal,
    ErasureJournalError,
    JournalConfiguration,
    S3ErasureJournal,
)
from scale_model_collection.models import (
    AccountDeletionRequest,
    AuditEvent,
    BackgroundJob,
    CollectionItem,
    CollectionItemExchangeOffer,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    ExportJob,
    ImportJob,
    JobStatus,
    Media,
    MediaDerivative,
    Post,
    PostComment,
    PostMedia,
    PostMediaDerivative,
    Session,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import decrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, build_object_storage
from scale_model_collection.sync_uploads import unclaimed_keys


class AccountErasureRefusedError(RuntimeError):
    """The exact permanent-erasure target or confirmation is invalid."""


@dataclass(frozen=True)
class AccountErasureResult:
    user_id: UUID
    conversations_redacted: int
    exchange_offers_deleted: int
    blocks_deleted: int
    report_identities_redacted: int
    jobs_cancelled: int
    private_objects_deleted: int
    posts_anonymized: int
    comments_anonymized: int
    already_erased: bool = False


@dataclass(frozen=True)
class JournaledAccountErasureResult:
    operation_id: UUID
    mandate_at: datetime
    erasure: AccountErasureResult


def require_erasure_confirmation(*, user_id: UUID, supplied: str) -> None:
    expected = f"ERASE:{user_id}"
    if supplied != expected:
        raise AccountErasureRefusedError(f"confirmation must equal {expected}")


async def _private_object_keys(session: AsyncSession, *, user_id: UUID) -> list[str]:
    keys = set(
        await session.scalars(
            select(Media.quarantine_storage_key).where(Media.owner_user_id == user_id)
        )
    )
    keys.update(
        key
        for key in await session.scalars(
            select(Media.original_storage_key).where(
                Media.owner_user_id == user_id,
                Media.original_storage_key.is_not(None),
            )
        )
        if key is not None
    )
    keys.update(
        await session.scalars(
            select(PostMedia.quarantine_storage_key).where(PostMedia.owner_user_id == user_id)
        )
    )
    keys.update(
        key
        for key in await session.scalars(
            select(PostMedia.original_storage_key).where(
                PostMedia.owner_user_id == user_id,
                PostMedia.original_storage_key.is_not(None),
            )
        )
        if key is not None
    )
    keys.update(
        await session.scalars(
            select(PostMediaDerivative.storage_key)
            .join(PostMedia, PostMedia.id == PostMediaDerivative.post_media_id)
            .where(PostMedia.owner_user_id == user_id)
        )
    )
    keys.update(
        await session.scalars(
            select(MediaDerivative.storage_key)
            .join(Media, Media.id == MediaDerivative.media_id)
            .where(Media.owner_user_id == user_id)
        )
    )
    keys.update(
        await session.scalars(
            select(ImportJob.source_storage_key).where(ImportJob.owner_user_id == user_id)
        )
    )
    keys.update(
        key
        for key in await session.scalars(
            select(ExportJob.storage_key).where(
                ExportJob.owner_user_id == user_id,
                ExportJob.storage_key.is_not(None),
            )
        )
        if key is not None
    )
    keys.update(await unclaimed_keys(session, user_id))
    return sorted(keys)


def _job_belongs_to_user(payload: dict[str, object], *, user: User) -> bool:
    identity_keys = {
        "owner_user_id",
        "submitter_user_id",
        "user_id",
        "actor_user_id",
        "recipient_user_id",
    }
    if any(str(payload.get(key, "")) == str(user.id) for key in identity_keys):
        return True
    return str(payload.get("recipient", "")).casefold() == user.email.casefold()


async def _cancel_user_jobs(
    session: AsyncSession,
    *,
    user: User,
    settings: Settings,
    erased_at: datetime,
) -> int:
    jobs = list(
        await session.scalars(
            select(BackgroundJob)
            .where(
                BackgroundJob.payload_encrypted.is_not(None),
                BackgroundJob.status.in_(
                    [JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.RETRY_WAIT]
                ),
            )
            .order_by(BackgroundJob.id)
            .with_for_update(skip_locked=True)
        )
    )
    cancelled = 0
    for job in jobs:
        try:
            payload = decrypt_job_payload(
                job.payload_encrypted or b"",
                job_id=str(job.id),
                settings=settings,
            )
        except InvalidTag, ValueError:
            continue
        if not _job_belongs_to_user(payload, user=user):
            continue
        job.status = JobStatus.DEAD
        job.payload_encrypted = None
        job.completed_at = erased_at
        job.lease_owner = None
        job.lease_token = None
        job.lease_expires_at = None
        job.last_error_summary = "ACCOUNT_ERASED"
        cancelled += 1
    return cancelled


async def ensure_account_recovery_window_elapsed(
    session: AsyncSession, *, user_id: UUID, now: datetime
) -> None:
    pending_until = await session.scalar(
        select(AccountDeletionRequest.purge_after).where(
            AccountDeletionRequest.user_id == user_id,
            AccountDeletionRequest.cancelled_at.is_(None),
            AccountDeletionRequest.purge_after > now,
        )
    )
    if pending_until is not None:
        raise AccountErasureRefusedError("account deletion recovery window is still active")


async def _prepare_erasure(
    sessions: async_sessionmaker[AsyncSession],
    *,
    user_id: UUID,
    settings: Settings,
    erased_at: datetime,
) -> tuple[list[str], int] | None:
    async with sessions.begin() as session:
        user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
        if user is None:
            return None
        await ensure_account_recovery_window_elapsed(session, user_id=user_id, now=erased_at)
        user.status = UserStatus.DISABLED
        user.deleted_at = user.deleted_at or erased_at
        await session.execute(
            update(Session)
            .where(Session.user_id == user_id, Session.revoked_at.is_(None))
            .values(revoked_at=erased_at)
        )
        jobs_cancelled = await _cancel_user_jobs(
            session,
            user=user,
            settings=settings,
            erased_at=erased_at,
        )
        keys = await _private_object_keys(session, user_id=user_id)
    return keys, jobs_cancelled


async def _erase_database_state(
    sessions: async_sessionmaker[AsyncSession],
    *,
    user_id: UUID,
    erased_at: datetime,
    operator_label: str,
    reason: str,
    jobs_cancelled: int,
    private_objects_deleted: int,
) -> AccountErasureResult:
    async with sessions.begin() as session:
        user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
        if user is None:
            return AccountErasureResult(
                user_id=user_id,
                conversations_redacted=0,
                exchange_offers_deleted=0,
                blocks_deleted=0,
                report_identities_redacted=0,
                jobs_cancelled=jobs_cancelled,
                private_objects_deleted=private_objects_deleted,
                posts_anonymized=0,
                comments_anonymized=0,
                already_erased=True,
            )
        if user.status != UserStatus.DISABLED or user.deleted_at is None:
            raise AccountErasureRefusedError("account must be disabled before permanent erasure")

        conversations = list(
            await session.scalars(
                select(DirectConversation)
                .where(
                    or_(
                        DirectConversation.participant_1_user_id == user_id,
                        DirectConversation.participant_2_user_id == user_id,
                    )
                )
                .order_by(DirectConversation.id)
                .with_for_update()
            )
        )
        sender_conditions = []
        for conversation in conversations:
            if conversation.participant_1_user_id == user_id:
                sender_conditions.append(
                    and_(
                        DirectMessage.conversation_id == conversation.id,
                        DirectMessage.sender_slot == 1,
                    )
                )
                conversation.participant_1_user_id = None
                conversation.participant_1_erased_at = erased_at
            if conversation.participant_2_user_id == user_id:
                sender_conditions.append(
                    and_(
                        DirectMessage.conversation_id == conversation.id,
                        DirectMessage.sender_slot == 2,
                    )
                )
                conversation.participant_2_user_id = None
                conversation.participant_2_erased_at = erased_at

        report_identities_redacted = 0
        if sender_conditions:
            message_ids = select(DirectMessage.id).where(or_(*sender_conditions))
            report_result = cast(
                CursorResult[Any],
                await session.execute(
                    update(DirectMessageReport)
                    .where(DirectMessageReport.direct_message_id.in_(message_ids))
                    .values(
                        evidence_sender_handle=None,
                        evidence_sender_display_name=None,
                    )
                ),
            )
            report_identities_redacted = int(report_result.rowcount or 0)

        offer_result = cast(
            CursorResult[Any],
            await session.execute(
                delete(CollectionItemExchangeOffer).where(
                    CollectionItemExchangeOffer.owner_user_id == user_id
                )
            ),
        )
        posts_result = cast(
            CursorResult[Any],
            await session.execute(
                update(Post)
                .where(Post.author_user_id == user_id)
                .values(
                    author_user_id=None,
                    author_public_profile_id=None,
                    author_erased_at=erased_at,
                )
            ),
        )
        comments_result = cast(
            CursorResult[Any],
            await session.execute(
                update(PostComment)
                .where(PostComment.author_user_id == user_id)
                .values(
                    author_user_id=None,
                    author_public_profile_id=None,
                    author_erased_at=erased_at,
                )
            ),
        )
        await session.execute(
            update(PostMedia)
            .where(PostMedia.owner_user_id == user_id)
            .values(deleted_at=erased_at, objects_deleted_at=erased_at)
        )
        # Delete physical items before their parent collections. PostgreSQL cannot
        # otherwise order the simultaneous user -> collection and user -> item
        # cascades around the composite ownership invariant reliably.
        await session.execute(delete(CollectionItem).where(CollectionItem.owner_user_id == user_id))
        block_result = cast(
            CursorResult[Any],
            await session.execute(
                delete(UserBlock).where(
                    or_(
                        UserBlock.blocker_user_id == user_id,
                        UserBlock.blocked_user_id == user_id,
                    )
                )
            ),
        )
        await session.flush()
        await session.delete(user)
        session.add(
            AuditEvent(
                actor_user_id=None,
                target_user_id=user_id,
                action="account.permanently_erased",
                resource_type="user",
                resource_id=user_id,
                request_id=None,
                metadata_json={
                    "operator_label": operator_label,
                    "reason": reason,
                    "conversations_redacted": len(conversations),
                    "exchange_offers_deleted": int(offer_result.rowcount or 0),
                    "blocks_deleted": int(block_result.rowcount or 0),
                    "report_identities_redacted": report_identities_redacted,
                    "jobs_cancelled": jobs_cancelled,
                    "private_objects_deleted": private_objects_deleted,
                    "posts_anonymized": int(posts_result.rowcount or 0),
                    "comments_anonymized": int(comments_result.rowcount or 0),
                },
            )
        )
        return AccountErasureResult(
            user_id=user_id,
            conversations_redacted=len(conversations),
            exchange_offers_deleted=int(offer_result.rowcount or 0),
            blocks_deleted=int(block_result.rowcount or 0),
            report_identities_redacted=report_identities_redacted,
            jobs_cancelled=jobs_cancelled,
            private_objects_deleted=private_objects_deleted,
            posts_anonymized=int(posts_result.rowcount or 0),
            comments_anonymized=int(comments_result.rowcount or 0),
        )


async def permanently_erase_account(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    user_id: UUID,
    confirmation: str,
    operator_label: str,
    reason: str,
    now: datetime | None = None,
) -> AccountErasureResult:
    """Disable, clean private objects, and atomically remove one exact account."""

    require_erasure_confirmation(user_id=user_id, supplied=confirmation)
    if not operator_label.strip() or not reason.strip():
        raise AccountErasureRefusedError("operator and reason are required")
    erased_at = now or utcnow()
    prepared = await _prepare_erasure(
        sessions,
        user_id=user_id,
        settings=settings,
        erased_at=erased_at,
    )
    if prepared is None:
        return AccountErasureResult(
            user_id=user_id,
            conversations_redacted=0,
            exchange_offers_deleted=0,
            blocks_deleted=0,
            report_identities_redacted=0,
            jobs_cancelled=0,
            private_objects_deleted=0,
            posts_anonymized=0,
            comments_anonymized=0,
            already_erased=True,
        )
    keys, jobs_cancelled = prepared
    for key in keys:
        await storage.delete(key=key)
    return await _erase_database_state(
        sessions,
        user_id=user_id,
        erased_at=erased_at,
        operator_label=operator_label.strip()[:64],
        reason=reason.strip()[:500],
        jobs_cancelled=jobs_cancelled,
        private_objects_deleted=len(keys),
    )


async def journaled_permanently_erase_account(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    journal: ErasureJournal,
    *,
    user_id: UUID,
    confirmation: str,
    operator_label: str,
    reason: str,
    operation_id: UUID,
    now: datetime | None = None,
) -> JournaledAccountErasureResult:
    """Persist and verify the independent mandate before any local destructive work."""

    require_erasure_confirmation(user_id=user_id, supplied=confirmation)
    if not operator_label.strip() or not reason.strip():
        raise AccountErasureRefusedError("operator and reason are required")
    mandate_at = now or utcnow()
    existing_mandate = await journal.get(operation_id=operation_id)
    async with sessions() as session:
        target_exists = await session.scalar(select(User.id).where(User.id == user_id)) is not None
        await ensure_account_recovery_window_elapsed(session, user_id=user_id, now=mandate_at)
    if existing_mandate is None and not target_exists:
        raise AccountErasureRefusedError("account does not exist and no matching mandate exists")
    mandate = await journal.append(
        operation_id=operation_id,
        user_id=user_id,
        mandated_at=existing_mandate.mandated_at if existing_mandate is not None else mandate_at,
    )
    if mandate.user_id != user_id:
        raise AccountErasureRefusedError("journal operation targets a different account")
    erasure = await permanently_erase_account(
        sessions,
        storage,
        settings,
        user_id=user_id,
        confirmation=confirmation,
        operator_label=operator_label,
        reason=reason,
        now=mandate.mandated_at,
    )
    return JournaledAccountErasureResult(
        operation_id=operation_id,
        mandate_at=mandate.mandated_at,
        erasure=erasure,
    )


async def _main_async(arguments: argparse.Namespace) -> int:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        journal = S3ErasureJournal(JournalConfiguration.from_environment())
        await journal.verify_bucket_contract()
        operation_id = UUID(arguments.operation_id)
        result = await journaled_permanently_erase_account(
            database.sessions,
            build_object_storage(settings),
            settings,
            journal,
            user_id=UUID(arguments.user_id),
            confirmation=arguments.confirm,
            operator_label=arguments.operator,
            reason=arguments.reason,
            operation_id=operation_id,
        )
        print(json.dumps(asdict(result), default=str, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Permanently erase one exact account")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--confirm", required=True)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument(
        "--operation-id",
        required=True,
        help="stable operator-generated UUID reused for every retry",
    )
    try:
        return asyncio.run(_main_async(parser.parse_args()))
    except (AccountErasureRefusedError, ErasureJournalError, ValueError) as exc:
        print(f"account erasure failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
