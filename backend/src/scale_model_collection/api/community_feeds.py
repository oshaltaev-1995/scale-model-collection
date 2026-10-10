"""COMMUNITY-3 chronological Community distribution endpoints."""

from __future__ import annotations

from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import and_, exists, or_, select, true
from sqlalchemy.sql import ColumnElement, Select

from scale_model_collection.api.community_posts import (
    PostResponse,
    _decode_cursor,
    _encode_cursor,
    _project_posts,
)
from scale_model_collection.auth import CurrentAuth, DBSession, OptionalAuth
from scale_model_collection.models import (
    Post,
    PostAudience,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/community/feed", tags=["community-feed"])


class CommunityFeedPage(BaseModel):
    """Stable feed envelope; candidate source remains separate from Post presentation."""

    source: Literal["latest", "following"]
    items: list[PostResponse]
    next_cursor: str | None


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _before_predicate(cursor: str | None) -> ColumnElement[bool]:
    before_created, before_id = _decode_cursor(cursor)
    if before_created is None or before_id is None:
        return true()
    return or_(
        Post.created_at < before_created,
        and_(Post.created_at == before_created, Post.id < before_id),
    )


def _not_blocked(viewer_user_id: UUID) -> ColumnElement[bool]:
    return ~exists(
        select(UserBlock.id).where(
            or_(
                and_(
                    UserBlock.blocker_user_id == viewer_user_id,
                    UserBlock.blocked_user_id == Post.author_user_id,
                ),
                and_(
                    UserBlock.blocker_user_id == Post.author_user_id,
                    UserBlock.blocked_user_id == viewer_user_id,
                ),
            )
        )
    )


async def _page(
    request: Request,
    session: DBSession,
    storage: ObjectStorage,
    statement: Select[tuple[Post, PublicProfile, User]],
    *,
    source: Literal["latest", "following"],
    viewer_user_id: UUID | None,
    limit: int,
) -> CommunityFeedPage:
    rows = list((await session.execute(statement)).all())
    has_more = len(rows) > limit
    contexts = [(row[0], row[1], row[2]) for row in rows[:limit]]
    return CommunityFeedPage(
        source=source,
        items=await _project_posts(
            request,
            session,
            storage,
            contexts,
            viewer_user_id,
        ),
        next_cursor=_encode_cursor(contexts[-1][0]) if has_more and contexts else None,
    )


@router.get("/latest", response_model=CommunityFeedPage)
async def latest_posts(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> CommunityFeedPage:
    """Return globally discoverable Posts in deterministic reverse chronology."""

    viewer_id = auth.user.id if auth else None
    live_author = and_(
        Post.author_erased_at.is_(None),
        PublicProfile.status == PublicProfileStatus.ACTIVE,
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
    )
    erased_author = and_(
        Post.author_erased_at.is_not(None),
        Post.author_user_id.is_(None),
        Post.author_public_profile_id.is_(None),
    )
    predicates: list[ColumnElement[bool]] = [
        Post.audience == PostAudience.PUBLIC,
        Post.body.is_not(None),
        Post.deleted_at.is_(None),
        Post.moderation_removed_at.is_(None),
        or_(live_author, erased_author),
        _before_predicate(cursor),
    ]
    if viewer_id is not None:
        predicates.append(_not_blocked(viewer_id))
    statement = (
        select(Post, PublicProfile, User)
        .outerjoin(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
        .outerjoin(User, User.id == Post.author_user_id)
        .where(*predicates)
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit + 1)
    )
    return await _page(
        request,
        session,
        storage,
        statement,
        source="latest",
        viewer_user_id=viewer_id,
        limit=limit,
    )


@router.get("/following", response_model=CommunityFeedPage)
async def following_posts(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> CommunityFeedPage:
    """Return current Posts from current effective follows, without ranking."""

    viewer_id = auth.user.id
    statement = (
        select(Post, PublicProfile, User)
        .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
        .join(User, User.id == Post.author_user_id)
        .join(
            PublicProfileFollow,
            and_(
                PublicProfileFollow.followed_public_profile_id == PublicProfile.id,
                PublicProfileFollow.follower_user_id == viewer_id,
            ),
        )
        .where(
            Post.audience.in_([PostAudience.PUBLIC, PostAudience.FOLLOWERS]),
            Post.body.is_not(None),
            Post.deleted_at.is_(None),
            Post.moderation_removed_at.is_(None),
            Post.author_erased_at.is_(None),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            _not_blocked(viewer_id),
            _before_predicate(cursor),
        )
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit + 1)
    )
    return await _page(
        request,
        session,
        storage,
        statement,
        source="following",
        viewer_user_id=viewer_id,
        limit=limit,
    )
