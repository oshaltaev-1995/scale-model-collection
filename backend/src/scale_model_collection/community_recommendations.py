"""Private recommendation delivery claims, retention, and operator-safe summaries."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.community_ranking import SEEN_EXCLUSION_DAYS
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AuthorRecommendationPreference,
    PostImpression,
    PostViewerPreference,
)
from scale_model_collection.security import utcnow

IMPRESSION_RETENTION_DAYS = 90
IMPRESSION_TOKEN_MAX_AGE = timedelta(hours=24)
NEGATIVE_TERM_INFLUENCE_DAYS = 180
FATIGUE_LOOKBACK_DAYS = 30


@dataclass(frozen=True)
class DeliveryClaim:
    delivery_id: UUID
    post_id: UUID
    ranking_version: str
    position: int
    issued_at: datetime


def issue_delivery_token(
    *,
    settings: Settings,
    viewer_user_id: UUID,
    claim: DeliveryClaim,
) -> str:
    payload = (
        base64.urlsafe_b64encode(
            json.dumps(
                {
                    "d": str(claim.delivery_id),
                    "i": str(claim.post_id),
                    "r": claim.ranking_version,
                    "p": claim.position,
                    "t": claim.issued_at.isoformat(),
                    "v": 1,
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
        f"community-impression:{viewer_user_id}:{payload}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{signature}"


def read_delivery_token(
    value: str,
    *,
    settings: Settings,
    viewer_user_id: UUID,
    expected_ranking_version: str,
    now: datetime | None = None,
) -> DeliveryClaim:
    try:
        payload_text, signature = value.rsplit(".", 1)
        expected = hmac.new(
            settings.csrf_signing_secret.get_secret_value().encode(),
            f"community-impression:{viewer_user_id}:{payload_text}".encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        payload = json.loads(
            base64.b64decode(
                payload_text + "=" * (-len(payload_text) % 4), altchars=b"-_", validate=True
            )
        )
        issued_at = datetime.fromisoformat(payload["t"])
        claim = DeliveryClaim(
            delivery_id=UUID(payload["d"]),
            post_id=UUID(payload["i"]),
            ranking_version=str(payload["r"]),
            position=int(payload["p"]),
            issued_at=issued_at,
        )
        current = now or utcnow()
        if (
            payload.get("v") != 1
            or claim.ranking_version != expected_ranking_version
            or issued_at.tzinfo is None
            or issued_at > current + timedelta(minutes=5)
            or current - issued_at > IMPRESSION_TOKEN_MAX_AGE
            or not 1 <= claim.position <= 256
        ):
            raise ValueError
        return claim
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        json.JSONDecodeError,
        binascii.Error,
    ) as exc:
        raise ValueError("invalid recommendation delivery token") from exc


async def purge_expired_post_impressions(
    session: AsyncSession, *, batch_size: int = 500, now: datetime | None = None
) -> int:
    """Delete a bounded oldest batch; explicit preferences are intentionally unaffected."""

    current = now or utcnow()
    due_ids = (
        select(PostImpression.id)
        .where(PostImpression.observed_at < current - timedelta(days=IMPRESSION_RETENTION_DAYS))
        .order_by(PostImpression.observed_at, PostImpression.id)
        .limit(batch_size)
    )
    result = await session.execute(
        delete(PostImpression).where(PostImpression.id.in_(due_ids)).returning(PostImpression.id)
    )
    return len(result.scalars().all())


async def recommendation_summary(session: AsyncSession, viewer_user_id: UUID) -> dict[str, object]:
    """Operator-only bounded summary; it omits terms, Posts, scores, and feature vectors."""

    impression_count = int(
        await session.scalar(
            select(func.count())
            .select_from(PostImpression)
            .where(PostImpression.viewer_user_id == viewer_user_id)
        )
        or 0
    )
    feedback = {
        kind: int(count)
        for kind, count in (
            await session.execute(
                select(PostViewerPreference.kind, func.count())
                .where(PostViewerPreference.viewer_user_id == viewer_user_id)
                .group_by(PostViewerPreference.kind)
            )
        ).all()
    }
    suppressed_authors = int(
        await session.scalar(
            select(func.count())
            .select_from(AuthorRecommendationPreference)
            .where(AuthorRecommendationPreference.viewer_user_id == viewer_user_id)
        )
        or 0
    )
    seen_within_exclusion_window = int(
        await session.scalar(
            select(func.count(func.distinct(PostImpression.post_id))).where(
                PostImpression.viewer_user_id == viewer_user_id,
                PostImpression.observed_at >= utcnow() - timedelta(days=SEEN_EXCLUSION_DAYS),
            )
        )
        or 0
    )
    return {
        "viewer_user_id": str(viewer_user_id),
        "impression_count": impression_count,
        "seen_within_exclusion_window": seen_within_exclusion_window,
        "feedback_counts": feedback,
        "suppressed_author_count": suppressed_authors,
    }
