"""Reviewed Catalogue search-alias manifest coverage."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from scale_model_collection.catalogue_search_aliases import (
    CatalogueSearchAliasManifest,
    load_catalogue_search_alias_manifest,
)

REPOSITORY = Path(__file__).resolve().parents[3]


def test_recovery_3a_manifest_targets_only_reviewed_izh_2125_identity() -> None:
    manifest = load_catalogue_search_alias_manifest(
        REPOSITORY / "reference/catalogue/catalogue-search-aliases-v1.json"
    )

    assert manifest.schema_version == "catalogue-search-aliases-v1"
    assert len(manifest.entries) == 1
    entry = manifest.entries[0]
    assert str(entry.catalogue_item_id) == "57f7aa6e-4f73-4065-b57e-3337055dc447"
    assert entry.expected_name == "ИЖ-1500 Комби (ИЖ-2125)"
    assert set(entry.aliases) == {"ИЖ Комби", "ИЖ-2125", "ИЖ 2125", "ИЖ-1500 Комби"}


def test_alias_manifest_rejects_normalized_duplicates() -> None:
    with pytest.raises(ValidationError, match="unique after Catalogue normalization"):
        CatalogueSearchAliasManifest.model_validate(
            {
                "schema_version": "catalogue-search-aliases-v1",
                "entries": [
                    {
                        "catalogue_item_id": "57f7aa6e-4f73-4065-b57e-3337055dc447",
                        "expected_name": "ИЖ-1500 Комби (ИЖ-2125)",
                        "aliases": ["ИЖ 2125", "  иж   2125  "],
                        "evidence": ["reference/catalogue/illustration-poc-v1.json"],
                    }
                ],
            }
        )
