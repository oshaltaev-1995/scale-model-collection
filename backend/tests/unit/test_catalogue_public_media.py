"""Fail-closed public Catalogue media policy coverage."""

from uuid import uuid4

from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    public_catalogue_media_is_eligible,
)


def test_public_catalogue_media_requires_a_future_verified_cohort() -> None:
    assert PUBLIC_MEDIA_POLICY_VERSION == "complete-reviewed-series-v1"
    assert public_catalogue_media_is_eligible(series_id=uuid4()) is False


def test_public_catalogue_media_without_series_is_never_eligible() -> None:
    assert public_catalogue_media_is_eligible(series_id=None) is False
