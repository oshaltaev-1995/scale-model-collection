"""COMMUNITY-3 chronological Community distribution endpoints."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import and_, exists, func, or_, select, true
from sqlalchemy.sql import ColumnElement, Select

from scale_model_collection.api.community_posts import (
    PostResponse,
    _decode_cursor,
    _encode_cursor,
    _project_posts,
)
from scale_model_collection.auth import CurrentAuth, DBSession, OptionalAuth, auth_error
from scale_model_collection.community_interests import (
    rebuild_post_interests,
    rebuild_user_interests,
)
from scale_model_collection.community_ranking import (
    RANKER_VERSION,
    ForYouFeatures,
    for_you_ranker_v1,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Post,
    PostAudience,
    PostComment,
    PostInterestTerm,
    PostReaction,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    User,
    UserBlock,
    UserInterestSignal,
    UserStatus,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/community/feed", tags=["community-feed"])


class CommunityFeedPage(BaseModel):
    """Stable feed envelope; candidate source remains separate from Post presentation."""

    source: Literal["for_you", "latest", "following"]
    items: list[PostResponse]
    next_cursor: str | None


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]

FOR_YOU_AFFINITY_LIMIT = 96
FOR_YOU_SOCIAL_LIMIT = 64
FOR_YOU_RECENT_LIMIT = 96


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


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
    source: Literal["for_you", "latest", "following"],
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


def _for_you_cursor(
    *, settings: Settings, viewer_user_id: UUID, as_of: datetime, seen_ids: list[UUID]
) -> str:
    payload = (
        base64.urlsafe_b64encode(
            json.dumps(
                {
                    "v": 1,
                    "r": RANKER_VERSION,
                    "a": as_of.isoformat(),
                    "s": [str(item) for item in seen_ids],
                },
                separators=(",", ":"),
                sort_keys=True,
            ).encode()
        )
        .decode()
        .rstrip("=")
    )
    signature = hmac.new(
        settings.csrf_signing_secret.get_secret_value().encode(),
        f"{viewer_user_id}:{payload}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{signature}"


def _read_for_you_cursor(
    value: str | None, *, settings: Settings, viewer_user_id: UUID
) -> tuple[datetime, list[UUID]]:
    if value is None:
        return utcnow(), []
    try:
        payload_text, signature = value.rsplit(".", 1)
        expected = hmac.new(
            settings.csrf_signing_secret.get_secret_value().encode(),
            f"{viewer_user_id}:{payload_text}".encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        payload = json.loads(
            base64.b64decode(
                payload_text + "=" * (-len(payload_text) % 4), altchars=b"-_", validate=True
            )
        )
        if payload.get("v") != 1 or payload.get("r") != RANKER_VERSION:
            raise ValueError
        as_of = datetime.fromisoformat(payload["a"])
        seen = [UUID(item) for item in payload["s"]]
        if as_of.tzinfo is None or len(seen) > 256 or len(set(seen)) != len(seen):
            raise ValueError
        return as_of, seen
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        json.JSONDecodeError,
        binascii.Error,
    ) as exc:
        raise auth_error("COMMUNITY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from exc


def _for_you_eligible(viewer_user_id: UUID, as_of: datetime) -> tuple[ColumnElement[bool], ...]:
    return (
        Post.audience == PostAudience.PUBLIC,
        Post.body.is_not(None),
        Post.deleted_at.is_(None),
        Post.moderation_removed_at.is_(None),
        Post.author_erased_at.is_(None),
        Post.author_user_id.is_not(None),
        Post.author_user_id != viewer_user_id,
        Post.created_at <= as_of,
        PublicProfile.status == PublicProfileStatus.ACTIVE,
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        _not_blocked(viewer_user_id),
    )


@router.get("/for-you", response_model=CommunityFeedPage)
async def for_you_posts(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=12_000)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> CommunityFeedPage:
    """Rank a bounded, deduplicated PUBLIC candidate set without exposing rank metadata."""

    viewer_id = auth.user.id
    settings = _settings(request)
    as_of, seen_ids = _read_for_you_cursor(cursor, settings=settings, viewer_user_id=viewer_id)
    async with session.begin():
        await rebuild_user_interests(session, viewer_id)
        potential_affinity_ids = list(
            await session.scalars(
                select(Post.id)
                .join(PostInterestTerm, PostInterestTerm.post_id == Post.id)
                .join(
                    UserInterestSignal,
                    and_(
                        UserInterestSignal.term_id == PostInterestTerm.term_id,
                        UserInterestSignal.user_id == viewer_id,
                    ),
                )
                .where(Post.created_at <= as_of)
                .group_by(Post.id, Post.created_at)
                .order_by(Post.created_at.desc(), Post.id.desc())
                .limit(FOR_YOU_AFFINITY_LIMIT)
            )
        )
        recent_ids = list(
            await session.scalars(
                select(Post.id)
                .where(Post.created_at <= as_of)
                .order_by(Post.created_at.desc(), Post.id.desc())
                .limit(FOR_YOU_AFFINITY_LIMIT + FOR_YOU_SOCIAL_LIMIT + FOR_YOU_RECENT_LIMIT)
            )
        )
        await rebuild_post_interests(
            session, list(dict.fromkeys([*potential_affinity_ids, *recent_ids]))
        )

    eligible = _for_you_eligible(viewer_id, as_of)
    base_join = (
        select(Post.id, Post.created_at)
        .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
        .join(User, User.id == Post.author_user_id)
    )
    affinity_rows = (
        await session.execute(
            base_join.join(PostInterestTerm, PostInterestTerm.post_id == Post.id)
            .join(
                UserInterestSignal,
                and_(
                    UserInterestSignal.term_id == PostInterestTerm.term_id,
                    UserInterestSignal.user_id == viewer_id,
                ),
            )
            .where(*eligible)
            .group_by(Post.id, Post.created_at)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(FOR_YOU_AFFINITY_LIMIT)
        )
    ).all()
    social_rows = (
        await session.execute(
            base_join.join(
                PublicProfileFollow,
                and_(
                    PublicProfileFollow.followed_public_profile_id == PublicProfile.id,
                    PublicProfileFollow.follower_user_id == viewer_id,
                ),
            )
            .where(*eligible)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(FOR_YOU_SOCIAL_LIMIT)
        )
    ).all()
    recent_rows = (
        await session.execute(
            base_join.where(*eligible)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(FOR_YOU_RECENT_LIMIT)
        )
    ).all()
    candidate_ids = list(
        dict.fromkeys(
            [row.id for row in affinity_rows]
            + [row.id for row in social_rows]
            + [row.id for row in recent_rows]
        )
    )
    if not candidate_ids:
        return CommunityFeedPage(source="for_you", items=[], next_cursor=None)

    contexts = list(
        (
            await session.execute(
                select(Post, PublicProfile, User)
                .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
                .join(User, User.id == Post.author_user_id)
                .where(Post.id.in_(candidate_ids), *eligible)
            )
        ).all()
    )
    active_ids = [post.id for post, _profile, _user in contexts]
    affinity_rows_with_strength = (
        await session.execute(
            select(PostInterestTerm.post_id, func.sum(UserInterestSignal.strength))
            .join(
                UserInterestSignal,
                and_(
                    UserInterestSignal.term_id == PostInterestTerm.term_id,
                    UserInterestSignal.user_id == viewer_id,
                ),
            )
            .where(PostInterestTerm.post_id.in_(active_ids))
            .group_by(PostInterestTerm.post_id)
        )
    ).all()
    affinity: dict[UUID, Decimal] = {
        post_id: strength for post_id, strength in affinity_rows_with_strength
    }
    term_count_rows = (
        await session.execute(
            select(PostInterestTerm.post_id, func.count())
            .where(PostInterestTerm.post_id.in_(active_ids))
            .group_by(PostInterestTerm.post_id)
        )
    ).all()
    term_counts: dict[UUID, int] = {post_id: count for post_id, count in term_count_rows}
    reaction_count_rows = (
        await session.execute(
            select(PostReaction.post_id, func.count())
            .where(PostReaction.post_id.in_(active_ids))
            .group_by(PostReaction.post_id)
        )
    ).all()
    reaction_counts: dict[UUID, int] = {post_id: count for post_id, count in reaction_count_rows}
    comment_count_rows = (
        await session.execute(
            select(PostComment.post_id, func.count())
            .where(
                PostComment.post_id.in_(active_ids),
                PostComment.deleted_at.is_(None),
                PostComment.moderation_removed_at.is_(None),
            )
            .group_by(PostComment.post_id)
        )
    ).all()
    comment_counts: dict[UUID, int] = {post_id: count for post_id, count in comment_count_rows}
    followed_profiles = set(
        await session.scalars(
            select(PublicProfileFollow.followed_public_profile_id).where(
                PublicProfileFollow.follower_user_id == viewer_id,
                PublicProfileFollow.followed_public_profile_id.in_(
                    [profile.id for _post, profile, _user in contexts]
                ),
            )
        )
    )
    features = [
        ForYouFeatures(
            post_id=post.id,
            published_at=post.created_at,
            interest_strength=float(cast(Decimal | int, affinity.get(post.id, 0))),
            followed_author=profile.id in followed_profiles,
            reaction_count=int(reaction_counts.get(post.id, 0)),
            comment_count=int(comment_counts.get(post.id, 0)),
            structured_term_count=int(term_counts.get(post.id, 0)),
        )
        for post, profile, _user in contexts
    ]
    ranked = [
        row for row in for_you_ranker_v1.rank(features, as_of=as_of) if row.post_id not in seen_ids
    ]
    page_ids = [row.post_id for row in ranked[:limit]]
    context_by_id = {post.id: (post, profile, user) for post, profile, user in contexts}
    page_contexts = [context_by_id[post_id] for post_id in page_ids]
    next_seen = [*seen_ids, *page_ids]
    next_cursor = (
        _for_you_cursor(
            settings=settings,
            viewer_user_id=viewer_id,
            as_of=as_of,
            seen_ids=next_seen,
        )
        if len(ranked) > limit
        else None
    )
    return CommunityFeedPage(
        source="for_you",
        items=await _project_posts(request, session, storage, page_contexts, viewer_id),
        next_cursor=next_cursor,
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
