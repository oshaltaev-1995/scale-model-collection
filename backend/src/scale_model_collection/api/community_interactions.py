"""COMMUNITY-2 reactions, discussion, saves, reports, and current-safe projections."""

from __future__ import annotations

import base64
import binascii
import json
import unicodedata
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.closed_alpha_auth import (
    OptionalParticipantAuth,
    ParticipantAuth,
    ParticipantUnsafeAuth,
)
from scale_model_collection.api.community_posts import (
    PostAuthorResponse,
    PostResponse,
    Storage,
    _can_read_post,
    _neutral_not_found,
    _post_context,
    _project_posts,
    _settings,
    _write_error,
)
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.auth import (
    DBSession,
    audit,
    auth_error,
)
from scale_model_collection.community_abuse import (
    CommunityPostingRestrictedError,
    CommunityRateLimitedError,
    enforce_community_interaction,
    record_community_delete_event,
)
from scale_model_collection.community_reports import (
    CommunityReportError,
    create_automated_review,
    create_community_report,
)
from scale_model_collection.community_trust import (
    PUBLIC_TEXT_REVIEWER,
    CommunityContentKind,
    CommunityModerationDecision,
    assess_community_submission,
)
from scale_model_collection.models import (
    CommunityAbuseEventType,
    CommunityReportTargetKind,
    Notification,
    NotificationType,
    Post,
    PostAudience,
    PostComment,
    PostReaction,
    PostReactionKind,
    PublicProfile,
    PublicProfileStatus,
    SavedPost,
    User,
    UserBlock,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.report_subjects import submit_subject
from scale_model_collection.saved_posts import (
    readable_saved_post_contexts,
    remove_saved_post_for_post,
    save_saved_post,
    saved_post_contexts,
)
from scale_model_collection.saved_posts import (
    remove_saved_post as remove_saved_post_relationship,
)
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/community", tags=["community-interactions"])
COMMENT_BODY_MAX_LENGTH = 2000


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clean_text(value: str, *, maximum: int) -> str:
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > maximum:
        raise ValueError("invalid text")
    if any(
        character not in {"\n", "\t"} and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise ValueError("invalid text")
    return cleaned


class CommentCreate(StrictRequest):
    body: str = Field(min_length=1, max_length=COMMENT_BODY_MAX_LENGTH)
    parent_comment_id: UUID | None = None

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str) -> str:
        return _clean_text(value, maximum=COMMENT_BODY_MAX_LENGTH)


class CommentUpdate(StrictRequest):
    expected_updated_at: datetime
    body: str = Field(min_length=1, max_length=COMMENT_BODY_MAX_LENGTH)

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str) -> str:
        return _clean_text(value, maximum=COMMENT_BODY_MAX_LENGTH)


class CommentResponse(BaseModel):
    id: UUID
    post_id: UUID
    parent_comment_id: UUID | None
    author: PostAuthorResponse
    state: Literal["available", "deleted", "moderation_removed"]
    body: str | None
    created_at: datetime
    updated_at: datetime
    edited_at: datetime | None
    is_owner: bool
    can_report: bool


class CommentPage(BaseModel):
    items: list[CommentResponse]
    next_cursor: str | None


class ReactionState(BaseModel):
    viewer_reacted: bool
    reaction_count: int


class SavedState(BaseModel):
    viewer_saved: bool
    saved_id: UUID | None


class SavedPostEntry(BaseModel):
    saved_id: UUID
    saved_at: datetime
    available: bool
    post: PostResponse | None


class SavedPostPage(BaseModel):
    items: list[SavedPostEntry]
    next_cursor: str | None


class ReportCreate(StrictRequest):
    reason: Literal[
        "spam",
        "harassment_or_abuse",
        "hate_or_discrimination",
        "privacy_or_personal_information",
        "other",
    ]
    details: str | None = Field(default=None, max_length=1000)

    @field_validator("details")
    @classmethod
    def clean_details(cls, value: str | None) -> str | None:
        return _clean_text(value, maximum=1000) if value is not None else None

    @model_validator(mode="after")
    def require_other_details(self) -> ReportCreate:
        if self.reason == "other" and self.details is None:
            raise ValueError("details are required for other")
        return self


class ReportCreated(BaseModel):
    report_id: UUID
    created: bool


