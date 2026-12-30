"""Opt-in local identification guides, independent of production catalogue identity."""

from functools import cache
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, Field

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.models import CatalogueItem
from scale_model_collection.saratov_production import PRODUCTION, Production


class GuideGeneration(BaseModel):
    key: str
    period: str
    label: str
    clue: str
    text: str
    factory: str | None = None
    production_note: str | None = None

    example_colour_id: UUID | None = None
    example_caption: str | None = None


class GuideShade(BaseModel):
    key: str
    name: str
    hex: str
    generations: list[str]


class GuideOption(BaseModel):
    id: str
    previous_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    name: str | None
    generations: list[str]
    shades: list[GuideShade]
    note: str | None = None


class ModelGuide(BaseModel):
    number: str
    civilian_execution_id: str | None
    options: list[GuideOption]
    description: str
    generations: list[GuideGeneration]


class _Text(BaseModel):
    ru: str
    en: str

    def localized(self, locale: str) -> str:
        return self.ru if locale == "ru" else self.en


class _Stage(BaseModel):
    key: str
    period: str
    label: _Text
    clue: _Text
    text: _Text
    production_ref: str | None = None

    example_colour_id: UUID | None = None
    example_caption: _Text | None = None

    @property
    def production(self) -> Production | None:
        return PRODUCTION[self.production_ref] if self.production_ref else None


class _Shade(BaseModel):
    key: str
    name: _Text
    hex: str
    generations: list[str]
    evidence: str


class _Option(BaseModel):
    id: str
    previous_id: str | None = Field(default=None, pattern=r"^guide-[a-z0-9._-]+$")
    name: _Text | None = None
    generations: list[str]
    shades: list[_Shade]
    note: _Text | None = None
    colour_labels: dict[UUID, _Text] = Field(default_factory=dict)
    # Keep historical selections resolvable even when a family palette was over-attributed.
    unconfirmed_colour_ids: set[UUID] = Field(default_factory=set)
    evidence: str


class _Binding(BaseModel):
    generation: str
    execution_id: UUID
    colour_id: UUID
    colour_key: str
    evidence: str


class _Pilot(BaseModel):
    item_id: UUID
    number: str
    civilian_execution_id: str | None
    options: list[_Option]
    description: _Text
    generations: list[_Stage]
    bindings: list[_Binding]


@cache
def _pilots() -> dict[UUID, _Pilot]:
    directory = Path(__file__).with_name("saratov_guides")
    pilots = {}
    for path in sorted(directory.glob("*.json")):
        pilot = _Pilot.model_validate_json(path.read_bytes())
        if pilot.item_id in pilots:
            raise ValueError(f"Duplicate guide for {pilot.item_id}")
        pilots[pilot.item_id] = pilot
    return pilots


def pilot_for_item(settings: Settings, item_id: UUID) -> _Pilot | None:
    if settings.saratov_guide_preview and settings.environment in (
        RuntimeEnvironment.LOCAL,
        RuntimeEnvironment.TEST,
    ):
        return _pilots().get(item_id)
    return None


def generation_factory(settings: Settings, item_id: UUID, key: str, locale: str) -> str | None:
    pilot = pilot_for_item(settings, item_id)
    if pilot:
        for stage in pilot.generations:
            if stage.key == key and stage.production and stage.production.is_factory:
                return stage.production.localized(locale)
    return None


def guide_for_item(settings: Settings, item: CatalogueItem, locale: str) -> ModelGuide | None:
    pilot = pilot_for_item(settings, item.id)
    if not pilot or item.merged_into_id is not None:
        return None
    description = item.description_ru if locale == "ru" else item.description_en
    return ModelGuide(
        number=pilot.number,
        civilian_execution_id=pilot.civilian_execution_id,
        options=[
            GuideOption(
                id=option.id,
                previous_id=option.previous_id,
                name=option.name.localized(locale) if option.name else None,
                generations=option.generations,
                note=option.note.localized(locale) if option.note else None,
                shades=[
                    GuideShade(
                        key=shade.key,
                        name=shade.name.localized(locale),
                        hex=shade.hex,
                        generations=shade.generations,
                    )
                    for shade in option.shades
                ],
            )
            for option in pilot.options
        ],
        description=description or pilot.description.localized(locale),
        generations=[
            GuideGeneration(
                key=stage.key,
                factory=stage.production.localized(locale)
                if stage.production and stage.production.is_factory
                else None,
                production_note=stage.production.localized(locale)
                if stage.production and not stage.production.is_factory
                else None,
                example_colour_id=stage.example_colour_id,
                example_caption=stage.example_caption.localized(locale)
                if stage.example_caption
                else None,
                period=stage.period,
                label=stage.label.localized(locale),
                clue=stage.clue.localized(locale),
                text=stage.text.localized(locale),
            )
            for stage in pilot.generations
        ],
    )


def colour_generations(
    settings: Settings, item_id: UUID, execution_id: UUID, colour_id: UUID, colour_key: str
) -> list[str]:
    """Only annotate already-visible colours. An empty list means no attribution yet."""
    pilot = pilot_for_item(settings, item_id)
    if not pilot:
        return []
    return [
        link.generation
        for link in pilot.bindings
        if (link.execution_id, link.colour_id, link.colour_key)
        == (execution_id, colour_id, colour_key)
    ]


def guide_colour_label(
    settings: Settings, item_id: UUID, execution_id: UUID, colour_id: UUID
) -> _Text | None:
    """Describe the lettering as well as the paint on an already published variant."""
    pilot = pilot_for_item(settings, item_id)
    if pilot:
        for option in pilot.options:
            if option.id == str(execution_id):
                return option.colour_labels.get(colour_id)
    return None
