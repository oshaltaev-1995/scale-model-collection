"""Deterministic offline evaluation harness for ForYouRankerV1 and V2."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from scale_model_collection.community_interests import (
    CatalogueInterestContext,
    scale_model_interest_extractor,
)
from scale_model_collection.community_ranking import (
    RANKER_V2_VERSION,
    RANKER_VERSION,
    ForYouCandidateV2,
    ForYouFeatures,
    ForYouRankerV1,
    ForYouRankerV2,
)
from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
)

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)


def _features(
    value: int,
    *,
    affinity: float = 0,
    followed: bool = False,
    reactions: int = 0,
    comments: int = 0,
    age_days: int = 1,
    terms: int = 1,
) -> ForYouFeatures:
    return ForYouFeatures(
        post_id=UUID(int=value),
        published_at=NOW - timedelta(days=age_days),
        interest_strength=affinity,
        followed_author=followed,
        reaction_count=reactions,
        comment_count=comments,
        structured_term_count=terms,
    )


def _candidate(
    value: int,
    *,
    author: int | None = None,
    term: int | None = None,
    affinity: float = 0,
    age_days: int = 1,
    negative_terms: int = 0,
    impressions: int = 0,
    last_seen_days: int | None = None,
    author_impressions: int = 0,
    exploration: bool = False,
) -> ForYouCandidateV2:
    terms = frozenset({UUID(int=term)}) if term else frozenset()
    return ForYouCandidateV2(
        features=_features(value, affinity=affinity, age_days=age_days, terms=len(terms)),
        author_id=UUID(int=author or value + 100),
        term_ids=terms,
        negative_term_overlap=negative_terms,
        impression_count=impressions,
        last_impression_at=(
            NOW - timedelta(days=last_seen_days) if last_seen_days is not None else None
        ),
        author_recent_impressions=author_impressions,
        exploration_eligible=exploration,
    )


def test_ranker_is_versioned_deterministic_and_domain_neutral() -> None:
    ranker = ForYouRankerV1()
    rows = [_features(1, affinity=20), _features(2, affinity=4, followed=True)]
    assert ranker.version == RANKER_VERSION == "for-you-v1"
    assert ranker.rank(rows, as_of=NOW) == ranker.rank(rows, as_of=NOW)
    assert set(ForYouFeatures.__dataclass_fields__) == {
        "post_id",
        "published_at",
        "interest_strength",
        "followed_author",
        "reaction_count",
        "comment_count",
        "structured_term_count",
    }


def test_strong_relevance_beats_follow_and_raw_popularity() -> None:
    ranker = ForYouRankerV1()
    relevant = _features(1, affinity=20, reactions=2)
    followed_generic = _features(2, affinity=0, followed=True, reactions=10)
    popular_generic = _features(3, affinity=0, reactions=1000, comments=1000)
    ranked = ranker.rank([popular_generic, followed_generic, relevant], as_of=NOW)
    assert [row.post_id for row in ranked] == [
        relevant.post_id,
        followed_generic.post_id,
        popular_generic.post_id,
    ]


def test_fresh_relevant_content_has_bounded_advantage() -> None:
    ranker = ForYouRankerV1()
    fresh = _features(1, affinity=10, age_days=1)
    older = _features(2, affinity=10, age_days=45)
    assert ranker.rank([older, fresh], as_of=NOW)[0].post_id == fresh.post_id
    assert ranker.score(older, as_of=NOW) > 0


def test_popularity_saturates() -> None:
    ranker = ForYouRankerV1()
    ten = ranker.score(_features(1, reactions=10), as_of=NOW)
    thousand = ranker.score(_features(2, reactions=1000), as_of=NOW)
    assert thousand - ten < 0.2


def test_v2_is_versioned_deterministic_and_seeded() -> None:
    ranker = ForYouRankerV2()
    candidates = [_candidate(index, exploration=True) for index in range(1, 24)]
    seed = UUID(int=700)
    assert ranker.version == RANKER_V2_VERSION == "for-you-v2"
    assert ranker.rank(candidates, as_of=NOW, seed=seed) == ranker.rank(
        candidates, as_of=NOW, seed=seed
    )


def test_v2_recently_seen_post_is_excluded_but_old_impression_is_not() -> None:
    ranker = ForYouRankerV2()
    recent = _candidate(1, affinity=20, last_seen_days=2)
    old = _candidate(2, affinity=10, last_seen_days=8, impressions=1)
    ranked = ranker.rank([recent, old], as_of=NOW, seed=UUID(int=1))
    assert [row.post_id for row in ranked] == [old.features.post_id]


def test_v2_negative_term_feedback_demotes_related_content() -> None:
    ranker = ForYouRankerV2()
    negative = _candidate(1, affinity=10, term=50, negative_terms=2)
    neutral = _candidate(2, affinity=8, term=60)
    ranked = ranker.rank([negative, neutral], as_of=NOW, seed=UUID(int=2))
    assert ranked[0].post_id == neutral.features.post_id


def test_v2_author_fatigue_is_bounded() -> None:
    ranker = ForYouRankerV2()
    fatigued = _candidate(1, affinity=10, author_impressions=100)
    fresh_author = _candidate(2, affinity=8)
    ranked = ranker.rank([fatigued, fresh_author], as_of=NOW, seed=UUID(int=3))
    assert ranked[0].post_id == fresh_author.features.post_id
    assert ranked[1].score > 0


def test_v2_diversifies_repeated_authors_without_hard_exclusion() -> None:
    ranker = ForYouRankerV2()
    first = _candidate(1, author=10, affinity=20)
    repeated = _candidate(2, author=10, affinity=19)
    other = _candidate(3, author=11, affinity=17)
    ranked = ranker.rank([first, repeated, other], as_of=NOW, seed=UUID(int=4))
    assert [row.post_id for row in ranked] == [
        first.features.post_id,
        other.features.post_id,
        repeated.features.post_id,
    ]


def test_v2_diversifies_topics_without_domain_branches() -> None:
    ranker = ForYouRankerV2()
    first = _candidate(1, term=20, affinity=20)
    repeated = _candidate(2, term=20, affinity=19)
    other = _candidate(3, term=21, affinity=18)
    ranked = ranker.rank([first, repeated, other], as_of=NOW, seed=UUID(int=5))
    assert ranked[0].post_id == first.features.post_id
    assert ranked[1].post_id == other.features.post_id


def test_v2_exploration_is_bounded_and_does_not_dominate() -> None:
    ranker = ForYouRankerV2()
    candidates = [
        _candidate(index, affinity=25 - index, exploration=index > 12) for index in range(1, 25)
    ]
    ranked = ranker.rank(candidates, as_of=NOW, seed=UUID(int=6))
    promoted = [row for index, row in enumerate(ranked) if row.exploration_eligible and index < 12]
    assert len(promoted) <= 1
    assert not ranked[0].exploration_eligible


def test_v2_does_not_exclude_unseen_or_unstructured_content() -> None:
    ranker = ForYouRankerV2()
    generic = _candidate(1, exploration=True)
    assert (
        ranker.rank([generic], as_of=NOW, seed=UUID(int=7))[0].post_id == generic.features.post_id
    )


def test_v2_aggregate_trace_explains_stages_without_private_features() -> None:
    ranker = ForYouRankerV2()
    candidates = [
        _candidate(1, author=10, affinity=20),
        _candidate(2, author=10, affinity=19),
        _candidate(3, author=11, affinity=17),
        _candidate(4, last_seen_days=1),
    ]
    rows, trace = ranker.rank_with_trace(candidates, as_of=NOW, seed=UUID(int=8))
    assert len(rows) == 3
    assert trace.input_count == 4
    assert trace.seen_suppressed_count == 1
    assert trace.diversity_reordered_count >= 2
    assert set(trace.__dataclass_fields__) == {
        "input_count",
        "seen_suppressed_count",
        "diversity_reordered_count",
        "exploration_promoted_count",
    }


def test_scale_model_domain_adapter_emits_small_stable_neutral_term_set() -> None:
    manufacturer = CatalogueManufacturer(
        id=UUID(int=10), name="Example Models", normalized_name="example models"
    )
    brand = CatalogueBrand(id=UUID(int=11), name="Lada", normalized_name="lada")
    series = CatalogueSeries(
        id=UUID(int=12),
        manufacturer_id=manufacturer.id,
        name="Collector Series",
        normalized_name="collector series",
    )
    scale = CatalogueScale(id=UUID(int=13), denominator=43, display_name="1:43")
    item = CatalogueItem(
        id=UUID(int=14),
        manufacturer_id=manufacturer.id,
        brand_id=brand.id,
        series_id=series.id,
        scale_id=scale.id,
        name="Lada Vesta",
        normalized_name="lada vesta",
        prototype_model="Vesta SW Cross",
    )
    terms = scale_model_interest_extractor.extract(
        CatalogueInterestContext(item, manufacturer, brand, series, scale)
    )
    assert {(term.namespace, term.kind) for term in terms} == {
        ("scale-model", "manufacturer"),
        ("scale-model", "scale"),
        ("scale-model", "series"),
        ("vehicle", "marque"),
        ("vehicle", "model"),
    }
    assert all(len(term.stable_key) <= 200 for term in terms)
