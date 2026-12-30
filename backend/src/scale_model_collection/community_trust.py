"""Conservative, domain-neutral Community submission safety boundary."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import Protocol
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    Post,
    PostAudience,
    PostComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.moderation_text import explicit_attack, needs_attention
from scale_model_collection.public_profile_consent import current_public_profile_consent_predicate
from scale_model_collection.security import utcnow

RECENT_CONTENT_LIMIT = 20
RECENT_CONTENT_WINDOW = timedelta(minutes=10)
DELETE_LOOP_THRESHOLD = 5

_SPACE_RE = re.compile(r"\s+", re.UNICODE)
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_WEB_LINK_RE = re.compile(r"(?i)(?:https?://|www\.)\S+")
_UNSAFE_SCHEME_RE = re.compile(
    r"(?i)(?:^|[\s(<])(?:(?:javascript|vbscript)\s*:|data\s*:\s*text/html)"
)


class CommunityContentKind(StrEnum):
    POST = "post"
    COMMENT = "comment"


class CommunityModerationDecision(StrEnum):
    ALLOW = "allow"
    REVIEW = "review"
    REJECT_DIRECT_ATTACK = "reject_direct_attack"
    REJECT_OBVIOUS_SPAM = "reject_obvious_spam"


class ProviderModerationDecision(StrEnum):
    ALLOW = "allow"
    REVIEW = "review"


@dataclass(frozen=True)
class ModerationProviderRequest:
    content_kind: CommunityContentKind
    body: str


@dataclass(frozen=True)
class ModerationProviderResult:
    decision: ProviderModerationDecision
    category: str | None = None


class ModerationAssessmentProvider(Protocol):
    """Optional provider seam; providers may request review but never punish accounts."""

    async def assess(self, request: ModerationProviderRequest) -> ModerationProviderResult: ...


class LocalTextReviewer:
    """Only receives a public text. No external API or transcript."""

    async def assess(self, request: ModerationProviderRequest) -> ModerationProviderResult:
        return ModerationProviderResult(
            ProviderModerationDecision.REVIEW
            if needs_attention(request.body)
            else ProviderModerationDecision.ALLOW
        )


PUBLIC_TEXT_REVIEWER = LocalTextReviewer()


@dataclass(frozen=True)
class CommunityModerationAssessment:
    decision: CommunityModerationDecision
    rule: str | None
    fingerprint: str


def normalize_content(value: str) -> str:
    """Return a deterministic comparison form without persisting another plaintext copy."""

    normalized = unicodedata.normalize("NFKC", value).casefold()
    return _SPACE_RE.sub(" ", normalized).strip()


def content_fingerprint(value: str) -> str:
    return hashlib.sha256(normalize_content(value).encode("utf-8")).hexdigest()


def _token_similarity(left: str, right: str) -> float:
    left_tokens = set(_TOKEN_RE.findall(left))
    right_tokens = set(_TOKEN_RE.findall(right))
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def _link_hosts(value: str) -> set[str]:
    hosts = set()
    for match in _WEB_LINK_RE.finditer(value):
        link = match.group()
        try:
            host = urlsplit("//" + link if link.startswith("www.") else link).hostname
        except ValueError:
            continue
        name = (host or "").removeprefix("www.").rstrip(".,;:!?")
        if name:
            hosts.add(name)
    return hosts


def _repeated_link_campaign(body: str, recent: list[str]) -> bool:
    # Varying links on the same host are a weak signal. Require repeated
    # substantial wording too, even on a Post with a linked catalogue item.
    copy = _WEB_LINK_RE.sub(" ", body)
    if len(recent) < 2 or len(set(_TOKEN_RE.findall(copy))) < 6:
        return False
    hosts = _link_hosts(body)
    if not hosts:
        return False
    seen: set[str] = set()
    for previous in recent:
        shared = hosts & _link_hosts(previous)
        if shared and _token_similarity(copy, _WEB_LINK_RE.sub(" ", previous)) >= 0.9:
            if shared & seen:
                return True
            seen.update(shared)
    return False


async def _public_comment_campaign(
    session: AsyncSession, *, user_id: UUID, post_id: UUID, normalized: str
) -> bool:
    """Compare only this author's recent public comments, one vote per other Post."""
    wording = _WEB_LINK_RE.sub(" ", normalized)
    words = set(_TOKEN_RE.findall(wording))
    hosts = _link_hosts(normalized)
    if len(words) < (3 if hosts else 6):
        return False

    cutoff = utcnow() - RECENT_CONTENT_WINDOW
    blocked = (
        select(UserBlock.id)
        .where(
            or_(
                and_(
                    UserBlock.blocker_user_id == user_id,
                    UserBlock.blocked_user_id == Post.author_user_id,
                ),
                and_(
                    UserBlock.blocked_user_id == user_id,
                    UserBlock.blocker_user_id == Post.author_user_id,
                ),
            )
        )
        .exists()
    )
    recent = await session.execute(
        select(PostComment.post_id, PostComment.body)
        .join(Post, Post.id == PostComment.post_id)
        .join(PublicProfile, PublicProfile.id == Post.author_public_profile_id)
        .join(User, User.id == Post.author_user_id)
        .where(
            PostComment.author_user_id == user_id,
            PostComment.post_id != post_id,
            or_(PostComment.created_at > cutoff, PostComment.edited_at > cutoff),
            PostComment.deleted_at.is_(None),
            PostComment.moderation_removed_at.is_(None),
            PostComment.body.is_not(None),
            Post.audience == PostAudience.PUBLIC,
            Post.deleted_at.is_(None),
            Post.moderation_removed_at.is_(None),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            ~blocked,
        )
        .order_by(PostComment.updated_at.desc(), PostComment.id.desc())
        .limit(RECENT_CONTENT_LIMIT)
    )
    matched: dict[str, set[UUID]] = {}
    for previous_post, body in recent:
        if not body:
            continue
        previous = normalize_content(body)
        if _token_similarity(wording, _WEB_LINK_RE.sub(" ", previous)) < 0.9:
            continue
        previous_hosts = _link_hosts(previous)
        keys = hosts & previous_hosts if hosts or previous_hosts else {""}
        for key in keys:
            posts = matched.setdefault(key, set())
            posts.add(previous_post)
            if len(posts) >= 2:
                return True
    return False


