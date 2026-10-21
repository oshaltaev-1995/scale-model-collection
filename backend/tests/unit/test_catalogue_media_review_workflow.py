"""Focused invariants for item-centric media review and bounded reconciliation."""

import json
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter

from scale_model_collection.catalogue_contributions import ContributionCreate
from scale_model_collection.catalogue_media_review import selection_fingerprint
from scale_model_collection.catalogue_review_reconciliation_cli import (
    _existing_decision_record,
    _targets,
)

REPOSITORY = Path(__file__).parents[3]


def test_selection_fingerprint_is_release_and_exact_version_specific() -> None:
    item_id = uuid4()
    media_id = uuid4()
    attempt_id = uuid4()
    checksum = b"a" * 32
    exact = selection_fingerprint(
        item_id=item_id,
        media_id=media_id,
        attempt_id=attempt_id,
        content_sha256=checksum,
    )
    assert exact == selection_fingerprint(
        item_id=item_id,
        media_id=media_id,
        attempt_id=attempt_id,
        content_sha256=checksum,
    )
    assert exact != selection_fingerprint(
        item_id=uuid4(),
        media_id=media_id,
        attempt_id=attempt_id,
        content_sha256=checksum,
    )
    assert exact != selection_fingerprint(
        item_id=item_id,
        media_id=media_id,
        attempt_id=attempt_id,
        content_sha256=b"b" * 32,
    )


def test_reconciliation_is_exactly_52_saratov_and_12_cross_series_destinations() -> None:
    saratov = json.loads(
        (REPOSITORY / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json").read_text()
    )
    cross_series = json.loads(
        (
            REPOSITORY / "reference/catalogue/saratov-owner-approved-reconciliation-v1.json"
        ).read_text()
    )
    targets = _targets(saratov, cross_series)
    assert len(targets) == 64
    assert len({target["item_id"] for target in targets}) == 64
    assert sum(target["scope"] == "saratov" for target in targets) == 52
    assert sum(target["scope"] == "cross_series" for target in targets) == 12
    assert all(len(target["checksum"]) == 64 for target in targets)


def test_reconciliation_preserves_a_later_owner_rejection_as_an_explicit_conflict() -> None:
    item_id = uuid4()
    record, conflict = _existing_decision_record(
        item_id=item_id,
        decision="replacement_required",
        decision_source="manual_review",
    )
    assert record == {
        "item_id": str(item_id),
        "decision": "replacement_required",
        "decision_source": "manual_review",
    }
    assert conflict is True


def test_missing_series_is_a_typed_standalone_contribution() -> None:
    payload = TypeAdapter(ContributionCreate).validate_python(
        {
            "contribution_type": "missing_series",
            "proposed": {"manufacturer_name": " DeAgostini ", "series_name": " New Series "},
            "explanation": "The publisher announced the series.",
        }
    )
    assert payload.contribution_type == "missing_series"
    assert payload.proposed.manufacturer_name == "DeAgostini"
    assert payload.proposed.series_name == "New Series"
