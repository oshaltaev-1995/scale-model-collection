"""Typed Community Post/comment reports with bounded durable moderation evidence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.api.community_posts import _enqueue_job
from scale_model_collection.community_abuse import enforce_community_interaction
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    BackgroundJob,
    CommunityAbuseEventType,
    CommunityContentReport,
    CommunityReportMediaEvidence,
    CommunityReportOutcome,
    CommunityReportSource,
    JobStatus,
    Post,
    PostComment,
    PostInterestTerm,
    PostLinkedObject,
    PostMedia,
    PostMediaDerivative,
)
from scale_model_collection.moderation_eligibility import protected_owner
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage

EVIDENCE_RETENTION = timedelta(days=90)
AUTOMATED_REVIEW_RULES = frozenset(
    {
        "delete_recreate_loop",
        "link_flood",
        "low_information",
        "provider_review",
        "similar_content_flood",
        "repeated_link_campaign",
        "cross_post_repetition",
    }
)


class CommunityReportError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ReportCreationResult:
    report: CommunityContentReport
    created: bool


def _schedule_evidence_purge(
    session: AsyncSession,
    *,
    report: CommunityContentReport,
    settings: Settings,
) -> None:
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind="purge_community_report_evidence",
            payload_encrypted=encrypt_job_payload(
                {
                    "community_report_id": str(report.id),
                    "purge_after": report.evidence_purge_after.isoformat(),
                },
                job_id=str(job_id),
                settings=settings,
            ),
            idempotency_key=f"community-report-evidence-purge:{report.id}",
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=report.evidence_purge_after,
        )
    )


async def create_automated_review(
    session: AsyncSession,
    settings: Settings,
    *,
    target_kind: str,
    post: Post,
    comment: PostComment | None,
    rule: str,
) -> ReportCreationResult:
    """Queue bounded deterministic evidence without implying a policy violation."""

    if rule not in AUTOMATED_REVIEW_RULES:
        raise ValueError("unsupported automated Community review rule")
    target_id = comment.id if comment is not None else post.id
    existing = await session.scalar(
        select(CommunityContentReport).where(
            CommunityContentReport.source == CommunityReportSource.AUTOMATED.value,
            CommunityContentReport.resolved_at.is_(None),
            (
                CommunityContentReport.comment_id == target_id
                if comment is not None
                else CommunityContentReport.post_id == target_id
            ),
        )
    )
    if existing is not None:
        return ReportCreationResult(existing, False)
    evidence_body = comment.body if comment is not None else post.body
    if evidence_body is None:
        raise CommunityReportError("COMMUNITY_REPORT_TARGET_UNAVAILABLE")
    now = utcnow()
    report = CommunityContentReport(
        id=uuid4(),
        reporter_user_id=None,
        source=CommunityReportSource.AUTOMATED.value,
        automated_rule=rule,
        target_kind=target_kind,
        post_id=post.id if comment is None else None,
        comment_id=comment.id if comment is not None else None,
        reported_author_public_profile_id=(
            comment.author_public_profile_id
            if comment is not None
            else post.author_public_profile_id
        ),
        reason="harassment_or_abuse" if rule == "provider_review" else "spam",
        details=None,
        evidence_body=evidence_body,
        evidence_created_at=now,
        evidence_purge_after=now + EVIDENCE_RETENTION,
    )
    session.add(report)
    await session.flush()
    _schedule_evidence_purge(session, report=report, settings=settings)
    return ReportCreationResult(report, True)


async def create_community_report(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    reporter_user_id: UUID,
    target_kind: str,
    post: Post,
    comment: PostComment | None,
    reason: str,
    details: str | None,
) -> ReportCreationResult:
    target_author_id = comment.author_user_id if comment is not None else post.author_user_id
    target_profile_id = (
        comment.author_public_profile_id if comment is not None else post.author_public_profile_id
    )
    target_id = comment.id if comment is not None else post.id
    if (
        target_author_id is None
        or target_author_id == reporter_user_id
        or await protected_owner(session, target_author_id)
    ):
        raise CommunityReportError("COMMUNITY_REPORT_FORBIDDEN")
    existing = await session.scalar(
        select(CommunityContentReport).where(
            CommunityContentReport.reporter_user_id == reporter_user_id,
            (
                CommunityContentReport.comment_id == target_id
                if comment is not None
                else CommunityContentReport.post_id == target_id
            ),
        )
    )
    if existing is not None:
        return ReportCreationResult(existing, False)
    evidence_body = comment.body if comment is not None else post.body
    if evidence_body is None:
        raise CommunityReportError("COMMUNITY_REPORT_TARGET_UNAVAILABLE")
    await enforce_community_interaction(
        session,
        user_id=reporter_user_id,
        event_type=CommunityAbuseEventType.COMMUNITY_CONTENT_REPORT_CREATED,
    )
    now = utcnow()
    report = CommunityContentReport(
        id=uuid4(),
        reporter_user_id=reporter_user_id,
        target_kind=target_kind,
        post_id=post.id if comment is None else None,
        comment_id=comment.id if comment is not None else None,
        reported_author_public_profile_id=target_profile_id,
        reason=reason,
        details=details,
        evidence_body=evidence_body,
        evidence_created_at=now,
        evidence_purge_after=now + EVIDENCE_RETENTION,
    )
    session.add(report)
    await session.flush()
    if comment is None:
        media_rows = (
            await session.execute(
                select(PostMedia, PostMediaDerivative)
                .join(
                    PostMediaDerivative,
                    (PostMediaDerivative.post_media_id == PostMedia.id)
                    & (PostMediaDerivative.kind == "gallery"),
                )
                .where(
                    PostMedia.post_id == post.id,
                    PostMedia.deleted_at.is_(None),
                    PostMedia.processing_status == "ready",
                )
                .order_by(PostMedia.sort_order, PostMedia.id)
            )
        ).all()
        copied: list[str] = []
        try:
            for position, (_media, derivative) in enumerate(media_rows):
                key = f"community/moderation-evidence/{report.id}/{position}.webp"
                await storage.copy(source_key=derivative.storage_key, destination_key=key)
                copied.append(key)
                session.add(
                    CommunityReportMediaEvidence(
                        report_id=report.id,
                        storage_key=key,
                        media_type=derivative.media_type,
                        byte_size=derivative.byte_size,
                        width=derivative.width,
                        height=derivative.height,
                        position=position,
                    )
                )
        except Exception:
            for key in copied:
                await storage.delete(key=key)
            raise
    _schedule_evidence_purge(session, report=report, settings=settings)
    return ReportCreationResult(report, True)


async def remove_report_target(
    session: AsyncSession,
    *,
    report: CommunityContentReport,
    moderator_user_id: UUID,
    note: str | None,
    settings: Settings,
    record_decision: bool = True,
) -> None:
    now = utcnow()
    if report.post_id is not None:
        post = await session.scalar(select(Post).where(Post.id == report.post_id).with_for_update())
        if post is not None and post.moderation_removed_at is None:
            post.body = None
            post.moderation_removed_at = now
            post.edited_at = None
            await session.execute(
                delete(PostLinkedObject).where(PostLinkedObject.post_id == post.id)
            )
            await session.execute(
                delete(PostInterestTerm).where(PostInterestTerm.post_id == post.id)
            )
            media = list(
                await session.scalars(
                    select(PostMedia)
                    .where(PostMedia.post_id == post.id, PostMedia.deleted_at.is_(None))
                    .with_for_update()
                )
            )
            for item in media:
                item.deleted_at = now
                if item.owner_user_id is not None:
                    _enqueue_job(
                        session,
                        kind="delete_post_media_objects",
                        idempotency_key=f"post-media-delete:{item.id}:{now.isoformat()}",
                        payload={
                            "post_media_id": str(item.id),
                            "owner_user_id": str(item.owner_user_id),
                            "deleted_at": now.isoformat(),
                        },
                        run_after=now,
                        settings=settings,
                    )
    elif report.comment_id is not None:
        comment = await session.scalar(
            select(PostComment).where(PostComment.id == report.comment_id).with_for_update()
        )
        if comment is not None and comment.moderation_removed_at is None:
            comment.body = None
            comment.moderation_removed_at = now
            comment.edited_at = None
    if not record_decision:
        return
    report.outcome = CommunityReportOutcome.CONTENT_REMOVED.value
    report.moderator_user_id = moderator_user_id
    report.moderator_note = note
    report.resolved_at = now


async def purge_community_report_evidence(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    report_id: UUID,
    expected_purge_after: datetime,
) -> str:
    async with sessions() as session:
        report = await session.get(CommunityContentReport, report_id)
        if report is None:
            return "community-report-missing"
        if report.evidence_purged_at is not None:
            return "community-report-evidence-purged"
        if report.evidence_purge_after != expected_purge_after:
            return "stale-community-report-purge"
        if report.retention_hold_at is not None and report.retention_hold_released_at is None:
            return "community-report-evidence-held"
        if report.evidence_purge_after > utcnow():
            raise CommunityReportError("COMMUNITY_REPORT_PURGE_NOT_DUE")
        keys = list(
            await session.scalars(
                select(CommunityReportMediaEvidence.storage_key).where(
                    CommunityReportMediaEvidence.report_id == report.id
                )
            )
        )
    for key in keys:
        await storage.delete(key=key)
    async with sessions.begin() as session:
        report = await session.scalar(
            select(CommunityContentReport)
            .where(CommunityContentReport.id == report_id)
            .with_for_update()
        )
        if report is None or report.evidence_purged_at is not None:
            return "community-report-evidence-purged"
        if report.retention_hold_at is not None and report.retention_hold_released_at is None:
            return "community-report-evidence-held"
        report.evidence_body = None
        report.evidence_purged_at = utcnow()
        await session.execute(
            delete(CommunityReportMediaEvidence).where(
                CommunityReportMediaEvidence.report_id == report.id
            )
        )
    return "community-report-evidence-purged"
