"""Domain-neutral deterministic For You rankers."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID

RANKER_VERSION: Final = "for-you-v1"
RANKER_V2_VERSION: Final = "for-you-v2"
FRESHNESS_HALF_LIFE_DAYS: Final = 14.0
SEEN_EXCLUSION_DAYS: Final = 7
EXPLORATION_INTERVAL: Final = 12
EXPLORATION_OFFSET: Final = 5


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


@dataclass(frozen=True)
class ForYouCandidateV2:
    """Private enrichment used by the explicit v2 reranking stages."""

    features: ForYouFeatures
    author_id: UUID
    term_ids: frozenset[UUID]
    negative_term_overlap: int = 0
    impression_count: int = 0
    last_impression_at: datetime | None = None
    author_recent_impressions: int = 0
    exploration_eligible: bool = False


@dataclass(frozen=True)
class RankedCandidateV2:
    post_id: UUID
    score: float
    author_id: UUID
    term_ids: frozenset[UUID]
    exploration_eligible: bool


@dataclass(frozen=True)
class ForYouRankTrace:
    """Aggregate developer trace; it deliberately contains no Posts, terms, or scores."""

    input_count: int
    seen_suppressed_count: int
    diversity_reordered_count: int
    exploration_promoted_count: int


class ForYouRankerV2:
    """Deterministic staged feedback, fatigue, diversity, and exploration pipeline."""

    version = RANKER_V2_VERSION

    @staticmethod
    def _seed_key(seed: UUID, post_id: UUID) -> bytes:
        return hashlib.sha256(f"{seed}:{post_id}".encode()).digest()

    def _base_rank(
        self, candidates: list[ForYouCandidateV2], *, as_of: datetime
    ) -> list[RankedCandidateV2]:
        rows: list[RankedCandidateV2] = []
        seen_after = as_of - timedelta(days=SEEN_EXCLUSION_DAYS)
        for candidate in candidates:
            if (
                candidate.last_impression_at is not None
                and candidate.last_impression_at >= seen_after
            ):
                continue
            score = for_you_ranker_v1.score(candidate.features, as_of=as_of)
            score -= min(candidate.negative_term_overlap, 3) * 0.9
            score -= min(candidate.impression_count, 4) * 0.25
            score -= min(candidate.author_recent_impressions, 6) * 0.1
            rows.append(
                RankedCandidateV2(
                    post_id=candidate.features.post_id,
                    score=round(score, 9),
                    author_id=candidate.author_id,
                    term_ids=candidate.term_ids,
                    exploration_eligible=candidate.exploration_eligible,
                )
            )
        rows.sort(key=lambda row: (-row.score, row.post_id.hex))
        return rows

    @staticmethod
    def _diversify(rows: list[RankedCandidateV2]) -> list[RankedCandidateV2]:
        remaining = list(rows)
        result: list[RankedCandidateV2] = []
        author_counts: dict[UUID, int] = {}
        term_counts: dict[UUID, int] = {}
        while remaining:

            def marginal(row: RankedCandidateV2) -> tuple[float, float, str]:
                author_penalty = author_counts.get(row.author_id, 0) * 0.75
                topic_penalty = (
                    0.35
                    * sum(min(term_counts.get(term_id, 0), 3) for term_id in row.term_ids)
                    / max(len(row.term_ids), 1)
                )
                return (row.score - author_penalty - topic_penalty, row.score, row.post_id.hex)

            chosen = max(remaining, key=marginal)
            remaining.remove(chosen)
            result.append(chosen)
            author_counts[chosen.author_id] = author_counts.get(chosen.author_id, 0) + 1
            for term_id in chosen.term_ids:
                term_counts[term_id] = term_counts.get(term_id, 0) + 1
        return result

    def _explore(self, rows: list[RankedCandidateV2], *, seed: UUID) -> list[RankedCandidateV2]:
        result = list(rows)
        exploration = sorted(
            (row for row in result if row.exploration_eligible),
            key=lambda row: self._seed_key(seed, row.post_id),
        )
        target = EXPLORATION_OFFSET
        for candidate in exploration:
            if target >= len(result):
                break
            current = result.index(candidate)
            if current <= target:
                target += EXPLORATION_INTERVAL
                continue
            result.pop(current)
            result.insert(target, candidate)
            target += EXPLORATION_INTERVAL
        return result

    def rank(
        self, candidates: list[ForYouCandidateV2], *, as_of: datetime, seed: UUID
    ) -> list[RankedCandidateV2]:
        rows, _trace = self.rank_with_trace(candidates, as_of=as_of, seed=seed)
        return rows

    def rank_with_trace(
        self, candidates: list[ForYouCandidateV2], *, as_of: datetime, seed: UUID
    ) -> tuple[list[RankedCandidateV2], ForYouRankTrace]:
        base = self._base_rank(candidates, as_of=as_of)
        diversified = self._diversify(base)
        final = self._explore(diversified, seed=seed)
        base_positions = {row.post_id: index for index, row in enumerate(base)}
        diversity_reordered = sum(
            base_positions[row.post_id] != index for index, row in enumerate(diversified)
        )
        diversity_positions = {row.post_id: index for index, row in enumerate(diversified)}
        exploration_promoted = sum(
            row.exploration_eligible and index < diversity_positions[row.post_id]
            for index, row in enumerate(final)
        )
        return final, ForYouRankTrace(
            input_count=len(candidates),
            seen_suppressed_count=len(candidates) - len(base),
            diversity_reordered_count=diversity_reordered,
            exploration_promoted_count=exploration_promoted,
        )


for_you_ranker_v2 = ForYouRankerV2()
