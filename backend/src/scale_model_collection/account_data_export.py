"""Versioned private Account Data Export generation."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.community_recommendations import IMPRESSION_RETENTION_DAYS
from scale_model_collection.config import Settings
from scale_model_collection.message_exchange_context import (
    EXCHANGE_CONTEXT_KIND,
    load_available_message_exchange_contexts,
)
from scale_model_collection.models import (
    AuditEvent,
    AuthorRecommendationPreference,
    BackgroundJob,
    CommunityContentReport,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolution,
    ExportJob,
    ExportStatus,
    InterestTerm,
    JobStatus,
    ModerationAppeal,
    Post,
    PostComment,
    PostImpression,
    PostReaction,
    PostViewerPreference,
    PublicProfile,
    PublicProfileStatus,
    SavedPost,
    User,
    UserBlock,
    UserInterestSignal,
    UserStatus,
)
from scale_model_collection.public_exchange import EligibleExchangeOffer
from scale_model_collection.security import encrypt_job_payload
from scale_model_collection.storage import ObjectStorage

ACCOUNT_DATA_EXPORT_FORMAT = "account-data-export"
ACCOUNT_DATA_EXPORT_VERSION = "1.4"


async def _database_now(session: AsyncSession) -> datetime:
    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


def _sha256(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.digest()


def _other_participant(
    conversation: DirectConversation,
    *,
    viewer_user_id: UUID,
) -> tuple[int, UUID | None]:
    if conversation.participant_1_user_id == viewer_user_id:
        return 1, conversation.participant_2_user_id
    if conversation.participant_2_user_id == viewer_user_id:
        return 2, conversation.participant_1_user_id
    raise ValueError("account export conversation is not requester-visible")


def _safe_identity(
    user_id: UUID | None,
    profiles: dict[UUID, PublicProfile],
) -> dict[str, object]:
    if user_id is None:
        return {"state": "deleted", "handle": None, "display_name": None}
    profile = profiles.get(user_id)
    if profile is None:
        return {"state": "unavailable", "handle": None, "display_name": None}
    return {
        "state": "available",
        "handle": profile.handle,
        "display_name": profile.display_name,
    }


def _safe_offer(offer: EligibleExchangeOffer) -> dict[str, object]:
    """Export only current X2-public facts; signed media grants are deliberately omitted."""

    return {
        "offer_id": str(offer.offer.id),
        "offered_at": offer.offer.created_at.isoformat(),
        "collector": {
            "handle": offer.profile.handle,
            "display_name": offer.profile.display_name,
        },
        "item": {
            "public_id": str(offer.item.id),
            "name": offer.item.name,
            "condition": offer.item.condition,
            "catalogue": {
                "id": str(offer.catalogue_item.id),
                "name": offer.catalogue_item.name,
                "manufacturer": offer.manufacturer.name,
                "brand": offer.brand.name if offer.brand else None,
                "series": offer.series.name if offer.series else None,
                "scale": offer.scale.display_name if offer.scale else None,
                "primary_image": None,
            },
        },
    }


async def _snapshot(
    sessions: async_sessionmaker[AsyncSession],
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> tuple[dict[str, object], datetime]:
    async with sessions() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            job = await session.scalar(
                select(ExportJob).where(
                    ExportJob.id == export_id,
                    ExportJob.owner_user_id == owner_user_id,
                    ExportJob.output_kind == "account_data",
                )
            )
            owner = await session.scalar(select(User).where(User.id == owner_user_id))
            if job is None or owner is None:
                raise ValueError("account export owner or job missing")
            snapshot_at = await _database_now(session)
            conversations = list(
                await session.scalars(
                    select(DirectConversation)
                    .where(
                        or_(
                            DirectConversation.participant_1_user_id == owner_user_id,
                            DirectConversation.participant_2_user_id == owner_user_id,
                        )
                    )
                    .order_by(DirectConversation.created_at, DirectConversation.id)
                )
            )
            conversation_ids = [row.id for row in conversations]
            messages = (
                list(
                    await session.scalars(
                        select(DirectMessage)
                        .where(DirectMessage.conversation_id.in_(conversation_ids))
                        .order_by(DirectMessage.conversation_id, DirectMessage.sequence_no)
                    )
                )
                if conversation_ids
                else []
            )
            other_ids = {
                other_id
                for conversation in conversations
                if (other_id := _other_participant(conversation, viewer_user_id=owner_user_id)[1])
                is not None
            }
            profiles = {
                profile.owner_user_id: profile
                for profile in await session.scalars(
                    select(PublicProfile)
                    .join(User, User.id == PublicProfile.owner_user_id)
                    .where(
                        PublicProfile.owner_user_id.in_(other_ids),
                        PublicProfile.status == PublicProfileStatus.ACTIVE,
                        User.status == UserStatus.ACTIVE,
                        User.deleted_at.is_(None),
                    )
                )
            }
            conversation_map = {row.id: row for row in conversations}
            available_context = await load_available_message_exchange_contexts(
                session,
                messages=messages,
                conversations=conversation_map,
            )
            messages_by_conversation: dict[UUID, list[DirectMessage]] = {}
            for message in messages:
                messages_by_conversation.setdefault(message.conversation_id, []).append(message)

            conversation_rows: list[dict[str, object]] = []
            for conversation in conversations:
                viewer_slot, other_id = _other_participant(
                    conversation,
                    viewer_user_id=owner_user_id,
                )
                exported_messages: list[dict[str, object]] = []
                for message in messages_by_conversation.get(conversation.id, []):
                    removed = message.moderation_removed_at is not None or message.body is None
                    context: dict[str, object] | None = None
                    if not removed and message.context_kind == EXCHANGE_CONTEXT_KIND:
                        current = available_context.get(message.id)
                        context = {
                            "kind": EXCHANGE_CONTEXT_KIND,
                            "state": "available" if current is not None else "unavailable",
                        }
                        if current is not None:
                            context["offer"] = _safe_offer(current)
                    exported_messages.append(
                        {
                            "id": str(message.id),
                            "sequence": message.sequence_no,
                            "sender": "self" if message.sender_slot == viewer_slot else "other",
                            "created_at": message.created_at.isoformat(),
                            "state": "removed" if removed else "available",
                            "body": None if removed else message.body,
                            "context": context,
                        }
                    )
                conversation_rows.append(
                    {
                        "id": str(conversation.id),
                        "created_at": conversation.created_at.isoformat(),
                        "updated_at": conversation.updated_at.isoformat(),
                        "last_message_at": conversation.last_message_at.isoformat(),
                        "other_participant": _safe_identity(other_id, profiles),
                        "messages": exported_messages,
                    }
                )

            blocks = list(
                await session.scalars(
                    select(UserBlock)
                    .where(UserBlock.blocker_user_id == owner_user_id)
                    .order_by(UserBlock.created_at, UserBlock.id)
                )
            )
            blocked_ids = {row.blocked_user_id for row in blocks}
            block_profiles = {
                profile.owner_user_id: profile
                for profile in await session.scalars(
                    select(PublicProfile)
                    .join(User, User.id == PublicProfile.owner_user_id)
                    .where(
                        PublicProfile.owner_user_id.in_(blocked_ids),
                        PublicProfile.status == PublicProfileStatus.ACTIVE,
                        User.status == UserStatus.ACTIVE,
                        User.deleted_at.is_(None),
                    )
                )
            }
            block_rows = [
                {
                    "created_at": row.created_at.isoformat(),
                    "blocked_collector": _safe_identity(row.blocked_user_id, block_profiles),
                }
                for row in blocks
            ]

            report_rows = list(
                (
                    await session.execute(
                        select(DirectMessageReport, DirectMessageReportResolution)
                        .outerjoin(
                            DirectMessageReportResolution,
                            DirectMessageReportResolution.direct_message_report_id
                            == DirectMessageReport.id,
                        )
                        .where(DirectMessageReport.reporter_user_id == owner_user_id)
                        .order_by(DirectMessageReport.created_at, DirectMessageReport.id)
                    )
                ).all()
            )
            reports = [
                {
                    "id": str(report.id),
                    "created_at": report.created_at.isoformat(),
                    "reason": str(report.reason),
                    "submitted_details": report.reporter_details,
                    "reported_message_id": (
                        str(report.direct_message_id) if report.direct_message_id else None
                    ),
                    "outcome": str(resolution.outcome) if resolution else None,
                    "resolved_at": resolution.created_at.isoformat() if resolution else None,
                }
                for report, resolution in report_rows
            ]

            posts = list(
                await session.scalars(
                    select(Post)
                    .where(Post.author_user_id == owner_user_id)
                    .order_by(Post.created_at, Post.id)
                )
            )
            comments = list(
                await session.scalars(
                    select(PostComment)
                    .where(PostComment.author_user_id == owner_user_id)
                    .order_by(PostComment.created_at, PostComment.id)
                )
            )
            reactions = list(
                await session.scalars(
                    select(PostReaction)
                    .where(PostReaction.user_id == owner_user_id)
                    .order_by(PostReaction.created_at, PostReaction.id)
                )
            )
            saves = list(
                await session.scalars(
                    select(SavedPost)
                    .where(SavedPost.user_id == owner_user_id)
                    .order_by(SavedPost.created_at, SavedPost.id)
                )
            )
            submitted_reviews = list(
                await session.scalars(
                    select(ModerationAppeal)
                    .where(ModerationAppeal.appellant_id == owner_user_id)
                    .order_by(ModerationAppeal.created_at, ModerationAppeal.id)
                )
            )
            community_reports = list(
                await session.scalars(
                    select(CommunityContentReport)
                    .where(CommunityContentReport.reporter_user_id == owner_user_id)
                    .order_by(CommunityContentReport.created_at, CommunityContentReport.id)
                )
            )
            interest_signals = list(
                (
                    await session.execute(
                        select(UserInterestSignal, InterestTerm)
                        .join(InterestTerm, InterestTerm.id == UserInterestSignal.term_id)
                        .where(UserInterestSignal.user_id == owner_user_id)
                        .order_by(
                            InterestTerm.namespace,
                            InterestTerm.kind,
                            InterestTerm.stable_key,
                            UserInterestSignal.source_kind,
                        )
                    )
                ).all()
            )
            post_preferences = list(
                await session.scalars(
                    select(PostViewerPreference)
                    .where(PostViewerPreference.viewer_user_id == owner_user_id)
                    .order_by(PostViewerPreference.created_at, PostViewerPreference.id)
                )
            )
            author_preferences = list(
                (
                    await session.execute(
                        select(AuthorRecommendationPreference, PublicProfile.handle)
                        .join(
                            PublicProfile,
                            PublicProfile.id
                            == AuthorRecommendationPreference.author_public_profile_id,
                        )
                        .where(AuthorRecommendationPreference.viewer_user_id == owner_user_id)
                        .order_by(
                            AuthorRecommendationPreference.created_at,
                            AuthorRecommendationPreference.id,
                        )
                    )
                ).all()
            )
            retained_impressions = (
                await session.execute(
                    select(
                        func.count(PostImpression.id),
                        func.min(PostImpression.observed_at),
                        func.max(PostImpression.observed_at),
                    ).where(PostImpression.viewer_user_id == owner_user_id)
                )
            ).one()

            return (
                {
                    "format": ACCOUNT_DATA_EXPORT_FORMAT,
                    "version": ACCOUNT_DATA_EXPORT_VERSION,
                    "generated_at": snapshot_at.isoformat(),
                    "account_profile": {
                        "account_name": owner.account_name,
                        "email": owner.email,
                        "preferred_locale": owner.preferred_locale,
                    },
                    "conversations": conversation_rows,
                    "outgoing_blocks": block_rows,
                    "submitted_direct_message_reports": reports,
                    "community": {
                        "posts": [
                            {
                                "id": str(row.id),
                                "audience": str(row.audience),
                                "state": (
                                    "moderation_removed"
                                    if row.moderation_removed_at is not None
                                    else "deleted"
                                    if row.deleted_at is not None
                                    else "available"
                                ),
                                "body": (
                                    row.body
                                    if row.deleted_at is None and row.moderation_removed_at is None
                                    else None
                                ),
                                "created_at": row.created_at.isoformat(),
                                "updated_at": row.updated_at.isoformat(),
                            }
                            for row in posts
                        ],
                        "comments": [
                            {
                                "id": str(row.id),
                                "post_id": str(row.post_id),
                                "parent_comment_id": (
                                    str(row.parent_comment_id) if row.parent_comment_id else None
                                ),
                                "state": (
                                    "moderation_removed"
                                    if row.moderation_removed_at is not None
                                    else "deleted"
                                    if row.deleted_at is not None
                                    else "available"
                                ),
                                "body": (
                                    row.body
                                    if row.deleted_at is None and row.moderation_removed_at is None
                                    else None
                                ),
                                "created_at": row.created_at.isoformat(),
                                "updated_at": row.updated_at.isoformat(),
                            }
                            for row in comments
                        ],
                        "reactions": [
                            {
                                "post_id": str(row.post_id),
                                "kind": str(row.kind),
                                "created_at": row.created_at.isoformat(),
                            }
                            for row in reactions
                        ],
                        "saved_posts": [
                            {
                                "post_id": str(row.post_id),
                                "saved_at": row.created_at.isoformat(),
                            }
                            for row in saves
                        ],
                        "submitted_reviews": [
                            {
                                "report_id": str(row.report_id),
                                "channel": row.channel,
                                "basis": row.basis,
                                "requested_at": row.created_at.isoformat(),
                                "decision": row.decision,
                                "explanation": row.explanation,
                                "decided_at": row.decided_at.isoformat()
                                if row.decided_at
                                else None,
                            }
                            for row in submitted_reviews
                        ],
                        "submitted_reports": [
                            {
                                "id": str(row.id),
                                "target_kind": row.target_kind,
                                "reason": row.reason,
                                "submitted_details": row.details,
                                "created_at": row.created_at.isoformat(),
                                "outcome": row.outcome,
                                "resolved_at": (
                                    row.resolved_at.isoformat() if row.resolved_at else None
                                ),
                            }
                            for row in community_reports
                        ],
                        "recommendation_profile": [
                            {
                                "term": {
                                    "namespace": term.namespace,
                                    "kind": term.kind,
                                    "stable_key": term.stable_key,
                                },
                                "source": signal.source_kind,
                                "evidence_count": signal.evidence_count,
                                "profile_version": signal.profile_version,
                            }
                            for signal, term in interest_signals
                        ],
                        "recommendation_preferences": {
                            "posts": [
                                {
                                    "post_id": str(row.post_id),
                                    "kind": str(row.kind),
                                    "created_at": row.created_at.isoformat(),
                                    "updated_at": row.updated_at.isoformat(),
                                }
                                for row in post_preferences
                            ],
                            "authors": [
                                {
                                    "handle": handle,
                                    "kind": str(row.kind),
                                    "created_at": row.created_at.isoformat(),
                                    "updated_at": row.updated_at.isoformat(),
                                }
                                for row, handle in author_preferences
                            ],
                        },
                        "recommendation_impressions": {
                            "retained_count": int(retained_impressions[0]),
                            "first_observed_at": (
                                retained_impressions[1].isoformat()
                                if retained_impressions[1]
                                else None
                            ),
                            "last_observed_at": (
                                retained_impressions[2].isoformat()
                                if retained_impressions[2]
                                else None
                            ),
                            "retention_days": IMPRESSION_RETENTION_DAYS,
                            "raw_events_included": False,
                        },
                    },
                },
                snapshot_at,
            )


async def generate_account_data_export(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> str:
    async with sessions.begin() as session:
        row = await session.scalar(
            select(ExportJob)
            .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
            .with_for_update()
        )
        if row is None:
            return "export-missing"
        if row.status == ExportStatus.READY:
            return "export-ready"
        if row.status in {ExportStatus.FAILED, ExportStatus.EXPIRED}:
            return "export-settled"
        if row.output_kind != "account_data":
            raise ValueError("export kind is not account data")
        row.status = ExportStatus.RUNNING
        row.error_code = None

    try:
        payload, snapshot_at = await _snapshot(
            sessions,
            export_id=export_id,
            owner_user_id=owner_user_id,
        )
    except ValueError:
        return "export-missing"

    with TemporaryDirectory(prefix="smc-account-data-export-") as directory:
        root = Path(directory)
        data_path = root / "account-data.json"
        archive_path = root / "account-data-export.zip"
        data_path.write_bytes(
            (
                json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            ).encode("utf-8")
        )
        data_digest = _sha256(data_path)
        manifest: dict[str, object] = {
            "format": ACCOUNT_DATA_EXPORT_FORMAT,
            "version": ACCOUNT_DATA_EXPORT_VERSION,
            "export_id": str(export_id),
            "snapshot_at": snapshot_at.isoformat(),
            "canonical_data": "account-data.json",
            "files": ["manifest.json", "account-data.json"],
            "file_integrity": {
                "account-data.json": {
                    "byte_size": data_path.stat().st_size,
                    "sha256": data_digest.hex(),
                }
            },
        }
        with zipfile.ZipFile(
            archive_path,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6,
        ) as archive:
            archive.write(data_path, "account-data.json")
            archive.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode(),
            )
        digest = _sha256(archive_path)
        storage_key = f"exports/{owner_user_id}/{export_id}/account-data-export.zip"
        await storage.put_path(key=storage_key, path=archive_path, content_type="application/zip")
        byte_size = archive_path.stat().st_size

    async with sessions.begin() as session:
        row = await session.scalar(
            select(ExportJob)
            .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
            .with_for_update()
        )
        if row is None:
            await storage.delete(key=storage_key)
            return "export-missing"
        if row.status == ExportStatus.READY:
            return "export-ready"
        ready_at = await _database_now(session)
        expires_at = ready_at + timedelta(hours=settings.export_retention_hours)
        row.status = ExportStatus.READY
        row.snapshot_at = snapshot_at
        row.storage_key = storage_key
        row.byte_size = byte_size
        row.sha256 = digest
        row.manifest_json = manifest
        row.warnings_json = []
        row.error_code = None
        row.expires_at = expires_at
        cleanup_id = UUID(bytes=hashlib.sha256(f"export-expiry:{export_id}".encode()).digest()[:16])
        session.add(
            BackgroundJob(
                id=cleanup_id,
                kind="expire_export",
                payload_encrypted=encrypt_job_payload(
                    {
                        "export_id": str(export_id),
                        "owner_user_id": str(owner_user_id),
                        "expires_at": expires_at.isoformat(),
                    },
                    job_id=str(cleanup_id),
                    settings=settings,
                ),
                idempotency_key=f"export-expiry:{export_id}:{expires_at.isoformat()}",
                status=JobStatus.QUEUED,
                attempts=0,
                max_attempts=settings.worker_max_attempts,
                run_after=expires_at,
            )
        )
        session.add(
            AuditEvent(
                actor_user_id=owner_user_id,
                target_user_id=owner_user_id,
                action="account_data_export.completed",
                resource_type="export_job",
                resource_id=row.id,
                request_id=None,
            )
        )
    return "export-created"
