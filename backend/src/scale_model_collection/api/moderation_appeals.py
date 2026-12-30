"""One private request per resolution, with an independent, append-only outcome."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, case, literal, or_, select, union_all
from sqlalchemy.sql import Select

from scale_model_collection.api.closed_alpha_auth import ParticipantAuth, ParticipantUnsafeAuth
from scale_model_collection.api.moderation_auth import (
    ModerationAuth,
    ModerationUnsafeAuth,
)
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.community_abuse import revoke_posting_restriction
from scale_model_collection.community_reports import CommunityReportError, remove_report_target
from scale_model_collection.config import Settings
from scale_model_collection.email import ModerationNotice
from scale_model_collection.models import (
    CommunityContentReport,
    CommunityPostingRestriction,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolution,
    DiscussionReport,
    DiscussionReportResolution,
    ModerationAppeal,
    Post,
    PostComment,
    PublicItemComment,
    PublicProfile,
    User,
    UserStatus,
)
from scale_model_collection.moderation_email import enqueue_moderation_email
from scale_model_collection.report_subjects import hide_subject
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1", tags=["moderation"])
Channel = Literal["community", "discussion", "direct_message", "restriction"]
Basis = Literal["wrong_target", "wrong_context", "missed_violation"]
Explanation = Literal["context_confirmed", "context_changed", "wrong_subject", "missing_evidence"]
Decision = Literal["upheld", "overturned", "insufficient_evidence"]


class AppealInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    basis: Basis


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Decision
    explanation: Explanation


class DecisionRow(BaseModel):
    report_id: UUID
    channel: Channel
    kind: str
    outcome: str
    resolved_at: datetime
    basis: Basis | None
    requested_at: datetime | None
    decision: Decision | None
    explanation: Explanation | None
    decided_at: datetime | None
    may_review: bool
    expires_at: datetime | None = None
    evidence_report_id: UUID | None = None
    reviewer_available: bool | None = None


def _cases(
    viewer: UUID, moderator: bool, channel: Channel | None = None, report_id: UUID | None = None
) -> Select[Any]:
    c = CommunityContentReport
    d = DiscussionReport
    r = DiscussionReportResolution
    m = DirectMessageReport
    mr = DirectMessageReportResolution
    chat = DirectConversation
    a = ModerationAppeal
    restriction = CommunityPostingRestriction
    cases = union_all(
        select(
            literal("community").label("channel"),
            c.id.label("report_id"),
            c.target_kind.label("kind"),
            c.outcome.label("outcome"),
            c.resolved_at.label("resolved_at"),
            c.reporter_user_id.label("reporter"),
            PublicProfile.owner_user_id.label("author"),
            c.moderator_user_id.label("moderator"),
        )
        .select_from(c)
        .outerjoin(PublicProfile, c.reported_author_public_profile_id == PublicProfile.id)
        .where(c.resolved_at.is_not(None)),
        select(
            literal("discussion"),
            d.id,
            literal("discussion"),
            r.outcome,
            r.created_at,
            d.reporter_user_id,
            PublicProfile.owner_user_id,
            r.moderator_user_id,
        )
        .select_from(d)
        .join(r, r.discussion_report_id == d.id)
        .outerjoin(PublicProfile, PublicProfile.id == d.reported_author_public_profile_id),
        select(
            literal("direct_message"),
            m.id,
            literal("direct_message"),
            mr.outcome,
            mr.created_at,
            m.reporter_user_id,
            case(
                (m.sender_slot == 1, chat.participant_1_user_id), else_=chat.participant_2_user_id
            ),
            mr.moderator_user_id,
        )
        .select_from(m)
        .join(mr, mr.direct_message_report_id == m.id)
        .outerjoin(DirectMessage, DirectMessage.id == m.direct_message_id)
        .outerjoin(chat, chat.id == DirectMessage.conversation_id),
        # A report can give rise to several restrictions. The id identifies the
        # exact intervention, independent of the original report's resolution.
        select(
            literal("restriction"),
            restriction.id,
            literal("restriction"),
            case(
                (restriction.revoked_at.is_not(None), "revoked"),
                (restriction.expires_at <= utcnow(), "expired"),
                else_="restricted",
            ),
            restriction.starts_at,
            d.reporter_user_id,
            restriction.user_id,
            restriction.imposed_by_user_id,
        )
        .select_from(restriction)
        .outerjoin(d, d.id == restriction.source_discussion_report_id),
    ).subquery()
    t = cases.c
    eligible = (
        and_(
            a.decision.is_(None),
            t.moderator.is_distinct_from(viewer),
            t.author.is_distinct_from(viewer),
            t.reporter.is_distinct_from(viewer),
            a.appellant_id.is_distinct_from(viewer),
        )
        if moderator
        else literal(False)
    )
    independent_reviewer = (
        select(User.id)
        .where(
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            or_(User.is_owner_admin.is_(True), User.is_site_admin.is_(True)),
            User.id.is_distinct_from(t.author),
            User.id.is_distinct_from(t.moderator),
            User.id.is_distinct_from(t.reporter),
        )
        .correlate(cases)
        .exists()
    )
    query = (
        select(
            t.report_id,
            t.channel,
            t.kind,
            t.outcome,
            t.resolved_at,
            a.basis,
            a.created_at.label("requested_at"),
            a.decision,
            a.explanation,
            a.decided_at,
            eligible.label("may_review"),
            t.author.label("_author_id"),
            restriction.expires_at.label("expires_at"),
            case((eligible, restriction.source_discussion_report_id)).label("evidence_report_id"),
            case(
                (and_(t.channel == "restriction", a.decision.is_(None)), independent_reviewer)
            ).label("reviewer_available"),
        )
        .select_from(cases)
        .outerjoin(restriction, and_(t.channel == "restriction", t.report_id == restriction.id))
        .join(a, and_(a.channel == t.channel, a.report_id == t.report_id), isouter=not moderator)
    )
    if not moderator:
        # A complainant sees a refusal, an author sees their removal. No reporter identity or evidence.
        query = query.where(
            or_(
                and_(t.outcome == "no_action", t.reporter == viewer),
                and_(t.outcome != "no_action", t.author == viewer),
            )
        )
    if channel is not None:
        query = query.where(t.channel == channel)
        if report_id is not None:
            query = query.where(t.report_id == report_id)
        elif channel == "restriction" and not moderator:
            # Show only current restrictions or decisions requested by this account.
            query = query.where(or_(t.outcome == "restricted", a.appellant_id == viewer))
    elif not moderator:
        query = query.where(t.channel != "restriction")
    return query.order_by(
        a.created_at.desc() if moderator else t.resolved_at.desc(), t.report_id.desc()
    )


async def _list(session: DBSession, query: Select[Any], offset: int) -> list[DecisionRow]:
    rows = await session.execute(query.offset(offset).limit(20))
    return [DecisionRow.model_validate(row) for row in rows.mappings()]


@router.get("/me/moderation-decisions")
async def own_decisions(
    auth: ParticipantAuth, session: DBSession, offset: int = Query(default=0, ge=0)
) -> list[DecisionRow]:
    return await _list(session, _cases(auth.user.id, False), offset)


@router.get("/me/posting-restrictions")
async def own_restrictions(
    auth: ParticipantAuth, session: DBSession, offset: int = Query(default=0, ge=0)
) -> list[DecisionRow]:
    return await _list(session, _cases(auth.user.id, False, "restriction"), offset)


@router.get("/moderation/appeals")
async def review_queue(
    auth: ModerationAuth,
    session: DBSession,
    closed: bool = False,
    offset: int = Query(default=0, ge=0),
) -> list[DecisionRow]:
    query = _cases(auth.user.id, True)
    return await _list(
        session,
        query.where(
            ModerationAppeal.decision.is_not(None)
            if closed
            else ModerationAppeal.decision.is_(None)
        ),
        offset,
    )


async def _one(
    session: DBSession, viewer: UUID, moderator: bool, channel: Channel, report_id: UUID
) -> DecisionRow:
    rows = await _list(session, _cases(viewer, moderator, channel, report_id), 0)
    if not rows:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", 404)
    return rows[0]


@router.post("/me/moderation-decisions/{channel}/{report_id}/appeal")
async def request_review(
    channel: Channel,
    report_id: UUID,
    payload: AppealInput,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> DecisionRow:
    async with session.begin():
        current = await _one(session, auth.user.id, False, channel, report_id)
        if current.basis:
            return current
        if channel == "community":
            await session.scalar(
                select(CommunityContentReport)
                .where(CommunityContentReport.id == report_id)
                .with_for_update()
            )
        elif channel == "discussion":
            await session.scalar(
                select(DiscussionReport).where(DiscussionReport.id == report_id).with_for_update()
            )
        elif channel == "restriction":
            await session.scalar(
                select(CommunityPostingRestriction.id)
                .where(
                    CommunityPostingRestriction.id == report_id,
                    CommunityPostingRestriction.user_id == auth.user.id,
                )
                .with_for_update()
            )
        else:
            await session.scalar(
                select(DirectMessageReport)
                .where(DirectMessageReport.id == report_id)
                .with_for_update()
            )
        current = await _one(session, auth.user.id, False, channel, report_id)
        if current.basis:
            return current
        if channel == "restriction":
            if current.outcome != "restricted":
                raise auth_error("MODERATION_CONFLICT", 409)
            if payload.basis == "missed_violation":
                raise auth_error("MODERATION_INCONSISTENT_VERDICT", 422)
        row = ModerationAppeal(
            id=uuid4(),
            channel=channel,
            report_id=report_id,
            appellant_id=auth.user.id,
            basis=payload.basis,
            created_at=utcnow(),
        )
        session.add(row)
        audit(
            session,
            action="moderation.appeal_requested",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="moderation_appeal",
            resource_id=row.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"channel": channel},
        )
        await session.flush()
        return await _one(session, auth.user.id, False, channel, report_id)


async def _reverse_refusal(
    session: DBSession, channel: Channel, report_id: UUID, reviewer: UUID, settings: Settings
) -> None:
    stale = auth_error("MODERATION_TARGET_NOT_ACTIONABLE", 409)
    if channel == "community":
        report = await session.get(CommunityContentReport, report_id, with_for_update=True)
        if not report or report.evidence_purged_at:
            raise stale
        if report.subject_id:
            try:
                await hide_subject(session, report, settings)
            except CommunityReportError as exc:
                raise stale from exc
        else:
            target: Post | PostComment | None = None
            if report.post_id:
                target = await session.get(Post, report.post_id, with_for_update=True)
            elif report.comment_id:
                target = await session.get(PostComment, report.comment_id, with_for_update=True)
            if (
                not target
                or target.deleted_at
                or target.moderation_removed_at
                or target.body != report.evidence_body
                or target.updated_at > report.evidence_created_at
            ):
                raise stale
            await remove_report_target(
                session,
                report=report,
                moderator_user_id=reviewer,
                note=None,
                settings=settings,
                record_decision=False,
            )
    elif channel == "discussion":
        discussion = await session.get(DiscussionReport, report_id, with_for_update=True)
        if not discussion or not discussion.reported_comment_id:
            raise stale
        comment = await session.get(
            PublicItemComment, discussion.reported_comment_id, with_for_update=True
        )
        if (
            not comment
            or comment.moderation_removed_at
            or comment.deleted_at
            or comment.body != discussion.reported_body_snapshot
        ):
            raise stale
        comment.moderation_removed_at = utcnow()
    else:
        dm = await session.get(DirectMessageReport, report_id, with_for_update=True)
        if not dm or dm.evidence_purged_at or not dm.direct_message_id:
            raise stale
        message = await session.get(DirectMessage, dm.direct_message_id, with_for_update=True)
        if not message or message.moderation_removed_at or message.body != dm.evidence_message_body:
            raise stale
        message.remove_attachment()
        message.body = None
        message.context_kind = None
        message.exchange_offer_id = None
        message.moderation_removed_at = utcnow()


@router.post("/moderation/appeals/{channel}/{report_id}/decide")
async def decide_review(
    channel: Channel,
    report_id: UUID,
    payload: ReviewInput,
    request: Request,
    auth: ModerationUnsafeAuth,
    session: DBSession,
) -> DecisionRow:
    async with session.begin():
        row = await session.scalar(
            select(ModerationAppeal)
            .where(ModerationAppeal.channel == channel, ModerationAppeal.report_id == report_id)
            .with_for_update()
        )
        if row is None:
            raise auth_error("MODERATION_REPORT_NOT_FOUND", 404)
        if row.decision is not None:
            raise auth_error("MODERATION_CONFLICT", 409)
        current = await _one(session, auth.user.id, True, channel, report_id)
        if not current.may_review:
            raise auth_error("MODERATION_REVIEW_CONFLICT", 403)
        allowed = {
            "upheld": {"context_confirmed"},
            "overturned": {"context_changed", "wrong_subject"},
            "insufficient_evidence": {"missing_evidence"},
        }
        if payload.explanation not in allowed[payload.decision]:
            raise auth_error("MODERATION_INCONSISTENT_VERDICT", 422)
        if payload.decision != "insufficient_evidence":
            if channel == "community":
                original = await session.get(
                    CommunityContentReport, report_id, with_for_update=True
                )
                if (
                    not original
                    or original.evidence_purged_at
                    or original.evidence_purge_after <= utcnow()
                ):
                    raise auth_error("MODERATION_EVIDENCE_EXPIRED", 409)
            if channel == "direct_message":
                dm = await session.get(DirectMessageReport, report_id, with_for_update=True)
                if (
                    not dm
                    or dm.evidence_purged_at
                    or (dm.evidence_purge_after and dm.evidence_purge_after <= utcnow())
                ):
                    raise auth_error("MODERATION_EVIDENCE_EXPIRED", 409)
        notice = {
            "upheld": ModerationNotice.UPHELD,
            "overturned": ModerationNotice.OVERTURNED,
            "insufficient_evidence": ModerationNotice.INSUFFICIENT,
        }[payload.decision]
        if channel == "restriction":
            restriction = await session.get(
                CommunityPostingRestriction, report_id, with_for_update=True
            )
            if restriction is None:
                raise auth_error("MODERATION_REPORT_NOT_FOUND", 404)
            if payload.decision != "insufficient_evidence" and (
                restriction.source_discussion_report_id is None
                or not await session.scalar(
                    select(DiscussionReport.reported_body_snapshot).where(
                        DiscussionReport.id == restriction.source_discussion_report_id
                    )
                )
            ):
                raise auth_error("MODERATION_EVIDENCE_EXPIRED", 409)
            if (
                payload.decision == "overturned"
                and restriction.revoked_at is None
                and restriction.expires_at > utcnow()
            ):
                notice = ModerationNotice.LIFTED
                await revoke_posting_restriction(
                    session, restriction_id=restriction.id, moderator_user_id=auth.user.id
                )
                audit(
                    session,
                    action="community_posting_restriction.revoked",
                    actor_user_id=auth.user.id,
                    target_user_id=restriction.user_id,
                    resource_type="community_posting_restriction",
                    resource_id=restriction.id,
                    request_id=getattr(request.state, "request_id", None),
                )
        if payload.decision == "overturned" and current.outcome == "no_action":
            # A role can change between the original decision and its appeal.
            # Inspect the live target under a lock before any punitive reversal.
            target_row = (
                (await session.execute(_cases(auth.user.id, True, channel, report_id)))
                .mappings()
                .one()
            )
            if target_row["_author_id"] and await session.scalar(
                select(User.is_owner_admin)
                .where(User.id == target_row["_author_id"])
                .with_for_update()
            ):
                raise auth_error("MODERATION_TARGET_NOT_ACTIONABLE", 409)
            await _reverse_refusal(
                session,
                channel,
                report_id,
                auth.user.id,
                cast(Settings, request.app.state.settings),
            )
            await enqueue_moderation_email(
                session,
                request.app.state.settings,
                recipient_id=target_row["_author_id"],
                notice=ModerationNotice.REMOVED_ON_REVIEW,
                event_id=row.id,
            )
        # Never republish a removed private message or restore withdrawn evidence.
        row.decision = payload.decision
        row.explanation = payload.explanation
        row.decided_at = utcnow()
        row.reviewer_id = auth.user.id
        await enqueue_moderation_email(
            session,
            request.app.state.settings,
            recipient_id=row.appellant_id,
            notice=notice,
            event_id=row.id,
        )
        audit(
            session,
            action="moderation.appeal_decided",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="moderation_appeal",
            resource_id=row.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"channel": channel, "decision": payload.decision},
        )
        await session.flush()
        return await _one(session, auth.user.id, True, channel, report_id)