def _low_information(value: str) -> bool:
    compact = "".join(character for character in value if not character.isspace())
    if len(compact) < 8:
        return False
    alphanumeric = sum(character.isalnum() for character in compact)
    return alphanumeric < 2 and len(set(compact)) <= 2


async def _recent_bodies(
    session: AsyncSession,
    *,
    user_id: UUID,
    content_kind: CommunityContentKind,
    target_post_id: UUID | None,
    exclude_content_id: UUID | None,
) -> list[str]:
    cutoff = utcnow() - RECENT_CONTENT_WINDOW
    if content_kind == CommunityContentKind.POST:
        predicates = [
            Post.author_user_id == user_id,
            Post.created_at > cutoff,
            Post.deleted_at.is_(None),
            Post.moderation_removed_at.is_(None),
            Post.body.is_not(None),
        ]
        if exclude_content_id is not None:
            predicates.append(Post.id != exclude_content_id)
        values = await session.scalars(
            select(Post.body)
            .where(*predicates)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(RECENT_CONTENT_LIMIT)
        )
    else:
        predicates = [
            PostComment.author_user_id == user_id,
            PostComment.created_at > cutoff,
            PostComment.deleted_at.is_(None),
            PostComment.moderation_removed_at.is_(None),
            PostComment.body.is_not(None),
        ]
        if target_post_id is not None:
            predicates.append(PostComment.post_id == target_post_id)
        if exclude_content_id is not None:
            predicates.append(PostComment.id != exclude_content_id)
        values = await session.scalars(
            select(PostComment.body)
            .where(*predicates)
            .order_by(PostComment.created_at.desc(), PostComment.id.desc())
            .limit(RECENT_CONTENT_LIMIT)
        )
    return [value for value in values if value is not None]


