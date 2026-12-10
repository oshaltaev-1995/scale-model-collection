"""Recovery 3B virtual presentation groups stay exact and domain-neutral."""

import json
from pathlib import Path
from uuid import UUID

from scale_model_collection.catalogue_presentation_groups import (
    CATALOGUE_PRESENTATION_GROUPS,
    SARATOV_HISTORICAL_LINEAGE,
    SARATOV_HISTORICAL_LINEAGE_V1,
    SOVIET_FACTORY_GROUP_ID,
    SOVIET_FACTORY_GROUP_KEY,
    SOVIET_FACTORY_MANUFACTURER_IDS,
)
from scale_model_collection.catalogue_public_media_registry import (
    PUBLIC_SARATOV_MEDIA_CHECKSUMS,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json"


def test_saratov_presentation_group_matches_owner_approved_manifest_order() -> None:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest_item_ids = tuple(
        UUID(relationship["releases"][0]["catalogue_item_id"])
        for relationship in payload["relationships"]
    )

    assert SARATOV_HISTORICAL_LINEAGE.key == SARATOV_HISTORICAL_LINEAGE_V1
    assert SARATOV_HISTORICAL_LINEAGE.item_ids == manifest_item_ids
    assert len(manifest_item_ids) == len(set(manifest_item_ids)) == 52
    assert set(manifest_item_ids) == set(PUBLIC_SARATOV_MEDIA_CHECKSUMS)


def test_presentation_registry_does_not_create_implicit_membership() -> None:
    assert tuple(CATALOGUE_PRESENTATION_GROUPS) == (SARATOV_HISTORICAL_LINEAGE_V1,)
    assert CATALOGUE_PRESENTATION_GROUPS[SARATOV_HISTORICAL_LINEAGE_V1] is (
        SARATOV_HISTORICAL_LINEAGE
    )
    assert SARATOV_HISTORICAL_LINEAGE.ordinal_by_item_id == {
        item_id: ordinal
        for ordinal, item_id in enumerate(SARATOV_HISTORICAL_LINEAGE.item_ids, start=1)
    }


def test_factory_navigation_seed_matches_the_reviewed_manifest() -> None:
    import runpy

    manifest = json.loads(
        (REPOSITORY / "reference/catalogue/catalogue-navigation-presentation-v1.json").read_text()
    )
    migration = runpy.run_path(
        str(REPOSITORY / "backend/alembic/versions/20261210_0083_catalogue_factory_navigation.py")
    )
    assert str(SOVIET_FACTORY_GROUP_ID) == manifest["id"] == str(migration["GROUP_ID"])
    assert SOVIET_FACTORY_GROUP_KEY == manifest["key"] == migration["GROUP_KEY"]
    assert list(map(str, SOVIET_FACTORY_MANUFACTURER_IDS)) == manifest["manufacturer_ids"]
    assert list(migration["MEMBERS"]) == manifest["manufacturer_ids"]
    assert len(set(SOVIET_FACTORY_MANUFACTURER_IDS)) == 11
    assert str(migration["REMAKES_SERIES_ID"]) == manifest["navigation_container_series"][0]["id"]
    assert (
        str(migration["REMAKES_ID"])
        == manifest["navigation_container_series"][0]["manufacturer_id"]
    )
