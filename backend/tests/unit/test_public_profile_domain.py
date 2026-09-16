"""Pure P4.1 public-profile policy tests."""

import pytest

from scale_model_collection.public_profiles import (
    PublicProfileValidationError,
    clean_profile_interests,
    clean_profile_links,
    clean_profile_text,
    normalize_public_handle,
)


def test_handle_normalization_and_reserved_names_are_bounded() -> None:
    assert normalize_public_handle("  Collector-43  ") == ("collector-43", "collector-43")
    for value, code in (
        ("API", "PUBLIC_PROFILE_HANDLE_RESERVED"),
        ("ab", "PUBLIC_PROFILE_HANDLE_INVALID"),
        ("collector_name", "PUBLIC_PROFILE_HANDLE_INVALID"),
        ("collector--name", "PUBLIC_PROFILE_HANDLE_INVALID"),
        ("коллекционер", "PUBLIC_PROFILE_HANDLE_INVALID"),
    ):
        with pytest.raises(PublicProfileValidationError, match=code):
            normalize_public_handle(value)


def test_public_text_interests_and_links_reject_unsafe_shapes() -> None:
    assert (
        clean_profile_text("  Коллекционер  ", maximum_length=80, required=True) == "Коллекционер"
    )
    assert clean_profile_interests(["Soviet models", "Автобусы"]) == [
        "Soviet models",
        "Автобусы",
    ]
    assert clean_profile_links([{"label": "Reference", "url": "https://example.test/me"}]) == [
        {"label": "Reference", "url": "https://example.test/me"}
    ]
    with pytest.raises(PublicProfileValidationError):
        clean_profile_interests(["Models", "models"])
    with pytest.raises(PublicProfileValidationError):
        clean_profile_interests([f"Interest {index}" for index in range(11)])
    with pytest.raises(PublicProfileValidationError):
        clean_profile_text("x" * 501, maximum_length=500)
    for url in (
        "javascript:alert(1)",
        "data:text/plain,test",
        "file:///tmp/private",
        "http://localhost/me",
    ):
        with pytest.raises(PublicProfileValidationError):
            clean_profile_links([{"label": "Unsafe", "url": url}])
