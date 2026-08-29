"""Deterministic private Tag normalization tests."""

import pytest

from scale_model_collection.tag_domain import normalize_tag_name


def test_tag_normalization_preserves_display_and_builds_unicode_identity() -> None:
    assert normalize_tag_name("  СССР\u00a0 модели  ") == ("СССР модели", "ссср модели")
    assert normalize_tag_name("Rare!") == ("Rare!", "rare!")
    assert normalize_tag_name("ＲＡＲＥ") == ("ＲＡＲＥ", "rare")


@pytest.mark.parametrize("value", ["   ", "bad\nname", "bad\u0000name", "x" * 101])
def test_tag_normalization_rejects_invalid_display_names(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_tag_name(value)
