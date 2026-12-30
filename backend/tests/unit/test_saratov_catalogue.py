"""Contract of the bilingual public dataset, separate from the local pilot."""

from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest

from scale_model_collection.catalogue_executions import ColourProjection, ExecutionProjection
from scale_model_collection.catalogue_guides import (
    _catalogue,
    _pilots,
    colour_generations,
    guide_for_item,
    pilot_for_item,
)
from scale_model_collection.catalogue_selection import (
    CatalogueChoice,
    InvalidChoice,
    resolve_choice,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.models import (
    CatalogueColourVariant,
    CatalogueItem,
    CatalogueMedia,
    CatalogueVariant,
)


def test_published_guide_is_separate_from_preview(settings: Settings) -> None:
    public = _catalogue()
    preview = _pilots()
    assert len(public) == 63 and len(preview) == 61
    assert set(preview) < set(public)
    new = next(iter(set(public) - set(preview)))
    assert pilot_for_item(settings.model_copy(update={"saratov_guide_preview": True}), new) is None
    deployed = settings.model_copy(update={"environment": RuntimeEnvironment.PRODUCTION})
    assert pilot_for_item(deployed, new) is None
    enabled = deployed.model_copy(update={"saratov_catalogue_enabled": True})
    assert pilot_for_item(enabled, new) is public[new]
    assert guide_for_item(enabled, CatalogueItem(id=uuid4()), "ru") is None
    assert guide_for_item(enabled, CatalogueItem(id=new, merged_into_id=uuid4()), "en") is None


def test_public_generations_and_explicit_colours(settings: Settings) -> None:
    enabled = settings.model_copy(update={"saratov_catalogue_enabled": True})
    public = _catalogue()
    assert sum(len(g.generations) for g in public.values()) == 236
    assert sum(len(g.options) for g in public.values()) == 311
    assert sum(len(g.bindings) for g in public.values()) == 1054
    assert sum(len(g.related_kits) for g in public.values()) == 17
    for item_id, guide in public.items():
        stages = {s.key for s in guide.generations}
        options = {UUID(o.id): o for o in guide.options}
        assert len(stages) == len(guide.generations)
        assert len(options) == len(guide.options)
        for stage in guide.generations:
            if stage.example_colour_id:
                assert stage.example_execution_id in options
        for binding in guide.bindings:
            assert binding.generation in stages
            assert binding.generation in options[binding.execution_id].generations
            assert binding.generation in colour_generations(
                enabled, item_id, binding.execution_id, binding.colour_id, binding.colour_key
            )
        for locale in ("en", "ru"):
            result = guide_for_item(enabled, CatalogueItem(id=item_id), locale)
            assert result and result.description == guide.description.localized(locale)
            assert "../offline/" not in result.model_dump_json()
            assert "evidence" not in result.model_dump()
    model = CatalogueItem(id=UUID("2ac92f8e-c15d-42f3-819a-dd954c1769af"))
    en = guide_for_item(enabled, model, "en")
    ru = guide_for_item(enabled, model, "ru")
    assert en and ru
    assert next(g.period for g in en.generations if g.key == "return") == "1990s"
    assert next(g.period for g in ru.generations if g.key == "return") == "1990-е"


async def test_service_vehicle_example_is_not_a_paint_choice(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    enabled = settings.model_copy(update={"saratov_catalogue_enabled": True})
    guide = next(g for g in _catalogue().values() if g.number == "A25")
    stage = next(g for g in guide.generations if g.key == "early")
    assert guide.civilian_execution_id is None and stage.example_execution_id
    model = CatalogueItem(id=guide.item_id)
    media = CatalogueMedia(id=uuid4())
    colour = CatalogueColourVariant(
        id=stage.example_colour_id, execution_id=stage.example_execution_id
    )
    published = AsyncMock(
        return_value=ExecutionProjection(
            execution=CatalogueVariant(id=stage.example_execution_id),
            colours=[ColourProjection(colour=colour, media=media)],
        )
    )
    monkeypatch.setattr(
        "scale_model_collection.catalogue_selection._published_execution", published
    )
    choice = CatalogueChoice(generation_key="early", media_id=media.id)
    session = AsyncMock()
    saved, paint = await resolve_choice(session, enabled, model, choice)
    published.assert_awaited_once_with(session, model.id, str(stage.example_execution_id))
    assert saved.image_colour_id == stage.example_colour_id and saved.media_id == media.id
    assert saved.execution_id is None and saved.colour_id is None and paint is None
    with pytest.raises(InvalidChoice):
        await resolve_choice(
            session, enabled, model, choice.model_copy(update={"media_id": uuid4()})
        )
