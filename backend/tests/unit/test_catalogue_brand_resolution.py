"""Regression coverage for deterministic prototype-marque inference."""

import pytest

from scale_model_collection.catalogue_brand_resolution import infer_catalogue_brand


@pytest.mark.parametrize(
    ("name", "prototype", "expected"),
    [
        ("ВАЗ-2101", "2101", "ВАЗ"),
        ("ИЖ-1500 Комби (ИЖ-2125)", "ИЖ-2125", "ИЖ"),
        ("Иж-Москвич-412", "Москвич-412", "Москвич"),
        ("РАФ-2203 ГАИ", "РАФ-2203", "РАФ"),
        ("ГАЗ-24-02 Аэрофлот", "ГАЗ-24-02", "ГАЗ"),
        ("УАЗ-452", "УАЗ-452", "УАЗ"),
        ("Руссо-Балт C24/35", "C24/35", "Руссо-Балт"),
    ],
)
def test_infers_only_explicit_prototype_marques(
    name: str,
    prototype: str,
    expected: str,
) -> None:
    resolution = infer_catalogue_brand(name, prototype)

    assert resolution is not None
    assert resolution.name == expected


def test_returns_none_for_ambiguous_body_or_article_only_identity() -> None:
    assert infer_catalogue_brand("Автомобиль 500A", None) is None
    assert infer_catalogue_brand("ФВК-2302 Бизон", "2302") is None


def test_uses_existing_verified_source_article_identity_without_guessing_from_number() -> None:
    resolution = infer_catalogue_brand(
        "503Б самосвал - белый/оранжевый",
        None,
        source_key="nash-avtoprom.catalogue",
        source_record_key="article:H7561",
    )

    assert resolution is not None
    assert resolution.name == "МАЗ"
    assert resolution.rule == "source-release-index-v1:nash-avtoprom.catalogue:article:H7561"


def test_unverified_source_article_remains_unresolved() -> None:
    assert (
        infer_catalogue_brand(
            "Модель 999",
            None,
            source_key="nash-avtoprom.catalogue",
            source_record_key="article:UNKNOWN",
        )
        is None
    )