def _cursor(row_created_at: datetime, row_id: UUID) -> str:
    raw = json.dumps([row_created_at.isoformat(), str(row_id)], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        payload = json.loads(
            base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        )
        created_at = datetime.fromisoformat(payload[0])
        row_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise ValueError
        return created_at, row_id
    except (ValueError, TypeError, IndexError, json.JSONDecodeError, binascii.Error) as exc:
        raise auth_error("COMMUNITY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from exc


def _reject_unsafe_comment(request: Request, *, rule: str) -> Exception:
    request.app.state.logger.warning(
        "community submission rejected",
        extra={
            "event": "community_submission_rejected",
            "operation": "comment",
            "error_category": rule,
        },
    )
    if rule == "duplicate_content":
        return auth_error("COMMUNITY_COMMENT_DUPLICATE", status.HTTP_409_CONFLICT)
    return auth_error("COMMUNITY_CONTENT_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT)


async def _readable_post(
    session: AsyncSession, *, post_id: UUID, viewer_user_id: UUID | None
) -> tuple[Post, PublicProfile | None, User | None]:
    context = await _post_context(session, post_id)
    if context is None or not await _can_read_post(session, *context, viewer_user_id):
        raise _neutral_not_found()
    return context


def _interaction_error(exc: Exception) -> Exception:
    return _write_error(exc)


@router.put("/posts/{post_id}/reaction", response_model=ReactionState)
async def react_to_post(
    post_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession
) -> ReactionState:
    try:
        async with session.begin():
            await _readable_post(session, post_id=post_id, viewer_user_id=auth.user.id)
            existing = await session.scalar(
                select(PostReaction).where(
                    PostReaction.post_id == post_id, PostReaction.user_id == auth.user.id
                )
            )
            if existing is None:
                await enforce_community_interaction(
                    session,
                    user_id=auth.user.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_REACTION_CHANGED,
                )
                await session.execute(
                    pg_insert(PostReaction)
                    .values(
                        id=uuid4(),
                        post_id=post_id,
                        user_id=auth.user.id,
                        kind=PostReactionKind.APPRECIATION.value,
                    )
                    .on_conflict_do_nothing(constraint="uq_post_reactions_post_user")
                )
            count = int(
                (
                    await session.scalar(
                        select(func.count())
                        .select_from(PostReaction)
                        .where(PostReaction.post_id == post_id)
                    )
                )
                or 0
            )
        return ReactionState(viewer_reacted=True, reaction_count=count)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.delete("/posts/{post_id}/reaction", response_model=ReactionState)
async def unreact_to_post(
    post_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession
) -> ReactionState:
    try:
        async with session.begin():
            await _readable_post(session, post_id=post_id, viewer_user_id=auth.user.id)
            existing = await session.scalar(
                select(PostReaction.id).where(
                    PostReaction.post_id == post_id, PostReaction.user_id == auth.user.id
                )
            )
            if existing is not None:
                await enforce_community_interaction(
                    session,
                    user_id=auth.user.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_REACTION_CHANGED,
                )
                await session.execute(delete(PostReaction).where(PostReaction.id == existing))
            count = int(
                (
                    await session.scalar(
                        select(func.count())
                        .select_from(PostReaction)
                        .where(PostReaction.post_id == post_id)
                    )
                )
                or 0
            )
        return ReactionState(viewer_reacted=False, reaction_count=count)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


async def _emit_comment_notification(
    session: AsyncSession,
    *,
    post: Post,
    comment: PostComment,
    actor_profile: PublicProfile,
    parent: PostComment | None,
) -> None:
    recipient_id = parent.author_user_id if parent is not None else post.author_user_id
    if recipient_id is None or recipient_id == actor_profile.owner_user_id:
        return
    notification_type = (
        NotificationType.COMMUNITY_COMMENT_REPLY_CREATED
        if parent is not None
        else NotificationType.COMMUNITY_POST_COMMENT_CREATED
    )
    await session.execute(
        pg_insert(Notification)
        .values(
            id=uuid4(),
            recipient_user_id=recipient_id,
            notification_type=notification_type.value,
            actor_public_profile_id=actor_profile.id,
            community_post_id=post.id,
            community_comment_id=comment.id,
            idempotency_key=f"{notification_type.value}:{comment.id}:{recipient_id}",
        )
        .on_conflict_do_nothing(constraint="uq_notifications_idempotency_key")
    )


def _comment_response(
    row: PostComment,
    profile: PublicProfile | None,
    *,
    viewer_user_id: UUID | None,
    can_report: bool = False,
) -> CommentResponse:
    if row.moderation_removed_at is not None:
        state: Literal["available", "deleted", "moderation_removed"] = "moderation_removed"
    elif row.deleted_at is not None:
        state = "deleted"
    else:
        state = "available"
    return CommentResponse(
        id=row.id,
        post_id=row.post_id,
        parent_comment_id=row.parent_comment_id,
        author=(
            PostAuthorResponse(
                state="active", handle=profile.handle, display_name=profile.display_name
            )
            if profile is not None
            else PostAuthorResponse(state="erased", handle=None, display_name=None)
        ),
        state=state,
        body=row.body if state == "available" else None,
        created_at=row.created_at,
        updated_at=row.updated_at,
        edited_at=row.edited_at if state == "available" else None,
        can_report=can_report and state == "available" and row.author_user_id != viewer_user_id,
        is_owner=viewer_user_id is not None and row.author_user_id == viewer_user_id,
    )


@router.post("/posts/{post_id}/comments", response_model=CommentResponse, status_code=201)
async def create_comment(
    post_id: UUID,
    payload: CommentCreate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> CommentResponse:
    try:
        async with session.begin():
            post, _post_profile, _post_author = await _readable_post(
                session, post_id=post_id, viewer_user_id=auth.user.id
            )
            profile = await session.scalar(
                select(PublicProfile).where(
                    PublicProfile.owner_user_id == auth.user.id,
                    PublicProfile.status == PublicProfileStatus.ACTIVE,
                    current_public_profile_consent_predicate(PublicProfile),
                )
            )
            if profile is None:
                raise auth_error("PUBLIC_PROFILE_REQUIRED", status.HTTP_409_CONFLICT)
            parent = None
            if payload.parent_comment_id is not None:
                parent = await session.scalar(
                    select(PostComment).where(
                        PostComment.id == payload.parent_comment_id,
                        PostComment.post_id == post.id,
                    )
                )
                if parent is None or parent.parent_comment_id is not None:
                    raise auth_error(
                        "COMMUNITY_REPLY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
                    )
                if (
                    parent.author_user_id is not None
                    and parent.author_user_id != auth.user.id
                    and await session.scalar(
                        select(UserBlock.id).where(
                            or_(
                                and_(
                                    UserBlock.blocker_user_id == auth.user.id,
                                    UserBlock.blocked_user_id == parent.author_user_id,
                                ),
                                and_(
                                    UserBlock.blocker_user_id == parent.author_user_id,
                                    UserBlock.blocked_user_id == auth.user.id,
                                ),
                            )
                        )
                    )
                ):
                    raise _neutral_not_found()
            await enforce_community_interaction(
                session,
                user_id=auth.user.id,
                event_type=CommunityAbuseEventType.COMMUNITY_COMMENT_CREATED,
                apply_posting_restriction=True,
            )
            require_community_text(payload.body)
            assessment = await assess_community_submission(
                session,
                user_id=auth.user.id,
                content_kind=CommunityContentKind.COMMENT,
                public_comment=post.audience == PostAudience.PUBLIC,
                provider=PUBLIC_TEXT_REVIEWER if post.audience == PostAudience.PUBLIC else None,
                body=payload.body,
                target_post_id=post.id,
            )
            if assessment.decision == CommunityModerationDecision.REJECT_DIRECT_ATTACK:
                raise auth_error(
                    "COMMUNITY_WORDING_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT
                )
            if assessment.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM:
                raise _reject_unsafe_comment(
                    request,
                    rule=assessment.rule or "obvious_spam",
                )
            row = PostComment(
                post_id=post.id,
                parent_comment_id=parent.id if parent is not None else None,
                author_user_id=auth.user.id,
                author_public_profile_id=profile.id,
                body=payload.body,
            )
            session.add(row)
            await session.flush()
            if (
                assessment.decision == CommunityModerationDecision.REVIEW
                and not auth.user.is_owner_admin
            ):
                automated = await create_automated_review(
                    session,
                    _settings(request),
                    target_kind="comment",
                    post=post,
                    comment=row,
                    rule=assessment.rule or "low_information",
                )
                audit(
                    session,
                    action="community.automated_review_created",
                    actor_user_id=None,
                    target_user_id=auth.user.id,
                    resource_type="community_content_report",
                    resource_id=automated.report.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={"rule": assessment.rule or "review", "target_kind": "comment"},
                )
            await _emit_comment_notification(
                session, post=post, comment=row, actor_profile=profile, parent=parent
            )
            audit(
                session,
                action="community.comment_created",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="post_comment",
                resource_id=row.id,
                request_id=getattr(request.state, "request_id", None),
            )
        return _comment_response(row, profile, viewer_user_id=auth.user.id)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.get("/posts/{post_id}/comments", response_model=CommentPage)
async def list_comments(
    post_id: UUID,
    auth: OptionalParticipantAuth,
    session: DBSession,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CommentPage:
    viewer_id = auth.user.id if auth else None
    await _readable_post(session, post_id=post_id, viewer_user_id=viewer_id)
    before_created, before_id = _decode_cursor(cursor)
    predicates = [PostComment.post_id == post_id, PostComment.parent_comment_id.is_(None)]
    if before_created is not None and before_id is not None:
        predicates.append(
            or_(
                PostComment.created_at < before_created,
                and_(PostComment.created_at == before_created, PostComment.id < before_id),
            )
        )
    root_rows = list(
        (
            await session.execute(
                select(PostComment, PublicProfile)
                .outerjoin(
                    PublicProfile,
                    and_(
                        PublicProfile.id == PostComment.author_public_profile_id,
                        current_public_profile_consent_predicate(PublicProfile),
                    ),
                )
                .where(*predicates)
                .order_by(PostComment.created_at.desc(), PostComment.id.desc())
                .limit(limit + 1)
            )
        ).all()
    )
    has_more = len(root_rows) > limit
    root_rows = root_rows[:limit]
    root_ids = [row.id for row, _profile in root_rows]
    reply_rows = (
        list(
            (
                await session.execute(
                    select(PostComment, PublicProfile)
                    .outerjoin(
                        PublicProfile,
                        and_(
                            PublicProfile.id == PostComment.author_public_profile_id,
                            current_public_profile_consent_predicate(PublicProfile),
                        ),
                    )
                    .where(
                        PostComment.post_id == post_id,
                        PostComment.parent_comment_id.in_(root_ids),
                    )
                    .order_by(PostComment.created_at, PostComment.id)
                    .limit(200)
                )
            ).all()
        )
        if root_ids
        else []
    )
    rows = [*root_rows, *reply_rows]
    protected = (
        set(
            await session.scalars(
                select(User.id).where(
                    User.id.in_([row.author_user_id for row, _ in rows]),
                    User.is_owner_admin.is_(True),
                )
            )
        )
        if rows
        else set()
    )
    return CommentPage(
        items=[
            _comment_response(
                row,
                profile,
                viewer_user_id=viewer_id,
                can_report=row.author_user_id is not None and row.author_user_id not in protected,
            )
            for row, profile in rows
        ],
        next_cursor=(
            _cursor(root_rows[-1][0].created_at, root_rows[-1][0].id)
            if has_more and root_rows
            else None
        ),
    )


@router.patch("/comments/{comment_id}", response_model=CommentResponse)
async def update_comment(
    comment_id: UUID,
    payload: CommentUpdate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> CommentResponse:
    try:
        async with session.begin():
            row = await session.scalar(
                select(PostComment)
                .where(
                    PostComment.id == comment_id,
                    PostComment.author_user_id == auth.user.id,
                    PostComment.deleted_at.is_(None),
                    PostComment.moderation_removed_at.is_(None),
                )
                .with_for_update()
            )
            if row is None:
                raise _neutral_not_found()
            post, _, _ = await _readable_post(
                session, post_id=row.post_id, viewer_user_id=auth.user.id
            )
            if row.updated_at != payload.expected_updated_at:
                raise auth_error("COMMUNITY_COMMENT_STALE", status.HTTP_409_CONFLICT)
            await enforce_community_interaction(
                session,
                user_id=auth.user.id,
                event_type=CommunityAbuseEventType.COMMUNITY_COMMENT_EDITED,
                apply_posting_restriction=True,
            )
            require_community_text(payload.body)
            assessment = await assess_community_submission(
                session,
                user_id=auth.user.id,
                content_kind=CommunityContentKind.COMMENT,
                public_comment=post.audience == PostAudience.PUBLIC,
                provider=PUBLIC_TEXT_REVIEWER if post.audience == PostAudience.PUBLIC else None,
                body=payload.body,
                target_post_id=row.post_id,
                exclude_content_id=row.id,
            )
            if assessment.decision == CommunityModerationDecision.REJECT_DIRECT_ATTACK:
                raise auth_error(
                    "COMMUNITY_WORDING_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT
                )
            if assessment.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM:
                raise _reject_unsafe_comment(
                    request,
                    rule=assessment.rule or "obvious_spam",
                )
            row.body = payload.body
            row.edited_at = utcnow()
            await session.flush()
            profile = await session.get(PublicProfile, row.author_public_profile_id)
            if (
                assessment.decision == CommunityModerationDecision.REVIEW
                and not auth.user.is_owner_admin
            ):
                automated = await create_automated_review(
                    session,
                    _settings(request),
                    target_kind="comment",
                    post=post,
                    comment=row,
                    rule=assessment.rule or "low_information",
                )
                if automated.created:
                    audit(
                        session,
                        action="community.automated_review_created",
                        actor_user_id=None,
                        target_user_id=auth.user.id,
                        resource_type="community_content_report",
                        resource_id=automated.report.id,
                        request_id=getattr(request.state, "request_id", None),
                        metadata={
                            "rule": assessment.rule or "review",
                            "target_kind": "comment",
                        },
                    )
        return _comment_response(row, profile, viewer_user_id=auth.user.id)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.delete("/comments/{comment_id}", status_code=204)
async def delete_comment(comment_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession) -> None:
    try:
        async with session.begin():
            row = await session.scalar(
                select(PostComment)
                .where(PostComment.id == comment_id, PostComment.author_user_id == auth.user.id)
                .with_for_update()
            )
            if row is None:
                raise _neutral_not_found()
            if row.deleted_at is None and row.moderation_removed_at is None:
                await enforce_community_interaction(
                    session,
                    user_id=auth.user.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_COMMENT_EDITED,
                    apply_posting_restriction=True,
                )
                row.body = None
                row.deleted_at = utcnow()
                row.edited_at = None
                await record_community_delete_event(
                    session,
                    user_id=auth.user.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_COMMENT_DELETED,
                )
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.put("/posts/{post_id}/save", response_model=SavedState)
async def save_post(post_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession) -> SavedState:
    try:
        async with session.begin():
            await _readable_post(session, post_id=post_id, viewer_user_id=auth.user.id)
            existing = await save_saved_post(session, user_id=auth.user.id, post_id=post_id)
        return SavedState(viewer_saved=True, saved_id=existing.id)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.delete("/posts/{post_id}/save", response_model=SavedState)
async def unsave_post(post_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession) -> SavedState:
    try:
        async with session.begin():
            await remove_saved_post_for_post(
                session,
                user_id=auth.user.id,
                post_id=post_id,
            )
        return SavedState(viewer_saved=False, saved_id=None)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.get("/saved", response_model=SavedPostPage)
async def list_saved_posts(
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> SavedPostPage:
    before_created, before_id = _decode_cursor(cursor)
    predicates = [SavedPost.user_id == auth.user.id]
    if before_created is not None and before_id is not None:
        predicates.append(
            or_(
                SavedPost.created_at < before_created,
                and_(SavedPost.created_at == before_created, SavedPost.id < before_id),
            )
        )
    saved_rows = list(
        await session.scalars(
            select(SavedPost)
            .where(*predicates)
            .order_by(SavedPost.created_at.desc(), SavedPost.id.desc())
            .limit(limit + 1)
        )
    )
    has_more = len(saved_rows) > limit
    saved_rows = saved_rows[:limit]
    contexts_by_id = await saved_post_contexts(
        session, post_ids=[saved.post_id for saved in saved_rows]
    )
    available_contexts = await readable_saved_post_contexts(
        session,
        viewer_user_id=auth.user.id,
        contexts=[
            contexts_by_id[saved.post_id] for saved in saved_rows if saved.post_id in contexts_by_id
        ],
    )
    projected = {
        post.id: response
        for post, response in zip(
            [context[0] for context in available_contexts],
            await _project_posts(request, session, storage, available_contexts, auth.user.id),
            strict=True,
        )
    }
    return SavedPostPage(
        items=[
            SavedPostEntry(
                saved_id=saved.id,
                saved_at=saved.created_at,
                available=saved.post_id in projected,
                post=projected.get(saved.post_id),
            )
            for saved in saved_rows
        ],
        next_cursor=(
            _cursor(saved_rows[-1].created_at, saved_rows[-1].id)
            if has_more and saved_rows
            else None
        ),
    )


@router.delete("/saved/{saved_id}", response_model=SavedState)
async def remove_saved_post(
    saved_id: UUID, auth: ParticipantUnsafeAuth, session: DBSession
) -> SavedState:
    """Allow a private stale saved row to be removed without exposing its Post identifier."""

    try:
        async with session.begin():
            await remove_saved_post_relationship(
                session,
                user_id=auth.user.id,
                saved_id=saved_id,
            )
        return SavedState(viewer_saved=False, saved_id=None)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


def _report_error(exc: CommunityReportError) -> Exception:
    if exc.code == "COMMUNITY_REPORT_FORBIDDEN":
        return auth_error("COMMUNITY_REPORT_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth_error("COMMUNITY_REPORT_TARGET_UNAVAILABLE", status.HTTP_404_NOT_FOUND)


@router.post("/posts/{post_id}/reports", response_model=ReportCreated, status_code=201)
async def report_post(
    post_id: UUID,
    payload: ReportCreate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> ReportCreated:
    try:
        async with session.begin():
            post, _profile, _author = await _readable_post(
                session,
                post_id=post_id,
                viewer_user_id=auth.user.id,
            )
            result = await create_community_report(
                session,
                storage,
                _settings(request),
                reporter_user_id=auth.user.id,
                target_kind=CommunityReportTargetKind.POST.value,
                post=post,
                comment=None,
                reason=payload.reason,
                details=payload.details,
            )
            audit(
                session,
                action="community.post_reported",
                actor_user_id=auth.user.id,
                target_user_id=post.author_user_id,
                resource_type="community_content_report",
                resource_id=result.report.id,
                request_id=getattr(request.state, "request_id", None),
            )
        return ReportCreated(report_id=result.report.id, created=result.created)
    except CommunityReportError as exc:
        raise _report_error(exc) from exc
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.post("/comments/{comment_id}/reports", response_model=ReportCreated, status_code=201)
async def report_comment(
    comment_id: UUID,
    payload: ReportCreate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> ReportCreated:
    try:
        async with session.begin():
            comment = await session.scalar(
                select(PostComment).where(
                    PostComment.id == comment_id,
                    PostComment.deleted_at.is_(None),
                    PostComment.moderation_removed_at.is_(None),
                    PostComment.body.is_not(None),
                )
            )
            if comment is None:
                raise _neutral_not_found()
            post, _profile, _author = await _readable_post(
                session,
                post_id=comment.post_id,
                viewer_user_id=auth.user.id,
            )
            result = await create_community_report(
                session,
                storage,
                _settings(request),
                reporter_user_id=auth.user.id,
                target_kind=CommunityReportTargetKind.COMMENT.value,
                post=post,
                comment=comment,
                reason=payload.reason,
                details=payload.details,
            )
            audit(
                session,
                action="community.comment_reported",
                actor_user_id=auth.user.id,
                target_user_id=comment.author_user_id,
                resource_type="community_content_report",
                resource_id=result.report.id,
                request_id=getattr(request.state, "request_id", None),
            )
        return ReportCreated(report_id=result.report.id, created=result.created)
    except CommunityReportError as exc:
        raise _report_error(exc) from exc
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc


@router.post("/reports/{kind}/{identity}", response_model=ReportCreated, status_code=201)
async def report_subject(
    kind: Literal["profile", "offer", "post_photo", "showcase_photo", "offer_photo"],
    identity: str,
    payload: ReportCreate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
    position: int = -1,
) -> ReportCreated:
    try:
        try:
            target: UUID | str = identity if kind == "profile" else UUID(identity)
        except ValueError as exc:
            raise CommunityReportError("COMMUNITY_REPORT_TARGET_UNAVAILABLE") from exc
        async with session.begin():
            result = await submit_subject(
                session,
                storage,
                _settings(request),
                reporter=auth.user.id,
                kind=kind,
                identity=target,
                position=position,
                reason=payload.reason,
                details=payload.details,
            )
            if result.created:
                audit(
                    session,
                    action="community.subject_reported",
                    actor_user_id=auth.user.id,
                    target_user_id=None,
                    resource_type="community_content_report",
                    resource_id=result.report.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={"kind": kind},
                )
        return ReportCreated(report_id=result.report.id, created=result.created)
    except CommunityReportError as exc:
        raise _report_error(exc) from exc
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as exc:
        raise _interaction_error(exc) from exc
