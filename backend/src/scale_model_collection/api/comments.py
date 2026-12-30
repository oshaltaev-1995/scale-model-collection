"""P6.2 public Item thread reads and authenticated author mutations."""

from datetime import datetime
from typing import Annotated, Literal, NoReturn, cast
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.api.closed_alpha_auth import ParticipantUnsafeAuth
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.auth import DBSession, OptionalAuth, audit, auth_error
from scale_model_collection.comments import (
    COMMENT_BODY_MAX_LENGTH,
    CommentAuthorUnavailableError,
    CommentEntry,
    CommentReplyTargetInvalidError,
    CommentTargetUnavailableError,
    CommentUnavailableError,
    CommentValidationError,
    CommentWordingRejected,
    RootThreadEntry,
    create_comment,
    create_reply,
    delete_own_comment,
    edit_own_comment,
    list_comments,
    list_replies,
)
from scale_model_collection.community_abuse import (
    CommunityPostingRestrictedError,
    CommunityRateLimitedError,
)
from scale_model_collection.config import Settings
from scale_model_collection.mentions import CommentMentionLimitError
from scale_model_collection.public_profiles import PUBLIC_PROFILE_HANDLE_MAX_LENGTH

item_router = APIRouter(prefix="/api/v1/public-profiles", tags=["public-item-comments"])
comment_router = APIRouter(prefix="/api/v1/comments", tags=["public-item-comments"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CommentBodyRequest(StrictRequest):
    body: str = Field(min_length=1, max_length=COMMENT_BODY_MAX_LENGTH)


class CommentAuthorResponse(BaseModel):
    handle: str
    display_name: str


class CommentMentionResponse(BaseModel):
    handle: str


class PublicItemCommentResponse(BaseModel):
    can_report: bool = Field(default=True, exclude_if=lambda value: value)
    kind: Literal["comment"] = "comment"
    id: UUID
    author: CommentAuthorResponse
    body: str
    created_at: datetime
    edited_at: datetime | None
    mentions: list[CommentMentionResponse]


class PublicItemRootCommentResponse(PublicItemCommentResponse):
    replies: list[PublicItemCommentResponse]
    reply_count: int
    has_more_replies: bool


class PublicItemUnavailableRootResponse(BaseModel):
    kind: Literal["unavailable"] = "unavailable"
    id: UUID
    replies: list[PublicItemCommentResponse]
    reply_count: int
    has_more_replies: bool


PublicItemRootResponse = Annotated[
    PublicItemRootCommentResponse | PublicItemUnavailableRootResponse,
    Field(discriminator="kind"),
]


class PublicItemCommentPageResponse(BaseModel):
    comments: list[PublicItemRootResponse]
    page: int
    page_size: int
    total: int
    comment_count: int


class PublicItemReplyPageResponse(BaseModel):
    replies: list[PublicItemCommentResponse]
    page: int
    page_size: int
    total: int


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _target_unavailable() -> Exception:
    return auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)


def _comment_unavailable() -> Exception:
    return auth_error("COMMENT_UNAVAILABLE", status.HTTP_404_NOT_FOUND)


def _parsed_uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise _target_unavailable() from error


def _response(entry: CommentEntry, *, signed_in: bool = True) -> PublicItemCommentResponse:
    return PublicItemCommentResponse(
        can_report=not signed_in or entry.can_report,
        id=entry.comment.id,
        author=CommentAuthorResponse(
            handle=entry.author.handle,
            display_name=entry.author.display_name,
        ),
        body=entry.comment.body,
        created_at=entry.comment.created_at,
        edited_at=entry.comment.edited_at,
        mentions=[CommentMentionResponse(handle=profile.handle) for profile in entry.mentions],
    )


def _root_response(entry: RootThreadEntry, *, signed_in: bool) -> PublicItemRootResponse:
    replies = [_response(reply, signed_in=signed_in) for reply in entry.replies]
    common = {
        "id": entry.root_id,
        "replies": replies,
        "reply_count": entry.reply_count,
        "has_more_replies": entry.reply_count > len(replies),
    }
    if entry.root is None:
        return PublicItemUnavailableRootResponse(**common)
    root = _response(entry.root, signed_in=signed_in)
    return PublicItemRootCommentResponse(
        **root.model_dump(),
        replies=replies,
        reply_count=entry.reply_count,
        has_more_replies=entry.reply_count > len(replies),
    )


def _raise_body_or_author(error: Exception) -> NoReturn:
    if isinstance(error, CommentAuthorUnavailableError):
        raise auth_error("COMMENT_PUBLIC_PROFILE_REQUIRED", status.HTTP_409_CONFLICT) from error
    if isinstance(error, CommentWordingRejected):
        raise auth_error(
            "COMMUNITY_WORDING_REJECTED", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    if isinstance(error, CommentValidationError):
        raise auth_error("COMMENT_BODY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    if isinstance(error, CommentMentionLimitError):
        raise auth_error(
            "COMMENT_MENTION_LIMIT_EXCEEDED", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    raise error


def _raise_abuse_control(error: Exception) -> NoReturn:
    if isinstance(error, CommunityPostingRestrictedError):
        raise auth_error(
            "COMMUNITY_POSTING_RESTRICTED",
            status.HTTP_403_FORBIDDEN,
            expires_at=error.expires_at.isoformat(),
        ) from error
    if isinstance(error, CommunityRateLimitedError):
        raise auth_error(
            "RATE_LIMITED",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=error.retry_after_seconds,
        ) from error
    raise error


@item_router.get(
    "/{handle}/items/{public_item_id}/comments",
    response_model=PublicItemCommentPageResponse,
)
async def get_public_item_comments(
    auth: OptionalAuth,
    response: Response,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PublicItemCommentPageResponse:
    try:
        result = await list_comments(
            session,
            handle=handle,
            item_id=_parsed_uuid(public_item_id),
            page=page,
            page_size=page_size,
        )
    except CommentTargetUnavailableError as error:
        raise _target_unavailable() from error
    response.headers["Cache-Control"] = "private, no-store"
    return PublicItemCommentPageResponse(
        comments=[_root_response(entry, signed_in=auth is not None) for entry in result.entries],
        page=page,
        page_size=page_size,
        total=result.total,
        comment_count=result.comment_count,
    )


@item_router.post(
    "/{handle}/items/{public_item_id}/comments",
    response_model=PublicItemCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_public_item_comment(
    payload: CommentBodyRequest,
    request: Request,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> PublicItemCommentResponse:
    require_community_text(payload.body)
    try:
        async with session.begin():
            entry = await create_comment(
                session,
                author_user_id=auth.user.id,
                handle=handle,
                item_id=_parsed_uuid(public_item_id),
                body=payload.body,
                settings=cast(Settings, request.app.state.settings),
            )
            audit(
                session,
                action="public_item_comment.created",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="public_item_comment",
                resource_id=entry.comment.id,
                request_id=_request_id(request),
                metadata={"collection_item_id": str(entry.comment.collection_item_id)},
            )
    except CommentTargetUnavailableError as error:
        raise _target_unavailable() from error
    except (
        CommentAuthorUnavailableError,
        CommentValidationError,
        CommentMentionLimitError,
    ) as error:
        _raise_body_or_author(error)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as error:
        _raise_abuse_control(error)
    return _response(entry)


@comment_router.get(
    "/{root_comment_id}/replies",
    response_model=PublicItemReplyPageResponse,
)
async def get_public_item_comment_replies(
    auth: OptionalAuth,
    response: Response,
    root_comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PublicItemReplyPageResponse:
    try:
        result = await list_replies(
            session,
            root_id=_parsed_uuid(root_comment_id),
            page=page,
            page_size=page_size,
        )
    except CommentTargetUnavailableError as error:
        raise _target_unavailable() from error
    response.headers["Cache-Control"] = "private, no-store"
    return PublicItemReplyPageResponse(
        replies=[_response(entry, signed_in=auth is not None) for entry in result.entries],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@comment_router.post(
    "/{root_comment_id}/replies",
    response_model=PublicItemCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_public_item_comment_reply(
    payload: CommentBodyRequest,
    request: Request,
    root_comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> PublicItemCommentResponse:
    require_community_text(payload.body)
    try:
        async with session.begin():
            entry = await create_reply(
                session,
                author_user_id=auth.user.id,
                root_id=_parsed_uuid(root_comment_id),
                body=payload.body,
                settings=cast(Settings, request.app.state.settings),
            )
            audit(
                session,
                action="public_item_comment.replied",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="public_item_comment",
                resource_id=entry.comment.id,
                request_id=_request_id(request),
                metadata={"root_comment_id": root_comment_id},
            )
    except CommentTargetUnavailableError as error:
        raise _target_unavailable() from error
    except CommentReplyTargetInvalidError as error:
        raise auth_error("DISCUSSION_REPLY_TARGET_INVALID", status.HTTP_409_CONFLICT) from error
    except (
        CommentAuthorUnavailableError,
        CommentValidationError,
        CommentMentionLimitError,
    ) as error:
        _raise_body_or_author(error)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as error:
        _raise_abuse_control(error)
    return _response(entry)


@comment_router.patch(
    "/{comment_id}",
    response_model=PublicItemCommentResponse,
)
async def patch_public_item_comment(
    payload: CommentBodyRequest,
    request: Request,
    comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> PublicItemCommentResponse:
    require_community_text(payload.body)
    try:
        async with session.begin():
            entry = await edit_own_comment(
                session,
                author_user_id=auth.user.id,
                comment_id=_parsed_uuid(comment_id),
                body=payload.body,
                settings=cast(Settings, request.app.state.settings),
            )
            audit(
                session,
                action="public_item_comment.edited",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="public_item_comment",
                resource_id=entry.comment.id,
                request_id=_request_id(request),
            )
    except (CommentTargetUnavailableError, CommentUnavailableError) as error:
        raise _comment_unavailable() from error
    except (CommentValidationError, CommentMentionLimitError) as error:
        _raise_body_or_author(error)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as error:
        _raise_abuse_control(error)
    return _response(entry)


@comment_router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_public_item_comment(
    comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    request: Request,
    auth: ParticipantUnsafeAuth,
    session: DBSession,
) -> None:
    try:
        parsed_id = UUID(comment_id)
    except ValueError:
        return
    async with session.begin():
        comment = await delete_own_comment(
            session,
            author_user_id=auth.user.id,
            comment_id=parsed_id,
        )
        if comment is not None:
            audit(
                session,
                action="public_item_comment.deleted",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="public_item_comment",
                resource_id=comment.id,
                request_id=_request_id(request),
            )
