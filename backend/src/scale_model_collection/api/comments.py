"""P6.1 anonymous comment reads and authenticated author mutations."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.auth import DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.comments import (
    COMMENT_BODY_MAX_LENGTH,
    CommentAuthorUnavailableError,
    CommentEntry,
    CommentTargetUnavailableError,
    CommentValidationError,
    create_comment,
    delete_own_comment,
    list_comments,
)
from scale_model_collection.public_profiles import PUBLIC_PROFILE_HANDLE_MAX_LENGTH

item_router = APIRouter(prefix="/api/v1/public-profiles", tags=["public-item-comments"])
comment_router = APIRouter(prefix="/api/v1/comments", tags=["public-item-comments"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CommentCreateRequest(StrictRequest):
    body: str = Field(min_length=1, max_length=COMMENT_BODY_MAX_LENGTH)


class CommentAuthorResponse(BaseModel):
    handle: str
    display_name: str


class PublicItemCommentResponse(BaseModel):
    id: UUID
    author: CommentAuthorResponse
    body: str
    created_at: datetime


class PublicItemCommentPageResponse(BaseModel):
    comments: list[PublicItemCommentResponse]
    page: int
    page_size: int
    total: int


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _target_unavailable() -> Exception:
    return auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)


def _parsed_uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise _target_unavailable() from error


def _response(entry: CommentEntry) -> PublicItemCommentResponse:
    return PublicItemCommentResponse(
        id=entry.comment.id,
        author=CommentAuthorResponse(
            handle=entry.author.handle,
            display_name=entry.author.display_name,
        ),
        body=entry.comment.body,
        created_at=entry.comment.created_at,
    )


@item_router.get(
    "/{handle}/items/{public_item_id}/comments",
    response_model=PublicItemCommentPageResponse,
)
async def get_public_item_comments(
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
    return PublicItemCommentPageResponse(
        comments=[_response(entry) for entry in result.entries],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@item_router.post(
    "/{handle}/items/{public_item_id}/comments",
    response_model=PublicItemCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_public_item_comment(
    payload: CommentCreateRequest,
    request: Request,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> PublicItemCommentResponse:
    try:
        async with session.begin():
            entry = await create_comment(
                session,
                author_user_id=auth.user.id,
                handle=handle,
                item_id=_parsed_uuid(public_item_id),
                body=payload.body,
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
    except CommentAuthorUnavailableError as error:
        raise auth_error(
            "COMMENT_PUBLIC_PROFILE_REQUIRED",
            status.HTTP_409_CONFLICT,
        ) from error
    except CommentValidationError as error:
        raise auth_error("COMMENT_BODY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    return _response(entry)


@comment_router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_public_item_comment(
    comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    request: Request,
    auth: UnsafeAuth,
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
