"""Search identities and result hints remain bounded public facts."""

from uuid import uuid4

import pytest

from scale_model_collection.catalogue_historical_facts import (
    HistoricalFacts,
    HistoricalModelNumber,
    HistoricalTradeArticle,
    SaratovFacts,
    matching_saratov_facts,
    model_number_search_key,
)
from scale_model_collection.models import CatalogueVariant


@pytest.mark.parametrize("value", ["A1", "А1", "а1", "A-1", "А—1", "A 1"])
def test_family_number_search_accepts_only_equivalent_number_spelling(value):
    assert model_number_search_key(value) == "a1"
    item_id = uuid4()
    snapshot = SaratovFacts(
        items={item_id: HistoricalFacts(model_numbers=[HistoricalModelNumber("A10")])}
    )
    assert matching_saratov_facts(snapshot, model_number_search_key(value), locale="ru") == (
        set(),
        {},
    )


def test_execution_hint_cap_does_not_limit_search_matches_or_leak_internal_designations():
    item_id = uuid4()
    variants = [
        CatalogueVariant(
            id=uuid4(),
            catalogue_item_id=item_id,
            display_name_ru=f"Такси {n}",
            display_name_en=f"Taxi {n}",
            designation="private-research-key",
        )
        for n in range(7)
    ]
    snapshot = SaratovFacts(
        items={item_id: HistoricalFacts()},
        executions={row.id: HistoricalFacts() for row in variants},
        confirmed_executions=variants,
    )
    ids, matches = matching_saratov_facts(snapshot, "такси", locale="en")
    assert ids == {item_id}
    assert len(matches[item_id]) == 5
    assert [row.name for row in matches[item_id]] == [f"Taxi {n}" for n in range(5)]
    assert matching_saratov_facts(snapshot, "private-research-key", locale="en") == (set(), {})


def test_trade_article_is_separate_from_historical_model_number():
    item_id = uuid4()
    snapshot = SaratovFacts(
        items={
            item_id: HistoricalFacts(
                model_numbers=[HistoricalModelNumber("A1")],
                trade_articles=[HistoricalTradeArticle("С-СО-51Д", "model_family", None)],
            )
        }
    )
    assert matching_saratov_facts(snapshot, "с со 51д", locale="ru")[0] == {item_id}
    assert matching_saratov_facts(snapshot, "a10", locale="ru") == (set(), {})
