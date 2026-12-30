"""COMMUNITY-1 Post API with typed links and private image delivery."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import unicodedata
from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.closed_alpha_auth import (
    OptionalParticipantAuth,
    ParticipantUnsafeAuth,
)
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_display_names import requested_locale
from scale_model_collection.community_abuse import (
    CommunityPostingRestrictedError,
    CommunityRateLimitedError,
    enforce_community_post_mutation,
    record_community_delete_event,
)
from scale_model_collection.community_interests import rebuild_post_interests
from scale_model_collection.community_links import (
    CommunityLinkError,
    LinkKind,
    LinkRole,
    RequestedLink,
    community_link_resolvers,
    linked_object_row,
)
from scale_model_collection.community_media import post_media_keys
from scale_model_collection.community_trust import (
    PUBLIC_TEXT_REVIEWER,
    CommunityContentKind,
    CommunityModerationDecision,
    assess_community_submission,
)
from scale_model_collection.config import Settings
from scale_model_collection.messaging_blocks import messaging_block_exists_between
from scale_model_collection.models import (
    BackgroundJob,
    CommunityAbuseEventType,
    JobStatus,
    MediaStatus,
    Post,
    PostAudience,
    PostComment,
    PostInterestTerm,
    PostLinkedObject,
    PostMedia,
    PostMediaDerivative,
    PostReaction,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    SavedPost,
    User,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
    public_profile_consent_is_current,
)
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PublicProfileValidationError,
    normalize_public_handle,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

router = APIRouter(prefix="/api/v1/community/posts", tags=["community-posts"])
author_router = APIRouter(prefix="/api/v1/public-profiles", tags=["community-posts"])

POST_BODY_MAX_LENGTH = 5000
POST_LINK_MAX_COUNT = 10
POST_MEDIA_MAX_COUNT = 4
ALLOWED_UPLOAD_MEDIA_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PostLinkInput(StrictRequest):
    kind: LinkKind
    target_id: UUID
    role: LinkRole = "reference"


class PostCreate(StrictRequest):
    body: str = Field(min_length=1, max_length=POST_BODY_MAX_LENGTH)
    audience: Literal["public", "followers"] = "public"
    links: list[PostLinkInput] = Field(default_factory=list, max_length=POST_LINK_MAX_COUNT)

    @field_validator("body")
    @classmethod
    def validate_body(cls, value: str) -> str:
        return _clean_body(value)


class PostUpdate(StrictRequest):
    expected_updated_at: datetime
    body: str | None = Field(default=None, min_length=1, max_length=POST_BODY_MAX_LENGTH)
    audience: Literal["public", "followers"] | None = None
    links: list[PostLinkInput] | None = Field(default=None, max_length=POST_LINK_MAX_COUNT)

    @field_validator("body")
    @classmethod
    def validate_body(cls, value: str | None) -> str | None:
        return _clean_body(value) if value is not None else None

    @model_validator(mode="after")
    def require_change(self) -> PostUpdate:
        if not (self.model_fields_set - {"expected_updated_at"}):
            raise ValueError("at least one Post field is required")
        if any(
            field in self.model_fields_set and getattr(self, field) is None
            for field in ("body", "audience", "links")
        ):
            raise ValueError("updated Post fields cannot be null")
        return self


class PostAuthorResponse(BaseModel):
    state: Literal["active", "erased"]
    handle: str | None
    display_name: str | None


class PostImageResponse(BaseModel):
    url: str
    url_expires_at: datetime
    media_type: str
    width: int
    height: int
    alt_text: str


class LinkedObjectResponse(BaseModel):
    kind: LinkKind
    role: LinkRole
    state: Literal["available", "unavailable"]
    title: str | None = None
    subtitle: str | None = None
    route: str | None = None
    image: PostImageResponse | None = None


class PostMediaResponse(BaseModel):
    id: UUID
    state: Literal["processing", "ready", "failed"]
    sort_order: int
    image: PostImageResponse | None = None


class PostResponse(BaseModel):
    id: UUID
    author: PostAuthorResponse
    body: str
    audience: Literal["public", "followers"]
    created_at: datetime
    updated_at: datetime
    edited_at: datetime | None
    linked_objects: list[LinkedObjectResponse]
    media: list[PostMediaResponse]
    reaction_count: int
    comment_count: int
    viewer_reacted: bool
    viewer_saved: bool
    is_owner: bool
    can_report: bool


class PostPage(BaseModel):
    items: list[PostResponse]
    next_cursor: str | None


class UploadIntentRequest(StrictRequest):
    filename: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=100)

    @field_validator("filename")
    @classmethod
    def clean_filename(cls, value: str) -> str:
        cleaned = value.replace("\\", "/").split("/")[-1].strip()
        cleaned = "".join(character for character in cleaned if character.isprintable())
        if not cleaned:
            raise ValueError("filename must not be blank")
        return cleaned

    @field_validator("media_type")
    @classmethod
    def clean_media_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ALLOWED_UPLOAD_MEDIA_TYPES:
            raise ValueError("unsupported media type")
        return cleaned


class UploadGrantResponse(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class PostMediaUploadIntentResponse(BaseModel):
    media_id: UUID
    upload: UploadGrantResponse


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _clean_body(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > POST_BODY_MAX_LENGTH:
        raise ValueError("invalid Post body")
    if any(
        character not in {"\n", "\t"} and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise ValueError("invalid Post body")
    return cleaned


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _neutral_not_found() -> Exception:
    return auth_error("COMMUNITY_POST_NOT_FOUND", status.HTTP_404_NOT_FOUND)


def _write_error(error: Exception) -> Exception:
    if isinstance(error, CommunityPostingRestrictedError):
        return auth_error(
            "COMMUNITY_POSTING_RESTRICTED",
            status.HTTP_403_FORBIDDEN,
            expires_at=error.expires_at.isoformat(),
        )
    if isinstance(error, CommunityRateLimitedError):
        return auth_error(
            "COMMUNITY_RATE_LIMITED",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=error.retry_after_seconds,
        )
    if isinstance(error, CommunityLinkError):
        return auth_error(error.code, status.HTTP_422_UNPROCESSABLE_CONTENT)
    return error


def _reject_unsafe_submission(request: Request, *, content_kind: str, rule: str) -> Exception:
    request.app.state.logger.warning(
        "community submission rejected",
        extra={
            "event": "community_submission_rejected",
            "operation": content_kind,
            "error_category": rule,
        },
    )
    return auth_error("COMMUNITY_CONTENT_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT)


def _enqueue_job(
    session: AsyncSession,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, str],
    run_after: datetime,
    settings: Settings,
) -> None:
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind=kind,
            payload_encrypted=encrypt_job_payload(payload, job_id=str(job_id), settings=settings),
            idempotency_key=idempotency_key,
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=run_after,
        )
    )


def _encode_cursor(row: Post) -> str:
    raw = json.dumps([row.created_at.isoformat(), str(row.id)], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        payload = json.loads(decoded)
        if not isinstance(payload, list) or len(payload) != 2:
            raise ValueError
        created_at = datetime.fromisoformat(payload[0])
        post_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise ValueError
        return created_at, post_id
    except (ValueError, TypeError, json.JSONDecodeError, binascii.Error) as exc:
        raise auth_error("COMMUNITY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from exc


async def _active_profile(session: AsyncSession, user_id: UUID) -> PublicProfile:
    profile = await session.scalar(
        select(PublicProfile).where(
            PublicProfile.owner_user_id == user_id,
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
        )
    )
    if profile is None:
        raise auth_error("PUBLIC_PROFILE_REQUIRED", status.HTTP_409_CONFLICT)
    return profile


async def _can_read_post(
    session: AsyncSession,
    post: Post,
    profile: PublicProfile | None,
    author: User | None,
    viewer_user_id: UUID | None,
) -> bool:
    if post.deleted_at is not None or post.moderation_removed_at is not None or post.body is None:
        return False
    if viewer_user_id is not None and post.author_user_id == viewer_user_id:
        return True
    if (
        viewer_user_id is not None
        and post.author_user_id is not None
        and await messaging_block_exists_between(
            session,
            first_user_id=viewer_user_id,
            second_user_id=post.author_user_id,
        )
    ):
        return False
    if post.author_erased_at is not None:
        return post.audience == PostAudience.PUBLIC
    if (
        profile is None
        or author is None
        or profile.status != PublicProfileStatus.ACTIVE
        or author.status != UserStatus.ACTIVE
        or author.deleted_at is not None
    ):
        return False
    if not await public_profile_consent_is_current(session, profile):
        return False
    if post.audience == PostAudience.PUBLIC:
        return True
    if viewer_user_id is None:
        return False
    return bool(
        await session.scalar(
            select(PublicProfileFollow.id).where(
                PublicProfileFollow.follower_user_id == viewer_user_id,
                PublicProfileFollow.followed_public_profile_id == profile.id,
            )
        )
    )


async def _post_context(
    session: AsyncSession, post_id: UUID
) -> tuple[Post, PublicProfile | None, User | None] | None:
    row = (
        await session.execute(
            select(Post, PublicProfile, User)
            .outerjoin(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
            .outerjoin(User, User.id == Post.author_user_id)
            .where(Post.id == post_id)
        )
    ).one_or_none()
    if row is None:
        return None
    return row[0], row[1], row[2]


async def _project_posts(
    request: Request,
    session: AsyncSession,
    storage: ObjectStorage,
    contexts: list[tuple[Post, PublicProfile | None, User | None]],
    viewer_user_id: UUID | None,
) -> list[PostResponse]:
    if not contexts:
        return []
    post_ids = [post.id for post, _profile, _user in contexts]
    links = list(
        await session.scalars(
            select(PostLinkedObject)
            .where(PostLinkedObject.post_id.in_(post_ids))
            .order_by(PostLinkedObject.post_id, PostLinkedObject.position)
        )
    )
    link_projections = await community_link_resolvers.project_links(
        session, storage, _settings(request), links, locale=requested_locale(request)
    )
    media_rows = (
        await session.execute(
            select(PostMedia, PostMediaDerivative)
            .outerjoin(
                PostMediaDerivative,
                and_(
                    PostMediaDerivative.post_media_id == PostMedia.id,
                    PostMediaDerivative.kind == "gallery",
                ),
            )
            .where(PostMedia.post_id.in_(post_ids), PostMedia.deleted_at.is_(None))
            .order_by(PostMedia.post_id, PostMedia.sort_order, PostMedia.id)
        )
    ).all()
    reaction_counts = {
        post_id: int(count)
        for post_id, count in (
            await session.execute(
                select(PostReaction.post_id, func.count(PostReaction.id))
                .where(PostReaction.post_id.in_(post_ids))
                .group_by(PostReaction.post_id)
            )
        ).all()
    }
    comment_counts = {
        post_id: int(count)
        for post_id, count in (
            await session.execute(
                select(PostComment.post_id, func.count(PostComment.id))
                .where(
                    PostComment.post_id.in_(post_ids),
                    PostComment.deleted_at.is_(None),
                    PostComment.moderation_removed_at.is_(None),
                )
                .group_by(PostComment.post_id)
            )
        ).all()
    }
    reacted: set[UUID] = set()
    saved: set[UUID] = set()
    if viewer_user_id is not None:
        reacted = set(
            await session.scalars(
                select(PostReaction.post_id).where(
                    PostReaction.post_id.in_(post_ids),
                    PostReaction.user_id == viewer_user_id,
                )
            )
        )
        saved = set(
            await session.scalars(
                select(SavedPost.post_id).where(
                    SavedPost.post_id.in_(post_ids),
                    SavedPost.user_id == viewer_user_id,
                )
            )
        )
    grant_rows = [
        (media, derivative)
        for media, derivative in media_rows
        if media.processing_status == MediaStatus.READY and derivative is not None
    ]
    try:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=derivative.storage_key,
                    expires_seconds=_settings(request).s3_read_grant_seconds,
                )
                for _media, derivative in grant_rows
            )
        )
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    media_images = {
        media.id: PostImageResponse(
            url=grant.url,
            url_expires_at=grant.expires_at,
            media_type=derivative.media_type,
            width=derivative.width,
            height=derivative.height,
            alt_text="Community post image",
        )
        for (media, derivative), grant in zip(grant_rows, grants, strict=True)
    }
    links_by_post: dict[UUID, list[PostLinkedObject]] = {post_id: [] for post_id in post_ids}
    for link in links:
        links_by_post[link.post_id].append(link)
    media_by_post: dict[UUID, list[PostMedia]] = {post_id: [] for post_id in post_ids}
    for media, _derivative in media_rows:
        media_by_post[media.post_id].append(media)

    result: list[PostResponse] = []
    for post, profile, _author in contexts:
        owner = viewer_user_id is not None and post.author_user_id == viewer_user_id
        projected_links = []
        for link in links_by_post[post.id]:
            projection = link_projections[link.id]
            projected_links.append(
                LinkedObjectResponse(
                    kind=projection.kind,
                    role=link.role,
                    state=projection.state,
                    title=projection.title,
                    subtitle=projection.subtitle,
                    route=projection.route,
                    image=(
                        PostImageResponse(
                            url=projection.image.url,
                            url_expires_at=cast(datetime, projection.image.expires_at),
                            media_type=projection.image.media_type,
                            width=projection.image.width,
                            height=projection.image.height,
                            alt_text=projection.image.alt_text,
                        )
                        if projection.image
                        else None
                    ),
                )
            )
        projected_media = []
        for media in media_by_post[post.id]:
            if media.processing_status == MediaStatus.READY:
                state: Literal["processing", "ready", "failed"] = "ready"
            elif media.processing_status == MediaStatus.FAILED:
                if not owner:
                    continue
                state = "failed"
            else:
                if not owner:
                    continue
                state = "processing"
            projected_media.append(
                PostMediaResponse(
                    id=media.id,
                    state=state,
                    sort_order=media.sort_order,
                    image=media_images.get(media.id),
                )
            )
        result.append(
            PostResponse(
                id=post.id,
                author=(
                    PostAuthorResponse(
                        state="active", handle=profile.handle, display_name=profile.display_name
                    )
                    if profile is not None
                    else PostAuthorResponse(state="erased", handle=None, display_name=None)
                ),
                body=post.body or "",
                audience=post.audience,
                created_at=post.created_at,
                updated_at=post.updated_at,
                edited_at=post.edited_at,
                linked_objects=projected_links,
                media=projected_media,
                reaction_count=reaction_counts.get(post.id, 0),
                comment_count=comment_counts.get(post.id, 0),
                viewer_reacted=post.id in reacted,
                viewer_saved=post.id in saved,
                is_owner=owner,
                can_report=not owner and _author is not None and not _author.is_owner_admin,
            )
        )
    return result


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> PostResponse:
    try:
        async with session.begin():
            await enforce_community_post_mutation(
                session,
                user_id=auth.user.id,
                event_type=CommunityAbuseEventType.COMMUNITY_POST_CREATED,
            )
            require_community_text(payload.body)
            assessment = await assess_community_submission(
                session,
                user_id=auth.user.id,
                content_kind=CommunityContentKind.POST,
                body=payload.body,
                provider=PUBLIC_TEXT_REVIEWER if payload.audience == "public" else None,
                linked_object_count=len(payload.links),
            )
            if assessment.decision == CommunityModerationDecision.REJECT_DIRECT_ATTACK:
                raise auth_error(
                    "COMMUNITY_WORDING_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT
                )
            if assessment.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM:
                raise _reject_unsafe_submission(
                    request,
                    content_kind="post",
                    rule=assessment.rule or "obvious_spam",
                )
            profile = await _active_profile(session, auth.user.id)
            validated = await community_link_resolvers.validate_links(
                session,
                author_user_id=auth.user.id,
                requested=[
                    RequestedLink(kind=link.kind, target_id=link.target_id, role=link.role)
                    for link in payload.links
                ],
            )
            row = Post(
                author_user_id=auth.user.id,
                author_public_profile_id=profile.id,
                body=payload.body,
                audience=payload.audience,
            )
            session.add(row)
            await session.flush()
            session.add_all(
                [
                    linked_object_row(post_id=row.id, position=index, link=link)
                    for index, link in enumerate(validated)
                ]
            )
            await session.flush()
            await rebuild_post_interests(session, [row.id])
            if (
                assessment.decision == CommunityModerationDecision.REVIEW
                and not auth.user.is_owner_admin
            ):
                from scale_model_collection.community_reports import create_automated_review

                automated = await create_automated_review(
                    session,
                    _settings(request),
                    target_kind="post",
                    post=row,
                    comment=None,
                    rule=assessment.rule or "low_information",
                )
                audit(
                    session,
                    action="community.automated_review_created",
                    target_user_id=auth.user.id,
                    resource_type="community_content_report",
                    resource_id=automated.report.id,
                    request_id=_request_id(request),
                    metadata={"rule": assessment.rule or "review", "target_kind": "post"},
                )
            audit(
                session,
                action="community.post_created",
                target_user_id=auth.user.id,
                resource_type="post",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
        context = (row, profile, auth.user)
        return (await _project_posts(request, session, storage, [context], auth.user.id))[0]
    except (CommunityPostingRestrictedError, CommunityRateLimitedError, CommunityLinkError) as exc:
        raise _write_error(exc) from exc


@router.get("/{post_id}", response_model=PostResponse)
async def get_post(
    post_id: UUID,
    request: Request,
    auth: OptionalParticipantAuth,
    session: DBSession,
    storage: Storage,
) -> PostResponse:
    context = await _post_context(session, post_id)
    viewer_id = auth.user.id if auth else None
    if context is None or not await _can_read_post(session, *context, viewer_id):
        raise _neutral_not_found()
    return (await _project_posts(request, session, storage, [context], viewer_id))[0]


@router.patch("/{post_id}", response_model=PostResponse)
async def update_post(
    post_id: UUID,
    payload: PostUpdate,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> PostResponse:
    try:
        async with session.begin():
            row = await session.scalar(
                select(Post)
                .where(
                    Post.id == post_id,
                    Post.author_user_id == auth.user.id,
                    Post.deleted_at.is_(None),
                    Post.moderation_removed_at.is_(None),
                )
                .with_for_update()
            )
            if row is None:
                raise _neutral_not_found()
            if row.updated_at != payload.expected_updated_at:
                raise auth_error("COMMUNITY_POST_STALE", status.HTTP_409_CONFLICT)
            await enforce_community_post_mutation(
                session,
                user_id=auth.user.id,
                event_type=CommunityAbuseEventType.COMMUNITY_POST_EDITED,
            )
            assessment = None
            # Changing from followers-only to public must also review the existing text.
            next_audience = payload.audience or row.audience
            publishing = (
                row.audience != PostAudience.PUBLIC and next_audience == PostAudience.PUBLIC
            )
            candidate = payload.body if payload.body is not None else row.body
            require_community_text(candidate)
            if candidate is not None and ("body" in payload.model_fields_set or publishing):
                linked_object_count = (
                    len(payload.links or [])
                    if "links" in payload.model_fields_set
                    else int(
                        (
                            await session.scalar(
                                select(func.count())
                                .select_from(PostLinkedObject)
                                .where(PostLinkedObject.post_id == row.id)
                            )
                        )
                        or 0
                    )
                )
                assessment = await assess_community_submission(
                    session,
                    user_id=auth.user.id,
                    content_kind=CommunityContentKind.POST,
                    body=candidate,
                    provider=PUBLIC_TEXT_REVIEWER if next_audience == PostAudience.PUBLIC else None,
                    linked_object_count=linked_object_count,
                    exclude_content_id=row.id,
                )
                if assessment.decision == CommunityModerationDecision.REJECT_DIRECT_ATTACK:
                    raise auth_error(
                        "COMMUNITY_WORDING_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT
                    )
                if assessment.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM:
                    raise _reject_unsafe_submission(
                        request,
                        content_kind="post",
                        rule=assessment.rule or "obvious_spam",
                    )
            if "body" in payload.model_fields_set:
                row.body = payload.body
            if "audience" in payload.model_fields_set:
                row.audience = payload.audience or PostAudience.PUBLIC
            if "links" in payload.model_fields_set:
                validated = await community_link_resolvers.validate_links(
                    session,
                    author_user_id=auth.user.id,
                    requested=[
                        RequestedLink(kind=link.kind, target_id=link.target_id, role=link.role)
                        for link in (payload.links or [])
                    ],
                )
                await session.execute(
                    delete(PostLinkedObject).where(PostLinkedObject.post_id == row.id)
                )
                session.add_all(
                    [
                        linked_object_row(post_id=row.id, position=index, link=link)
                        for index, link in enumerate(validated)
                    ]
                )
                await session.flush()
                await rebuild_post_interests(session, [row.id])
            row.edited_at = utcnow()
            await session.flush()
            if (
                assessment is not None
                and assessment.decision == CommunityModerationDecision.REVIEW
                and not auth.user.is_owner_admin
            ):
                from scale_model_collection.community_reports import create_automated_review

                automated = await create_automated_review(
                    session,
                    _settings(request),
                    target_kind="post",
                    post=row,
                    comment=None,
                    rule=assessment.rule or "low_information",
                )
                if automated.created:
                    audit(
                        session,
                        action="community.automated_review_created",
                        target_user_id=auth.user.id,
                        resource_type="community_content_report",
                        resource_id=automated.report.id,
                        request_id=_request_id(request),
                        metadata={"rule": assessment.rule or "review", "target_kind": "post"},
                    )
            profile = await session.get(PublicProfile, row.author_public_profile_id)
            audit(
                session,
                action="community.post_updated",
                target_user_id=auth.user.id,
                resource_type="post",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
        return (
            await _project_posts(
                request, session, storage, [(row, profile, auth.user)], auth.user.id
            )
        )[0]
    except (CommunityPostingRestrictedError, CommunityRateLimitedError, CommunityLinkError) as exc:
        raise _write_error(exc) from exc


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: UUID,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> None:
    now = utcnow()
    settings = _settings(request)
    async with session.begin():
        row = await session.scalar(
            select(Post)
            .where(Post.id == post_id, Post.author_user_id == auth.user.id)
            .with_for_update()
        )
        if row is None:
            raise _neutral_not_found()
        if row.deleted_at is not None:
            return
        row.body = None
        row.deleted_at = now
        row.edited_at = None
        await session.execute(delete(PostLinkedObject).where(PostLinkedObject.post_id == row.id))
        await session.execute(delete(PostInterestTerm).where(PostInterestTerm.post_id == row.id))
        media = list(
            await session.scalars(
                select(PostMedia)
                .where(PostMedia.post_id == row.id, PostMedia.deleted_at.is_(None))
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
        audit(
            session,
            action="community.post_deleted",
            target_user_id=auth.user.id,
            resource_type="post",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        await record_community_delete_event(
            session,
            user_id=auth.user.id,
            event_type=CommunityAbuseEventType.COMMUNITY_POST_DELETED,
        )


@author_router.get("/{handle}/posts", response_model=PostPage)
async def list_author_posts(
    request: Request,
    auth: OptionalParticipantAuth,
    session: DBSession,
    storage: Storage,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> PostPage:
    try:
        _, normalized = normalize_public_handle(handle)
    except PublicProfileValidationError as exc:
        raise _neutral_not_found() from exc
    profile = await session.scalar(
        select(PublicProfile).where(PublicProfile.normalized_handle == normalized)
    )
    viewer_id = auth.user.id if auth else None
    if profile is None:
        raise _neutral_not_found()
    if not await public_profile_consent_is_current(session, profile):
        raise _neutral_not_found()
    author = await session.get(User, profile.owner_user_id)
    is_owner = viewer_id == profile.owner_user_id
    if not is_owner and (
        author is None
        or author.status != UserStatus.ACTIVE
        or author.deleted_at is not None
        or profile.status != PublicProfileStatus.ACTIVE
    ):
        raise _neutral_not_found()
    if (
        viewer_id is not None
        and not is_owner
        and await messaging_block_exists_between(
            session,
            first_user_id=viewer_id,
            second_user_id=profile.owner_user_id,
        )
    ):
        raise _neutral_not_found()
    follows = False
    if viewer_id is not None and not is_owner:
        follows = bool(
            await session.scalar(
                select(PublicProfileFollow.id).where(
                    PublicProfileFollow.follower_user_id == viewer_id,
                    PublicProfileFollow.followed_public_profile_id == profile.id,
                )
            )
        )
    before_created, before_id = _decode_cursor(cursor)
    allowed_audiences = [PostAudience.PUBLIC]
    if is_owner or follows:
        allowed_audiences.append(PostAudience.FOLLOWERS)
    predicates = [
        Post.author_public_profile_id == profile.id,
        Post.deleted_at.is_(None),
        Post.moderation_removed_at.is_(None),
        Post.audience.in_(allowed_audiences),
    ]
    if before_created is not None and before_id is not None:
        predicates.append(
            or_(
                Post.created_at < before_created,
                and_(Post.created_at == before_created, Post.id < before_id),
            )
        )
    rows = list(
        await session.scalars(
            select(Post)
            .where(*predicates)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(limit + 1)
        )
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    contexts: list[tuple[Post, PublicProfile | None, User | None]] = [
        (row, profile, author) for row in rows
    ]
    return PostPage(
        items=await _project_posts(request, session, storage, contexts, viewer_id),
        next_cursor=_encode_cursor(rows[-1]) if has_more and rows else None,
    )


@router.post(
    "/{post_id}/media/upload-intent",
    response_model=PostMediaUploadIntentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_post_media_upload_intent(
    post_id: UUID,
    payload: UploadIntentRequest,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> PostMediaUploadIntentResponse:
    settings = _settings(request)
    if payload.media_type in {"image/heic", "image/heif"} and not settings.media_heif_enabled:
        raise auth_error("MEDIA_HEIF_DISABLED", status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
    now = utcnow()
    media_id = uuid4()
    expiry = now + timedelta(hours=settings.media_upload_expiry_hours)
    quarantine, _original, _derivatives = post_media_keys(
        post_id=post_id, media_id=media_id, owner_user_id=auth.user.id
    )
    async with session.begin():
        post = await session.scalar(
            select(Post)
            .where(
                Post.id == post_id,
                Post.author_user_id == auth.user.id,
                Post.deleted_at.is_(None),
                Post.moderation_removed_at.is_(None),
            )
            .with_for_update()
        )
        if post is None:
            raise _neutral_not_found()
        used_sort_orders = set(
            await session.scalars(
                select(PostMedia.sort_order).where(
                    PostMedia.post_id == post.id,
                    PostMedia.deleted_at.is_(None),
                    PostMedia.processing_status.in_(
                        [
                            MediaStatus.AWAITING_UPLOAD,
                            MediaStatus.QUARANTINED,
                            MediaStatus.PROCESSING,
                            MediaStatus.READY,
                        ]
                    ),
                )
            )
        )
        if len(used_sort_orders) >= POST_MEDIA_MAX_COUNT:
            raise auth_error("POST_MEDIA_LIMIT_REACHED", status.HTTP_409_CONFLICT)
        sort_order = next(
            value for value in range(POST_MEDIA_MAX_COUNT) if value not in used_sort_orders
        )
        row = PostMedia(
            id=media_id,
            post_id=post.id,
            owner_user_id=auth.user.id,
            quarantine_storage_key=quarantine,
            original_filename=payload.filename,
            declared_media_type=payload.media_type,
            processing_status=MediaStatus.AWAITING_UPLOAD,
            sort_order=sort_order,
            upload_expires_at=expiry,
        )
        session.add(row)
        _enqueue_job(
            session,
            kind="expire_post_media_upload",
            idempotency_key=f"post-media-expire:{row.id}",
            payload={
                "post_media_id": str(row.id),
                "owner_user_id": str(auth.user.id),
                "upload_expires_at": expiry.isoformat(),
            },
            run_after=expiry,
            settings=settings,
        )
        try:
            grant = await storage.create_upload_grant(
                key=quarantine,
                max_bytes=settings.media_max_input_bytes,
                expires_seconds=settings.s3_upload_grant_seconds,
            )
        except StorageError as exc:
            raise auth_error(
                "MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
    return PostMediaUploadIntentResponse(
        media_id=row.id,
        upload=UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.media_max_input_bytes,
        ),
    )


@router.post("/media/{media_id}/finalize", response_model=PostMediaResponse)
async def finalize_post_media(
    media_id: UUID,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> PostMediaResponse:
    settings = _settings(request)
    too_large = False
    async with session.begin():
        row = await session.scalar(
            select(PostMedia)
            .join(Post, Post.id == PostMedia.post_id)
            .where(
                PostMedia.id == media_id,
                PostMedia.owner_user_id == auth.user.id,
                PostMedia.deleted_at.is_(None),
                Post.author_user_id == auth.user.id,
                Post.deleted_at.is_(None),
                Post.moderation_removed_at.is_(None),
            )
            .with_for_update()
        )
        if row is None:
            raise _neutral_not_found()
        if row.processing_status == MediaStatus.AWAITING_UPLOAD:
            try:
                metadata = await storage.head(key=row.quarantine_storage_key)
            except StorageNotFound as exc:
                raise auth_error("MEDIA_UPLOAD_NOT_FOUND", status.HTTP_409_CONFLICT) from exc
            except StorageError as exc:
                raise auth_error(
                    "MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
                ) from exc
            if metadata.byte_size > settings.media_max_input_bytes:
                row.processing_status = MediaStatus.FAILED
                row.error_code = "MEDIA_FILE_TOO_LARGE"
                too_large = True
            else:
                row.byte_size = metadata.byte_size
                row.processing_status = MediaStatus.QUARANTINED
                _enqueue_job(
                    session,
                    kind="process_post_media",
                    idempotency_key=f"post-media-process:{row.id}",
                    payload={"post_media_id": str(row.id), "owner_user_id": str(auth.user.id)},
                    run_after=utcnow(),
                    settings=settings,
                )
        elif row.processing_status == MediaStatus.FAILED:
            raise auth_error(row.error_code or "MEDIA_PROCESSING_FAILED", status.HTTP_409_CONFLICT)
    if too_large:
        raise auth_error("MEDIA_FILE_TOO_LARGE", status.HTTP_413_CONTENT_TOO_LARGE)
    return PostMediaResponse(id=row.id, state="processing", sort_order=row.sort_order)


@router.delete("/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post_media(
    media_id: UUID,
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> None:
    now = utcnow()
    async with session.begin():
        row = await session.scalar(
            select(PostMedia)
            .join(Post, Post.id == PostMedia.post_id)
            .where(PostMedia.id == media_id, Post.author_user_id == auth.user.id)
            .with_for_update()
        )
        if row is None:
            raise _neutral_not_found()
        if row.deleted_at is not None:
            return
        row.deleted_at = now
        _enqueue_job(
            session,
            kind="delete_post_media_objects",
            idempotency_key=f"post-media-delete:{row.id}:{now.isoformat()}",
            payload={
                "post_media_id": str(row.id),
                "owner_user_id": str(auth.user.id),
                "deleted_at": now.isoformat(),
            },
            run_after=now,
            settings=_settings(request),
        )
