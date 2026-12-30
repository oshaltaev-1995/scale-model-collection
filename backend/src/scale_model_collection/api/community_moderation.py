"""Private COMMUNITY-2 Post/comment report queue and resolution API."""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, func, or_, select

from scale_model_collection.api.community_posts import _storage
from scale_model_collection.api.moderation_auth import (
    ModerationAuth,
    ModerationUnsafeAuth,
)
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.community_reports import CommunityReportError, remove_report_target
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CommunityContentReport,
    CommunityReportMediaEvidence,
    CommunityReportOutcome,
    Post,
    PostComment,
    PublicProfile,
)
from scale_model_collection.moderation_eligibility import independent_report
from scale_model_collection.moderation_email import enqueue_removal_warning
from scale_model_collection.moderation_queue import PRIORITY_REASONS, ModerationQueueStatus
from scale_model_collection.report_subjects import hide_subject
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/moderation/community-reports", tags=["moderation"])
Storage = Annotated[ObjectStorage, Depends(_storage)]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResolveRequest(StrictRequest):
    outcome: Literal["no_action", "content_removed"]
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("empty note")
        return cleaned


class EvidenceMediaResponse(BaseModel):
    url: str
    media_type: str
    width: int
    height: int
    position: int
    expires_at: datetime


class CurrentTargetResponse(BaseModel):
    state: Literal["available", "deleted", "moderation_removed", "unavailable"]
    body: str | None
    author_handle: str | None
    author_display_name: str | None


class CommunityReportResponse(BaseModel):
    id: UUID
    source: Literal["user_report", "automated"]
    automated_rule: str | None
    target_kind: Literal[
        "post", "comment", "profile", "offer", "post_photo", "showcase_photo", "offer_photo"
    ]
    reason: str
    details: str | None
    reported_at: datetime
    reporter_present: bool
    evidence_body: str | None
    evidence_media: list[EvidenceMediaResponse]
    evidence_purge_after: datetime
    evidence_purged_at: datetime | None
    current_target: CurrentTargetResponse
    outcome: Literal["no_action", "content_removed"] | None
    moderator_note: str | None
    resolved_at: datetime | None


class CommunityReportPage(BaseModel):
    reports: list[CommunityReportResponse]
    next_cursor: str | None
    total: int


