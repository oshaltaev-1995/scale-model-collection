"""Domain-neutral deterministic For You ranker v1."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Final
from uuid import UUID

RANKER_VERSION: Final = "for-you-v1"
FRESHNESS_HALF_LIFE_DAYS: Final = 14.0


@dataclass(frozen=True)
class ForYouFeatures:
    post_id: UUID
    published_at: datetime
    interest_strength: float
    followed_author: bool
    reaction_count: int
    comment_count: int
    structured_term_count: int


@dataclass(frozen=True)
class RankedPost:
    post_id: UUID
    score: float


class ForYouRankerV1:
    """Central v1 weights; features are platform-neutral and scores stay server-side."""

    version = RANKER_VERSION

    @staticmethod
    def _freshness(published_at: datetime, *, as_of: datetime) -> float:
        age_days = max(0.0, (as_of - published_at).total_seconds() / 86_400)
        return math.pow(0.5, age_days / FRESHNESS_HALF_LIFE_DAYS)

    @staticmethod
    def _popularity(reactions: int, comments: int) -> float:
        bounded_evidence = min(max(reactions, 0), 20) + 1.5 * min(max(comments, 0), 8)
        return min(1.0, math.log1p(bounded_evidence) / math.log(21.0))

    def score(self, features: ForYouFeatures, *, as_of: datetime) -> float:
        affinity = min(max(features.interest_strength, 0.0), 25.0) / 25.0
        freshness = self._freshness(features.published_at, as_of=as_of)
        social = 1.0 if features.followed_author else 0.0
        popularity = self._popularity(features.reaction_count, features.comment_count)
        richness = min(max(features.structured_term_count, 0), 5) / 5.0
        return round(
            5.0 * affinity + 2.0 * freshness + 0.8 * social + 0.45 * popularity + 0.25 * richness,
            9,
        )

    def rank(self, features: list[ForYouFeatures], *, as_of: datetime) -> list[RankedPost]:
        published = {row.post_id: row.published_at.timestamp() for row in features}
        rows = [RankedPost(row.post_id, self.score(row, as_of=as_of)) for row in features]
        rows.sort(
            key=lambda row: (
                -row.score,
                -published[row.post_id],
                row.post_id.hex,
            )
        )
        return rows


for_you_ranker_v1 = ForYouRankerV1()
