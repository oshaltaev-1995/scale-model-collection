"""Community chronological and personalized distribution endpoints."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, delete, exists, func, or_, select, true
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql import ColumnElement, Select

from scale_model_collection.api.closed_alpha_auth import (
    OptionalParticipantAuth,
    ParticipantAuth,
)
from scale_model_collection.api.community_posts import (
    PostResponse,
    _decode_cursor,
    _encode_cursor,
    _project_posts,
)
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.community_interests import (
    rebuild_post_interests,
    rebuild_user_interests,
)
from scale_model_collection.community_ranking import (
    RANKER_V2_VERSION,
    ForYouCandidateV2,
    ForYouFeatures,
    for_you_ranker_v2,
)
from scale_model_collection.community_recommendations import (
    FATIGUE_LOOKBACK_DAYS,
    NEGATIVE_TERM_INFLUENCE_DAYS,
    DeliveryClaim,
    issue_delivery_token,
    read_delivery_token,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AuthorRecommendationPreference,
    AuthorRecommendationPreferenceKind,
    Post,
    PostAudience,
    PostComment,
    PostImpression,
    PostInterestTerm,
    PostReaction,
    PostViewerPreference,
    PostViewerPreferenceKind,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    User,
    UserBlock,
    UserInterestSignal,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/community/feed", tags=["community-feed"])


class CommunityFeedPage(BaseModel):
    """Stable feed envelope; candidate source remains separate from Post presentation."""

    source: Literal["for_you", "latest", "following"]
    items: list[PostResponse]
    next_cursor: str | None
    impression_tokens: dict[UUID, str] = Field(default_factory=dict)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImpressionBatchRequest(StrictRequest):
    tokens: list[str] = Field(min_length=1, max_length=48)


class ImpressionBatchResponse(BaseModel):
    accepted: int


class PostPreferenceRequest(StrictRequest):
    kind: Literal["hide", "not_interested"]


class RecommendationPreferenceResponse(BaseModel):
    id: UUID
    kind: Literal["hide", "not_interested", "suppress"]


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
    *,
    settings: Settings,
    viewer_user_id: UUID,
    as_of: datetime,
    seed: UUID,
    seen_ids: list[UUID],
) -> str:
    payload = (
        base64.urlsafe_b64encode(
            json.dumps(
                {
                    "v": 2,
                    "r": RANKER_V2_VERSION,
                    "a": as_of.isoformat(),
                    "e": str(seed),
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
) -> tuple[datetime, UUID, list[UUID]]:
    if value is None:
        return utcnow(), uuid4(), []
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
        if payload.get("v") != 2 or payload.get("r") != RANKER_V2_VERSION:
            raise ValueError
        as_of = datetime.fromisoformat(payload["a"])
        seed = UUID(payload["e"])
        seen = [UUID(item) for item in payload["s"]]
        if as_of.tzinfo is None or len(seen) > 256 or len(set(seen)) != len(seen):
            raise ValueError
        return as_of, seed, seen
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        json.JSONDecodeError,
        binascii.Error,
    ) as exc:
        raise auth_error("COMMUNITY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from exc


def _for_you_base_eligible(
    viewer_user_id: UUID, as_of: datetime
) -> tuple[ColumnElement[bool], ...]:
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
        current_public_profile_consent_predicate(PublicProfile),
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        _not_blocked(viewer_user_id),
    )


def _for_you_eligible(viewer_user_id: UUID, as_of: datetime) -> tuple[ColumnElement[bool], ...]:
    return (
        *_for_you_base_eligible(viewer_user_id, as_of),
        ~exists(
            select(PostViewerPreference.id).where(
                PostViewerPreference.viewer_user_id == viewer_user_id,
                PostViewerPreference.post_id == Post.id,
            )
        ),
        ~exists(
            select(AuthorRecommendationPreference.id).where(
                AuthorRecommendationPreference.viewer_user_id == viewer_user_id,
                AuthorRecommendationPreference.author_public_profile_id
                == Post.author_public_profile_id,
            )
        ),
    )


@router.get("/for-you", response_model=CommunityFeedPage)
async def for_you_posts(
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=12_000)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> CommunityFeedPage:
    """Rank a bounded, deduplicated PUBLIC candidate set without exposing rank metadata."""

    viewer_id = auth.user.id
    settings = _settings(request)
    as_of, seed, seen_ids = _read_for_you_cursor(
        cursor, settings=settings, viewer_user_id=viewer_id
    )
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
    term_rows = (
        await session.execute(
            select(PostInterestTerm.post_id, PostInterestTerm.term_id).where(
                PostInterestTerm.post_id.in_(active_ids)
            )
        )
    ).all()
    terms_by_post: dict[UUID, set[UUID]] = {post_id: set() for post_id in active_ids}
    for post_id, term_id in term_rows:
        terms_by_post[post_id].add(term_id)
    negative_terms = set(
        await session.scalars(
            select(PostInterestTerm.term_id)
            .join(
                PostViewerPreference,
                PostViewerPreference.post_id == PostInterestTerm.post_id,
            )
            .where(
                PostViewerPreference.viewer_user_id == viewer_id,
                PostViewerPreference.kind == PostViewerPreferenceKind.NOT_INTERESTED,
                PostViewerPreference.updated_at
                >= as_of - timedelta(days=NEGATIVE_TERM_INFLUENCE_DAYS),
            )
            .distinct()
        )
    )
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
    impression_rows = (
        await session.execute(
            select(
                PostImpression.post_id,
                func.count(PostImpression.id),
                func.max(PostImpression.observed_at),
            )
            .where(
                PostImpression.viewer_user_id == viewer_id,
                PostImpression.post_id.in_(active_ids),
                PostImpression.observed_at >= as_of - timedelta(days=FATIGUE_LOOKBACK_DAYS),
                PostImpression.observed_at <= as_of,
            )
            .group_by(PostImpression.post_id)
        )
    ).all()
    impression_state = {
        post_id: (int(count), last_observed) for post_id, count, last_observed in impression_rows
    }
    profile_ids = [profile.id for _post, profile, _user in contexts]
    author_impression_rows = (
        await session.execute(
            select(Post.author_public_profile_id, func.count(PostImpression.id))
            .join(Post, Post.id == PostImpression.post_id)
            .where(
                PostImpression.viewer_user_id == viewer_id,
                Post.author_public_profile_id.in_(profile_ids),
                PostImpression.observed_at >= as_of - timedelta(days=FATIGUE_LOOKBACK_DAYS),
                PostImpression.observed_at <= as_of,
            )
            .group_by(Post.author_public_profile_id)
        )
    ).all()
    author_impressions = {profile_id: int(count) for profile_id, count in author_impression_rows}
    affinity_ids = {row.id for row in affinity_rows}
    social_ids = {row.id for row in social_rows}
    recent_only_ids = {row.id for row in recent_rows} - affinity_ids - social_ids
    candidates = []
    for post, profile, _user in contexts:
        impression_count, last_impression = impression_state.get(post.id, (0, None))
        terms = frozenset(terms_by_post.get(post.id, set()))
        candidates.append(
            ForYouCandidateV2(
                features=ForYouFeatures(
                    post_id=post.id,
                    published_at=post.created_at,
                    interest_strength=float(cast(Decimal | int, affinity.get(post.id, 0))),
                    followed_author=profile.id in followed_profiles,
                    reaction_count=int(reaction_counts.get(post.id, 0)),
                    comment_count=int(comment_counts.get(post.id, 0)),
                    structured_term_count=len(terms),
                ),
                author_id=profile.id,
                term_ids=terms,
                negative_term_overlap=len(terms & negative_terms),
                impression_count=impression_count,
                last_impression_at=last_impression,
                author_recent_impressions=author_impressions.get(profile.id, 0),
                exploration_eligible=post.id in recent_only_ids,
            )
        )
    ranked = [
        row
        for row in for_you_ranker_v2.rank(candidates, as_of=as_of, seed=seed)
        if row.post_id not in seen_ids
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
            seed=seed,
            seen_ids=next_seen,
        )
        if len(ranked) > limit
        else None
    )
    issued_at = utcnow()
    impression_tokens = {
        post_id: issue_delivery_token(
            settings=settings,
            viewer_user_id=viewer_id,
            claim=DeliveryClaim(
                delivery_id=uuid5(seed, f"{post_id}:{len(seen_ids) + index}"),
                post_id=post_id,
                ranking_version=RANKER_V2_VERSION,
                position=len(seen_ids) + index,
                issued_at=issued_at,
            ),
        )
        for index, post_id in enumerate(page_ids, start=1)
    }
    return CommunityFeedPage(
        source="for_you",
        items=await _project_posts(request, session, storage, page_contexts, viewer_id),
        next_cursor=next_cursor,
        impression_tokens=impression_tokens,
    )


@router.post("/impressions", response_model=ImpressionBatchResponse)
async def acknowledge_impressions(
    payload: ImpressionBatchRequest,
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
) -> ImpressionBatchResponse:
    """Persist only signed, currently eligible recommendations observed by the renderer."""

    now = utcnow()
    try:
        claims = {
            claim.delivery_id: claim
            for claim in (
                read_delivery_token(
                    token,
                    settings=_settings(request),
                    viewer_user_id=auth.user.id,
                    expected_ranking_version=RANKER_V2_VERSION,
                    now=now,
                )
                for token in payload.tokens
            )
        }
    except ValueError as exc:
        raise auth_error(
            "COMMUNITY_IMPRESSION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from exc
    post_ids = {claim.post_id for claim in claims.values()}
    async with session.begin():
        eligible_ids = set(
            await session.scalars(
                select(Post.id)
                .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
                .join(User, User.id == Post.author_user_id)
                .where(Post.id.in_(post_ids), *_for_you_eligible(auth.user.id, now))
            )
        )
        if eligible_ids != post_ids:
            raise auth_error("COMMUNITY_IMPRESSION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        result = await session.execute(
            pg_insert(PostImpression)
            .values(
                [
                    {
                        "id": uuid4(),
                        "viewer_user_id": auth.user.id,
                        "post_id": claim.post_id,
                        "delivery_id": claim.delivery_id,
                        "feed_source": "for_you",
                        "ranking_version": claim.ranking_version,
                        "delivered_position": claim.position,
                        "observed_at": now,
                    }
                    for claim in claims.values()
                ]
            )
            .on_conflict_do_nothing(constraint="uq_post_impressions_viewer_delivery")
            .returning(PostImpression.id)
        )
    return ImpressionBatchResponse(accepted=len(result.scalars().all()))


async def _feedback_post(session: DBSession, *, viewer_user_id: UUID, post_id: UUID) -> Post:
    row = await session.scalar(
        select(Post)
        .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
        .join(User, User.id == Post.author_user_id)
        .where(Post.id == post_id, *_for_you_base_eligible(viewer_user_id, utcnow()))
    )
    if row is None:
        raise auth_error("COMMUNITY_POST_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


@router.put("/preferences/posts/{post_id}", response_model=RecommendationPreferenceResponse)
async def set_post_preference(
    payload: PostPreferenceRequest,
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    post_id: Annotated[UUID, Path()],
) -> RecommendationPreferenceResponse:
    kind = PostViewerPreferenceKind(payload.kind)
    now = utcnow()
    async with session.begin():
        post = await _feedback_post(session, viewer_user_id=auth.user.id, post_id=post_id)
        preference_id = await session.scalar(
            pg_insert(PostViewerPreference)
            .values(
                id=uuid4(),
                viewer_user_id=auth.user.id,
                post_id=post.id,
                kind=kind,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_update(
                constraint="uq_post_viewer_preferences_viewer_post",
                set_={"kind": kind, "updated_at": now},
            )
            .returning(PostViewerPreference.id)
        )
        if preference_id is None:
            raise RuntimeError("post recommendation preference was not persisted")
        audit(
            session,
            action="community.recommendation_preference_set",
            actor_user_id=auth.user.id,
            target_user_id=auth.user.id,
            resource_type="post",
            resource_id=post.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"kind": kind.value},
        )
    return RecommendationPreferenceResponse(id=preference_id, kind=kind.value)


@router.delete("/preferences/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_post_preference(
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    post_id: Annotated[UUID, Path()],
) -> Response:
    async with session.begin():
        await session.execute(
            delete(PostViewerPreference).where(
                PostViewerPreference.viewer_user_id == auth.user.id,
                PostViewerPreference.post_id == post_id,
            )
        )
        audit(
            session,
            action="community.recommendation_preference_cleared",
            actor_user_id=auth.user.id,
            target_user_id=auth.user.id,
            resource_type="post",
            resource_id=post_id,
            request_id=getattr(request.state, "request_id", None),
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/preferences/authors/{handle}", response_model=RecommendationPreferenceResponse)
async def suppress_recommendation_author(
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    handle: Annotated[str, Path(min_length=1, max_length=64)],
) -> RecommendationPreferenceResponse:
    now = utcnow()
    async with session.begin():
        profile = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.handle == handle.casefold(),
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                PublicProfile.owner_user_id != auth.user.id,
            )
        )
        if profile is None:
            raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        preference_id = await session.scalar(
            pg_insert(AuthorRecommendationPreference)
            .values(
                id=uuid4(),
                viewer_user_id=auth.user.id,
                author_public_profile_id=profile.id,
                kind=AuthorRecommendationPreferenceKind.SUPPRESS,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_update(
                constraint="uq_author_recommendation_preferences_viewer_author",
                set_={"updated_at": now},
            )
            .returning(AuthorRecommendationPreference.id)
        )
        if preference_id is None:
            raise RuntimeError("author recommendation preference was not persisted")
        audit(
            session,
            action="community.recommendation_author_suppressed",
            actor_user_id=auth.user.id,
            target_user_id=auth.user.id,
            resource_type="public_profile",
            resource_id=profile.id,
            request_id=getattr(request.state, "request_id", None),
        )
    return RecommendationPreferenceResponse(id=preference_id, kind="suppress")


@router.delete("/preferences/authors/{handle}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_recommendation_author(
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    handle: Annotated[str, Path(min_length=1, max_length=64)],
) -> Response:
    async with session.begin():
        profile_id = await session.scalar(
            select(PublicProfile.id).where(PublicProfile.handle == handle.casefold())
        )
        if profile_id is not None:
            await session.execute(
                delete(AuthorRecommendationPreference).where(
                    AuthorRecommendationPreference.viewer_user_id == auth.user.id,
                    AuthorRecommendationPreference.author_public_profile_id == profile_id,
                )
            )
            audit(
                session,
                action="community.recommendation_author_restored",
                actor_user_id=auth.user.id,
                target_user_id=auth.user.id,
                resource_type="public_profile",
                resource_id=profile_id,
                request_id=getattr(request.state, "request_id", None),
            )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/latest", response_model=CommunityFeedPage)
async def latest_posts(
    request: Request,
    auth: OptionalParticipantAuth,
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
        current_public_profile_consent_predicate(PublicProfile),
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
    auth: ParticipantAuth,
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
            current_public_profile_consent_predicate(PublicProfile),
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
