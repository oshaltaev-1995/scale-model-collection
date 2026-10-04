from uuid import UUID

import pytest
from pydantic import ValidationError

from scale_model_collection.catalogue_illustration_reaudit import (
    PublishedIllustrationRisk,
    ReauditClassification,
    SourceReleaseReauditFinding,
    rank_published_reaudit,
)


def test_specialized_long_release_is_ranked_before_plain_base_vehicle() -> None:
    plain = PublishedIllustrationRisk(prototype_key="gaz-51", canonical_name="ГАЗ-51")
    specialized = PublishedIllustrationRisk(
        prototype_key="h908",
        canonical_name="ЗИС-5 водомаслозаправщик ВМЗ",
        specialized_body=True,
        emergency_or_service_vehicle=True,
        visually_distinct_releases_on_base_chassis=5,
    )

    assert rank_published_reaudit([plain, specialized]) == [specialized, plain]


def test_replacement_requires_r4_and_preserves_lineage() -> None:
    values = {
        "catalogue_media_id": UUID("11111111-1111-4111-8111-111111111111"),
        "catalogue_item_id": UUID("22222222-2222-4222-8222-222222222222"),
        "prototype_key": "h919",
        "classification": ReauditClassification.REPLACEMENT_REQUIRED,
        "publisher": "Наш Автопром",
        "release_identifier": "Н919",
        "exact_release_title": "ЗИС-5В БЗ-39, белый",
        "release_page_url": "https://example.org/h919",
        "release_configuration_facts": ["white BZ-39 tanker body"],
        "historical_corroboration_urls": ["https://example.org/history/bz-39"],
        "comparison_notes": "Published olive livery does not represent this exact release.",
    }

    with pytest.raises(ValidationError):
        SourceReleaseReauditFinding.model_validate(values)

    finding = SourceReleaseReauditFinding.model_validate(
        {**values, "route": "audited-r4-replacement"}
    )
    assert finding.preserve_prior_asset is True
    assert len(finding.evidence_fingerprint) == 64
