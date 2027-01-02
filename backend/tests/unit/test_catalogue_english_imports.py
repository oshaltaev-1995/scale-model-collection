"""Reviewed English labels apply only to the imported catalogue data they describe."""

import re
from types import SimpleNamespace
from uuid import UUID

import pytest

from scale_model_collection.catalogue_display_names import (
    catalogue_brand_display_name,
    catalogue_colour_label,
    catalogue_item_display_name,
    catalogue_prototype_label,
)
from scale_model_collection.catalogue_english_imports import COLOURS, IMPORTED_TITLES, PROTOTYPES

NAP = UUID("ce100109-0c0e-4379-aa5b-fc12c6130c21")
AVD = UUID("72d9d433-e3bc-45ae-89d2-da89c7a0bc1d")
CYRILLIC = re.compile(r"[\u0400-\u052f]")


def test_every_reviewed_import_projects_in_english_without_editing_the_record() -> None:
    for maker, labels in IMPORTED_TITLES.items():
        for (source, previous), expected in labels.items():
            item = SimpleNamespace(
                manufacturer_id=maker,
                name=source,
                display_name_ru=source,
                display_name_en=previous or None,
            )
            before = vars(item).copy()
            projected = catalogue_item_display_name(item, "en")
            assert projected == expected
            assert projected.strip() and not CYRILLIC.search(projected)
            assert catalogue_item_display_name(item, "ru") == source
            assert vars(item) == before


@pytest.mark.parametrize("saved", [None, "", "  ", "500А бортовой - бежевый"])
def test_missing_or_copied_title_requires_the_exact_maker_and_source(saved: str | None) -> None:
    source = "500А бортовой - бежевый"
    item = SimpleNamespace(manufacturer_id=NAP, name=source, display_name_en=saved)
    assert catalogue_item_display_name(item, "en") == "MAZ-500A flatbed truck — beige"
    assert catalogue_item_display_name(item, "ru") == source
    assert item.display_name_en == saved

    other = SimpleNamespace(manufacturer_id=AVD, name=source, display_name_en=saved)
    assert catalogue_item_display_name(other, "en") == source
    variant = SimpleNamespace(manufacturer_id=NAP, name=source + " (серия 2)")
    assert catalogue_item_display_name(variant, "en") == variant.name


def test_partial_translation_requires_the_exact_previous_english_label() -> None:
    source = "355 АЦ пожарная автоцистерна"
    previous = "UralZIS-355 АЦ пожарная автоцистерна"
    item = SimpleNamespace(
        manufacturer_id=NAP,
        name=source,
        display_name_ru="УралЗИС-355 пожарная автоцистерна",
        display_name_en=previous,
    )
    assert catalogue_item_display_name(item, "en") == "UralZIS-355 ATs fire tanker"
    assert catalogue_item_display_name(item, "ru") == "УралЗИС-355 пожарная автоцистерна"
    assert item.display_name_en == previous

    for custom in ("New editorial title", previous + " (вариант 2)"):
        item.display_name_en = custom
        assert catalogue_item_display_name(item, "en") == custom
    item.display_name_en = None
    assert catalogue_item_display_name(item, "en") == source


@pytest.mark.parametrize(("ru", "en"), [("Урал", "Ural"), ("ГАЗ-САЗ", "GAZ-SAZ")])
def test_reviewed_marques_resolve_in_both_directions(ru: str, en: str) -> None:
    assert catalogue_brand_display_name(ru, "en") == en
    assert catalogue_brand_display_name(en.casefold(), "ru") == ru
    assert catalogue_brand_display_name(ru, "ru") == ru
    assert catalogue_brand_display_name(ru + " спецсерия", "en") == ru + " спецсерия"


def test_prototypes_and_colours_are_exact_english_only_reference_labels() -> None:
    assert catalogue_prototype_label("ГАЗ-М20В «Победа»", "en") == "GAZ-M20V Pobeda"
    assert catalogue_colour_label("Белая кабина, жёлтый кузов", "en") == "White cab, yellow body"
    for project, labels in (
        (catalogue_prototype_label, PROTOTYPES),
        (catalogue_colour_label, COLOURS),
    ):
        for source, expected in labels.items():
            assert project(source, "en") == expected
            assert expected.strip() and not CYRILLIC.search(expected)
            assert project(source, "ru") == source
        for unknown in (None, "", "Белый (особый выпуск)", "ГАЗ-М20В «Победа» (поздняя)"):
            assert project(unknown, "en") == unknown