@dataclass(frozen=True)
class LoadedReport:
    report: CommunityContentReport
    current_target: Post | PostComment | None
    current_profile: PublicProfile | None
    evidence_media: list[CommunityReportMediaEvidence]


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _parse_report_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise auth_error("COMMUNITY_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc


def _cursor(created_at: datetime, report_id: UUID) -> str:
    raw = json.dumps([created_at.isoformat(), str(report_id)], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        payload = json.loads(
            base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        )
        created_at = datetime.fromisoformat(payload[0])
        report_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise ValueError
        return created_at, report_id
    except (ValueError, TypeError, IndexError, json.JSONDecodeError, binascii.Error) as exc:
        raise auth_error("COMMUNITY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from exc


async def _response(
    request: Request,
    storage: ObjectStorage,
    loaded: LoadedReport,
) -> CommunityReportResponse:
    # The live target and evidence rows are attached by `_load_reports`; this helper
    # only creates short-lived grants for the already-private evidence objects.
    report = loaded.report
    target = loaded.current_target
    profile = loaded.current_profile
    remaining = (report.evidence_purge_after - utcnow()).total_seconds()
    expired = report.evidence_purged_at is not None or remaining < 1
    evidence_rows = [] if expired else loaded.evidence_media
    grants = [
        await storage.create_read_grant(
            key=row.storage_key,
            expires_seconds=min(_settings(request).s3_read_grant_seconds, int(remaining)),
        )
        for row in evidence_rows
    ]
    state: Literal["available", "deleted", "moderation_removed", "unavailable"]
    if report.subject_id is not None and report.outcome == "content_removed":
        state = "moderation_removed"
        body = None
    elif target is None:
        state = "unavailable"
        body = None
    elif target.moderation_removed_at is not None:
        state = "moderation_removed"
        body = None
    elif target.deleted_at is not None or target.body is None:
        state = "deleted"
        body = None
    else:
        state = "available"
        body = target.body
    return CommunityReportResponse(
        id=report.id,
        source=report.source,
        automated_rule=report.automated_rule,
        target_kind=report.target_kind,
        reason=report.reason,
        details=None if expired else report.details,
        reported_at=report.created_at,
        reporter_present=report.reporter_user_id is not None,
        evidence_body=None if expired else report.evidence_body,
        evidence_media=[
            EvidenceMediaResponse(
                url=grant.url,
                media_type=row.media_type,
                width=row.width,
                height=row.height,
                position=row.position,
                expires_at=grant.expires_at,
            )
            for row, grant in zip(evidence_rows, grants, strict=True)
        ],
        evidence_purge_after=report.evidence_purge_after,
        evidence_purged_at=report.evidence_purged_at,
        current_target=CurrentTargetResponse(
            state=state,
            body=body,
            author_handle=profile.handle if profile is not None else None,
            author_display_name=profile.display_name if profile is not None else None,
        ),
        outcome=report.outcome,
        moderator_note=report.moderator_note,
        resolved_at=report.resolved_at,
    )


async def _load_reports(
    session: DBSession,
    *,
    queue_status: ModerationQueueStatus,
    cursor: str | None,
    limit: int,
    moderator_user_id: UUID,
    report_id: UUID | None = None,
) -> tuple[list[LoadedReport], int, bool]:
    predicates = [independent_report(CommunityContentReport, moderator_user_id)]
    if report_id is not None:
        predicates.append(CommunityContentReport.id == report_id)
    if queue_status in {"open", "priority"}:
        predicates.append(CommunityContentReport.resolved_at.is_(None))
        if queue_status == "priority":
            predicates.append(CommunityContentReport.reason.in_(PRIORITY_REASONS))
    elif queue_status == "resolved":
        predicates.append(CommunityContentReport.resolved_at.is_not(None))
    total = int(
        (
            await session.scalar(
                select(func.count()).select_from(CommunityContentReport).where(*predicates)
            )
        )
        or 0
    )
    before_created, before_id = _decode_cursor(cursor)
    if before_created is not None and before_id is not None:
        predicates.append(
            or_(
                CommunityContentReport.created_at < before_created,
                and_(
                    CommunityContentReport.created_at == before_created,
                    CommunityContentReport.id < before_id,
                ),
            )
        )
    reports = list(
        await session.scalars(
            select(CommunityContentReport)
            .where(*predicates)
            .order_by(CommunityContentReport.created_at.desc(), CommunityContentReport.id.desc())
            .limit(limit + 1)
        )
    )
    has_more = len(reports) > limit
    reports = reports[:limit]
    post_ids = {row.post_id for row in reports if row.post_id is not None}
    comment_ids = {row.comment_id for row in reports if row.comment_id is not None}
    posts = (
        {row.id: row for row in await session.scalars(select(Post).where(Post.id.in_(post_ids)))}
        if post_ids
        else {}
    )
    comments = (
        {
            row.id: row
            for row in await session.scalars(
                select(PostComment).where(PostComment.id.in_(comment_ids))
            )
        }
        if comment_ids
        else {}
    )
    profile_ids = {
        row.author_public_profile_id
        for row in posts.values()
        if row.author_public_profile_id is not None
    }
    profile_ids.update(
        row.author_public_profile_id
        for row in comments.values()
        if row.author_public_profile_id is not None
    )
    profiles = (
        {
            row.id: row
            for row in await session.scalars(
                select(PublicProfile).where(PublicProfile.id.in_(profile_ids))
            )
        }
        if profile_ids
        else {}
    )
    report_ids = [row.id for row in reports]
    evidence: dict[UUID, list[CommunityReportMediaEvidence]] = {}
    if report_ids:
        for row in await session.scalars(
            select(CommunityReportMediaEvidence)
            .where(CommunityReportMediaEvidence.report_id.in_(report_ids))
            .order_by(CommunityReportMediaEvidence.report_id, CommunityReportMediaEvidence.position)
        ):
            evidence.setdefault(row.report_id, []).append(row)
    loaded_reports: list[LoadedReport] = []
    for report in reports:
        target = (
            posts.get(report.post_id)
            if report.post_id is not None
            else comments.get(report.comment_id)
            if report.comment_id is not None
            else None
        )
        profile = (
            profiles.get(target.author_public_profile_id)
            if target is not None and target.author_public_profile_id is not None
            else None
        )
        loaded_reports.append(
            LoadedReport(
                report=report,
                current_target=target,
                current_profile=profile,
                evidence_media=evidence.get(report.id, []),
            )
        )
    return loaded_reports, total, has_more


@router.get("", response_model=CommunityReportPage)
async def list_community_reports(
    request: Request,
    _auth: ModerationAuth,
    session: DBSession,
    storage: Storage,
    queue_status: Annotated[ModerationQueueStatus, Query(alias="status")] = "open",
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CommunityReportPage:
    reports, total, has_more = await _load_reports(
        session,
        moderator_user_id=_auth.user.id,
        queue_status=queue_status,
        cursor=cursor,
        limit=limit,
    )
    return CommunityReportPage(
        reports=[await _response(request, storage, row) for row in reports],
        next_cursor=(
            _cursor(reports[-1].report.created_at, reports[-1].report.id) if has_more else None
        ),
        total=total,
    )


@router.get("/{report_id}", response_model=CommunityReportResponse)
async def get_community_report(
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    _auth: ModerationAuth,
    session: DBSession,
    storage: Storage,
) -> CommunityReportResponse:
    reports, _total, _has_more = await _load_reports(
        session,
        moderator_user_id=_auth.user.id,
        queue_status="all",
        cursor=None,
        limit=1,
        report_id=_parse_report_id(report_id),
    )
    if not reports:
        raise auth_error("COMMUNITY_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _response(request, storage, reports[0])


@router.post("/{report_id}/resolve", response_model=CommunityReportResponse)
async def resolve_community_report(
    payload: ResolveRequest,
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CommunityReportResponse:
    parsed_id = _parse_report_id(report_id)
    async with session.begin():
        report = await session.scalar(
            select(CommunityContentReport)
            .where(
                CommunityContentReport.id == parsed_id,
                independent_report(CommunityContentReport, auth.user.id),
            )
            .with_for_update()
        )
        if report is None:
            raise auth_error("COMMUNITY_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if report.resolved_at is not None:
            if report.outcome != payload.outcome:
                raise auth_error("MODERATION_CONFLICT", status.HTTP_409_CONFLICT)
        elif payload.outcome == CommunityReportOutcome.CONTENT_REMOVED.value:
            if report.subject_id is not None:
                try:
                    await hide_subject(session, report, _settings(request))
                except CommunityReportError as exc:
                    raise auth_error("MODERATION_TARGET_NOT_ACTIONABLE", 409) from exc
            await remove_report_target(
                session,
                report=report,
                moderator_user_id=auth.user.id,
                note=payload.note,
                settings=_settings(request),
            )
            await enqueue_removal_warning(session, _settings(request), report)
        else:
            report.outcome = CommunityReportOutcome.NO_ACTION.value
            report.moderator_user_id = auth.user.id
            report.moderator_note = payload.note
            report.resolved_at = utcnow()
        audit(
            session,
            action="community.report_resolved",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="community_content_report",
            resource_id=report.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"outcome": report.outcome, "source": report.source},
        )
    reports, _total, _has_more = await _load_reports(
        session,
        moderator_user_id=auth.user.id,
        queue_status="all",
        cursor=None,
        limit=1,
        report_id=parsed_id,
    )
    return await _response(request, storage, reports[0])
