"""Focused Catalogue normalization tests."""

import pytest

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_search import normalize_catalogue_search_text


def test_catalogue_normalization_preserves_unicode_punctuation_and_script() -> None:
    display, identity = normalize_catalogue_name("  Москвич-407\u00a0 ")

    assert display == "Москвич-407"
    assert identity == "москвич-407"
    assert "moskvich" not in identity


def test_catalogue_normalization_collapses_whitespace_without_fuzzy_changes() -> None:
    assert normalize_catalogue_name("Moskvich\u2003 407") == ("Moskvich 407", "moskvich 407")
    assert normalize_catalogue_name("Москвич 407")[1] != normalize_catalogue_name("Москвич-407")[1]


@pytest.mark.parametrize(
    "value",
    ["ИЖ-2125", "иж 2125", " ИЖ\u00a0—\u00a02125 ", "ИЖ‑2125"],
)
def test_catalogue_search_normalization_unifies_supported_dashes_and_spacing(value: str) -> None:
    assert normalize_catalogue_search_text(value) == "иж 2125"


@pytest.mark.parametrize("value", ["", " \u00a0 ", "unsafe\nname"])
def test_catalogue_normalization_rejects_blank_or_control_text(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_catalogue_name(value)
