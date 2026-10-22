from types import SimpleNamespace
from uuid import UUID

from scale_model_collection.import_catalogue_matching import (
    ImportCatalogueIndex,
    _historical_code_keys,
)


def _row(
    item_id: str,
    *,
    name: str,
    maker: str,
    series: str,
    article: str,
) -> tuple[SimpleNamespace, SimpleNamespace, SimpleNamespace, None, SimpleNamespace]:
    item = SimpleNamespace(
        id=UUID(item_id),
        name=name,
        display_name_ru=name,
        display_name_en=None,
        normalized_name=name.casefold(),
        normalized_display_name_ru=name.casefold(),
        article_number=article,
        issue_number=None,
    )
    manufacturer = SimpleNamespace(
        name=maker,
        display_name_ru=maker,
        display_name_en=None,
        normalized_name=maker.casefold(),
    )
    catalogue_series = SimpleNamespace(
        name=series,
        display_name_ru=series,
        display_name_en=None,
        normalized_name=series.casefold(),
    )
    scale = SimpleNamespace(display_name="1:43")
    return item, manufacturer, catalogue_series, None, scale


def test_article_collision_requires_context_and_never_silently_selects() -> None:
    index = ImportCatalogueIndex()
    first = UUID("00000000-0000-4000-8000-000000000001")
    second = UUID("00000000-0000-4000-8000-000000000002")
    index.rows[first] = _row(
        str(first), name="VAZ-2101", maker="DeAgostini", series="Autolegends", article="001"
    )
    index.rows[second] = _row(
        str(second), name="VAZ-2101", maker="Nash Avtoprom", series="NAP", article="001"
    )
    for item_id in (first, second):
        index.articles[item_id].add("001")
        index.by_article["001"].add(item_id)

    ambiguous = index.matches({"item": {"article_number": "001"}})
    assert [row.score for row in ambiguous] == [35, 35]
    assert index.auto_select(ambiguous) is None

    contextual = index.matches(
        {
            "item": {
                "name": "VAZ-2101",
                "model_manufacturer": "DeAgostini",
                "series": "Autolegends",
                "article_number": "001",
                "scale": "1:43",
            }
        }
    )
    assert contextual[0].id == first
    assert contextual[0].score == 150
    assert index.auto_select(contextual) == contextual[0]


def test_name_only_match_is_visible_but_not_auto_selected() -> None:
    index = ImportCatalogueIndex()
    item_id = UUID("00000000-0000-4000-8000-000000000003")
    index.rows[item_id] = _row(
        str(item_id), name="Moskvich-412", maker="Radon", series="Saratov", article="A2"
    )
    index.by_name["moskvich-412"].add(item_id)

    candidates = index.matches({"item": {"name": "Moskvich-412"}})
    assert len(candidates) == 1
    assert candidates[0].score == 45
    assert index.auto_select(candidates) is None


def test_historical_number_alias_and_production_maker_are_discoverable_but_not_strong() -> None:
    index = ImportCatalogueIndex()
    item_id = UUID("b5cab3c2-412e-460e-accf-e8378aa629f2")
    index.rows[item_id] = _row(
        str(item_id), name="Moskvich-408", maker="Radon", series="Saratov", article="С-СО-51Д"
    )
    index.aliases[item_id].add("a1")
    index.alias_codes[item_id].update(_historical_code_keys("A1"))
    for code in _historical_code_keys("A1"):
        index.by_alias[code].add(item_id)
    index.production_manufacturers[item_id].add("по «тантал»")

    candidates = index.matches(
        {"item": {"model_number": "А1", "model_manufacturer": "ПО «Тантал»"}}
    )

    assert [row.id for row in candidates] == [item_id]
    assert candidates[0].score == 20
    assert candidates[0].reasons == ("historical_manufacturer", "issue_alias")
    assert index.auto_select(candidates) is None


def test_real_saratov_spelling_uses_name_article_number_and_historical_maker_safely() -> None:
    index = ImportCatalogueIndex()
    item_id = UUID("b5cab3c2-412e-460e-accf-e8378aa629f2")
    index.rows[item_id] = _row(
        str(item_id),
        name="Москвич-408",
        maker="Радон",
        series="Саратовская линия",
        article="С-СО-51Д",
    )
    for key in ("москвич-408", "москвич408"):
        index.by_identity[key].add(item_id)
    index.articles[item_id].add("с-со-51д")
    index.by_article["с-со-51д"].add(item_id)
    index.alias_codes[item_id].update(_historical_code_keys("A1"))
    for code in _historical_code_keys("A1"):
        index.by_alias[code].add(item_id)
    index.production_manufacturer_keys[item_id].update({"по тантал", "потантал"})

    candidates = index.matches(
        {
            "item": {
                "name": "Москвич 408",
                "model_number": "А1",
                "article_number": "С-СО-51Д",
                "model_manufacturer": 'ПО "Тантал" (г. Саратов)',
            }
        }
    )

    assert [row.id for row in candidates] == [item_id]
    assert candidates[0].score == 100
    assert candidates[0].reasons == (
        "normalized_name",
        "historical_manufacturer",
        "article",
        "issue_alias",
    )
    assert index.auto_select(candidates) == candidates[0]

    service_variant = index.matches(
        {
            "item": {
                "name": "Москвич 408 Такси",
                "model_number": "А1",
                "article_number": "С-СО-96Д",
                "model_manufacturer": 'ПО "Тантал" (г. Саратов)',
            }
        }
    )
    assert service_variant[0].score == 20
    assert index.auto_select(service_variant) is None
