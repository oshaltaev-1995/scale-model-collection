"""Private, per-copy catalogue choices. A saved reference is never an image grant."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_executions import (
    ExecutionProjection,
    ExecutionReviewError,
    public_execution_rows,
)
from scale_model_collection.catalogue_guides import (
    colour_generations,
    guide_colour_label,
    pilot_for_item,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import CatalogueItem, CollectionItem


class CatalogueChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generation_key: str | None = Field(default=None, min_length=1, max_length=80)
    execution_id: str | None = Field(default=None, min_length=1, max_length=160)
    colour_id: str | None = Field(default=None, min_length=1, max_length=160)
    media_id: UUID | None = None


class ChoiceLabel(BaseModel):
    ru: str
    en: str


class CatalogueSelection(CatalogueChoice):
    item_id: UUID
    # A family index is not evidence that a specific release carried it on the base.
    family_number: str | None = Field(default=None, exclude_if=lambda value: value is None)
    generation: ChoiceLabel | None = None
    period: str | None = None
    execution: ChoiceLabel | None = None
    colour: ChoiceLabel | None = None
    # A generation may have an illustrative example without a chosen paint colour.
    image_colour_id: UUID | None = None


def saved_selection(item: CollectionItem) -> CatalogueSelection | None:
    data = item.catalogue_selection
    if not data or data.get("item_id") != str(item.catalogue_item_id):
        return None
    return CatalogueSelection.model_validate(data)


class InvalidChoice(ValueError):
    """The client selection is stale or does not belong to this model."""


async def _published_execution(
    session: AsyncSession, item_id: UUID, execution_id: str
) -> ExecutionProjection:
    try:
        identifier = UUID(execution_id)
    except ValueError as exc:
        raise InvalidChoice from exc
    try:
        rows, _ = await public_execution_rows(session, item_id, execution_id=identifier, limit=1)
    except ExecutionReviewError as exc:
        raise InvalidChoice from exc
    if not rows or str(rows[0].execution.id) != execution_id:
        raise InvalidChoice
    return rows[0]


async def resolve_choice(
    session: AsyncSession, settings: Settings, item: CatalogueItem, choice: CatalogueChoice
) -> tuple[CatalogueSelection, str | None]:
    """Mirror the selector's explicit choices, including guide-only shades without artwork."""
    guide = pilot_for_item(settings, item.id)
    key, execution_id, colour_id = choice.generation_key, choice.execution_id, choice.colour_id
    if not (key or execution_id) or (colour_id and not execution_id):
        raise InvalidChoice
    saved = CatalogueSelection(
        item_id=item.id,
        family_number=(guide.number or None) if guide else None,
        **choice.model_dump(),
    )
    stage = next((g for g in guide.generations if g.key == key), None) if guide else None
    if key:
        if not stage:
            raise InvalidChoice
        saved.generation = ChoiceLabel(ru=stage.label.ru, en=stage.label.en)
        saved.period = stage.period

    civilian = guide.civilian_execution_id if guide else None
    option = (
        next((o for o in guide.options if execution_id in (o.id, o.previous_id)), None)
        if guide and execution_id
        else None
    )
    if option:
        execution_id = saved.execution_id = option.id
    if key and execution_id and (not option or key not in option.generations):
        raise InvalidChoice
    # A generation may illustrate a service vehicle with no civilian release.
    # An example identifies the artwork, never a choice of execution or colour.
    example_execution = (
        str(stage.example_execution_id) if stage and stage.example_execution_id else civilian
    )
    example = (
        stage.example_colour_id
        if stage and not colour_id and (not execution_id or execution_id == example_execution)
        else None
    )
    row = None
    lookup = execution_id or (example_execution if example and choice.media_id else None)
    if lookup and not lookup.startswith("guide-"):
        row = await _published_execution(session, item.id, lookup)
    if execution_id:
        if option and option.name:
            saved.execution = ChoiceLabel(ru=option.name.ru, en=option.name.en)
        elif row:
            execution = row.execution
            ru = execution.display_name_ru or execution.display_name_en or execution.designation
            en = execution.display_name_en or ru
            if ru and en:
                saved.execution = ChoiceLabel(ru=ru, en=en)
        else:
            raise InvalidChoice
        if execution_id == civilian:
            saved.execution = ChoiceLabel(ru="Гражданское", en="Civilian")

    children = row.colours if row else []
    colour_hex = None
    if colour_id and colour_id.startswith("guide-"):
        shade = (
            next((s for s in option.shades if "guide-" + s.key == colour_id), None)
            if option
            else None
        )
        if not shade or (key and key not in shade.generations):
            raise InvalidChoice
        published = next((c for c in children if c.colour.colour_key == shade.key), None)
        if published:
            colour_id = saved.colour_id = str(published.colour.id)
        else:
            saved.colour = ChoiceLabel(ru=shade.name.ru, en=shade.name.en)
            colour_hex = shade.hex
    if (colour_id and not colour_id.startswith("guide-")) or (example and choice.media_id):
        match = next((c for c in children if str(c.colour.id) == (colour_id or str(example))), None)
        if not match:
            raise InvalidChoice
        colour = match.colour
        if colour_id:
            if key and key not in colour_generations(
                settings, item.id, colour.execution_id, colour.id, colour.colour_key
            ):
                raise InvalidChoice
            label = guide_colour_label(settings, item.id, colour.execution_id, colour.id)
            saved.colour = ChoiceLabel(
                ru=label.ru if label else colour.name_ru,
                en=label.en if label else colour.name_en or colour.name_ru,
            )
            colour_hex = colour.colour_hex
        if match.media:
            saved.image_colour_id = colour.id
            saved.media_id = match.media.id
    if choice.media_id and (not saved.image_colour_id or saved.media_id != choice.media_id):
        raise InvalidChoice
    return saved, colour_hex
