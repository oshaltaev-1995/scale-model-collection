"""A text attribution cannot bypass exact reviewed source evidence."""

import copy
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_manufacturer_scope import production_is_evidenced
from scale_model_collection.models import (
    CatalogueManufacturer,
    CatalogueProductionAssignment,
    CatalogueSourceRecord,
)
from scale_model_collection.security import utcnow


def _evidence():
    item_id, maker_id, source_id = uuid4(), uuid4(), uuid4()
    candidate = {
        "production_assignments": [
            {
                "source_fact_key": "factory",
                "manufacturer": "УАЗ",
                "role": "produced_by",
            }
        ]
    }
    maker = CatalogueManufacturer(
        id=maker_id, name="УАЗ", normalized_name="уаз", editorial_state="published"
    )
    source = CatalogueSourceRecord(
        id=source_id,
        target_catalogue_item_id=item_id,
        status="applied",
        candidate_json=candidate,
        candidate_sha256=sha256_json(candidate),
        reviewed_candidate_sha256=sha256_json(candidate),
        reviewed_at=utcnow(),
    )
    row = CatalogueProductionAssignment(
        id=uuid4(),
        catalogue_item_id=item_id,
        manufacturer_id=maker_id,
        role="produced_by",
        source_record_id=source_id,
        source_fact_key="factory",
    )
    return row, source, maker


def test_current_reviewed_production_is_evidenced():
    row, source, maker = _evidence()
    assert production_is_evidenced(row, source, maker)
    source.status = "approved"
    assert production_is_evidenced(row, source, maker)


@pytest.mark.parametrize(
    "mutation",
    [
        "unreviewed",
        "stale_hash",
        "changed_json",
        "other_item",
        "other_source",
        "other_maker",
        "wrong_role",
        "wrong_sequence",
        "duplicate_fact",
        "archived",
    ],
)
def test_unproven_or_stale_assignment_never_expands_a_public_maker(mutation):
    row, source, maker = _evidence()
    if mutation == "unreviewed":
        source.status = "needs_review"
    elif mutation == "stale_hash":
        source.reviewed_candidate_sha256 = bytes(32)
    elif mutation == "changed_json":
        source.candidate_json = {"production_assignments": []}
    elif mutation == "other_item":
        source.target_catalogue_item_id = uuid4()
    elif mutation == "other_source":
        row.source_record_id = uuid4()
    elif mutation == "other_maker":
        maker.normalized_name = "газ"
    elif mutation == "wrong_role":
        row.role = "tooling_owner"
    elif mutation == "wrong_sequence":
        row.sequence_ordinal = 2
    elif mutation == "duplicate_fact":
        source.candidate_json["production_assignments"] *= 2
        source.candidate_sha256 = source.reviewed_candidate_sha256 = sha256_json(
            source.candidate_json
        )
    elif mutation == "archived":
        maker.editorial_state = "archived"
    assert not production_is_evidenced(row, source, maker)


def test_period_and_role_must_match_the_reviewed_fact():
    row, source, maker = _evidence()
    candidate = copy.deepcopy(source.candidate_json)
    candidate["production_assignments"][0]["role"] = "assembled_by"
    source.candidate_json = candidate
    source.candidate_sha256 = source.reviewed_candidate_sha256 = sha256_json(candidate)
    assert not production_is_evidenced(row, source, maker)
    row.role = "assembled_by"
    assert production_is_evidenced(row, source, maker)
    row.period_display_text = "invented date"
    assert not production_is_evidenced(row, source, maker)
