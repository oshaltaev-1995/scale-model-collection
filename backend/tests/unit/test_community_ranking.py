"""Deterministic offline evaluation harness for ForYouRankerV1."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from scale_model_collection.community_interests import (
    CatalogueInterestContext,
    scale_model_interest_extractor,
)
from scale_model_collection.community_ranking import (
    RANKER_VERSION,
    ForYouFeatures,
    ForYouRankerV1,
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