async def _recent_delete_count(
    session: AsyncSession,
    *,
    user_id: UUID,
    content_kind: CommunityContentKind,
) -> int:
    event_type = (
        CommunityAbuseEventType.COMMUNITY_POST_DELETED
        if content_kind == CommunityContentKind.POST
        else CommunityAbuseEventType.COMMUNITY_COMMENT_DELETED
    )
    rows = await session.scalars(
        select(CommunityAbuseEvent.id)
        .where(
            CommunityAbuseEvent.user_id == user_id,
            CommunityAbuseEvent.event_type == event_type.value,
            CommunityAbuseEvent.created_at > utcnow() - RECENT_CONTENT_WINDOW,
        )
        .limit(DELETE_LOOP_THRESHOLD)
    )
    return len(list(rows))


async def assess_community_submission(
    session: AsyncSession,
    *,
    user_id: UUID,
    content_kind: CommunityContentKind,
    body: str,
    target_post_id: UUID | None = None,
    public_comment: bool = False,
    linked_object_count: int = 0,
    exclude_content_id: UUID | None = None,
    provider: ModerationAssessmentProvider | None = None,
) -> CommunityModerationAssessment:
    """Apply deterministic controls first and optional provider review second."""

    normalized = normalize_content(body)
    fingerprint = content_fingerprint(body)
    if _UNSAFE_SCHEME_RE.search(normalized):
        return CommunityModerationAssessment(
            CommunityModerationDecision.REJECT_OBVIOUS_SPAM,
            "unsafe_scheme",
            fingerprint,
        )

    link_count = len(_WEB_LINK_RE.findall(normalized))
    reject_link_count = 6 if content_kind == CommunityContentKind.POST else 4
    review_link_count = 4 if content_kind == CommunityContentKind.POST else 2
    if link_count > reject_link_count:
        return CommunityModerationAssessment(
            CommunityModerationDecision.REJECT_OBVIOUS_SPAM,
            "excessive_links",
            fingerprint,
        )

    if explicit_attack(body):
        return CommunityModerationAssessment(
            CommunityModerationDecision.REJECT_DIRECT_ATTACK, "direct_attack", fingerprint
        )

    recent = await _recent_bodies(
        session,
        user_id=user_id,
        content_kind=content_kind,
        target_post_id=target_post_id,
        exclude_content_id=exclude_content_id,
    )
    recent_normalized = [normalize_content(value) for value in recent]
    recent_fingerprints = {content_fingerprint(value) for value in recent}
    if fingerprint in recent_fingerprints:
        return CommunityModerationAssessment(
            CommunityModerationDecision.REJECT_OBVIOUS_SPAM,
            "duplicate_content",
            fingerprint,
        )

    review_rule: str | None = None
    if link_count >= review_link_count:
        review_rule = "link_flood"
    elif _low_information(normalized):
        review_rule = "low_information"
    elif link_count and _repeated_link_campaign(normalized, recent_normalized):
        review_rule = "repeated_link_campaign"
    elif (
        content_kind == CommunityContentKind.COMMENT
        and public_comment
        and target_post_id is not None
        and await _public_comment_campaign(
            session, user_id=user_id, post_id=target_post_id, normalized=normalized
        )
    ):
        review_rule = "cross_post_repetition"
    elif linked_object_count == 0:
        similar_count = sum(
            _token_similarity(normalized, previous) >= 0.92 for previous in recent_normalized
        )
        if similar_count >= 3:
            review_rule = "similar_content_flood"
    if review_rule is None and (
        await _recent_delete_count(
            session,
            user_id=user_id,
            content_kind=content_kind,
        )
        >= DELETE_LOOP_THRESHOLD
    ):
        review_rule = "delete_recreate_loop"

    if provider is not None and review_rule is None:
        try:
            provider_result = await provider.assess(
                ModerationProviderRequest(content_kind=content_kind, body=body)
            )
        except Exception:
            provider_result = ModerationProviderResult(ProviderModerationDecision.ALLOW)
        if provider_result.decision == ProviderModerationDecision.REVIEW:
            review_rule = "provider_review"

    return CommunityModerationAssessment(
        CommunityModerationDecision.REVIEW if review_rule else CommunityModerationDecision.ALLOW,
        review_rule,
        fingerprint,
    )
