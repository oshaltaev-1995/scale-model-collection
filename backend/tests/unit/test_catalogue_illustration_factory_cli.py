"""Delegated campaign CLI and review-provenance contracts."""

from datetime import UTC, datetime
from uuid import uuid4

from scale_model_collection.catalogue_illustration_factory_cli import (
    _review_provenance,
    build_parser,
)


def test_existing_human_review_exports_as_owner_without_rewriting_history() -> None:
    reviewer_id = uuid4()
    reviewed_at = datetime.now(UTC)

    result = _review_provenance(
        campaign_review=None,
        reviewer_user_id=reviewer_id,
        reviewed_at=reviewed_at,
        review_reason="Existing owner decision",
    )

    assert result == {
        "reviewer_type": "owner",
        "reviewer_user_id": reviewer_id,
        "timestamp": reviewed_at,
        "reason": "Existing owner decision",
    }


def test_campaign_review_cli_is_preview_by_default_and_requires_explicit_apply() -> None:
    reviewer_id = uuid4()
    common = [
        "campaign-review",
        "vaz-2101",
        "approved",
        "--reviewer",
        str(reviewer_id),
        "--campaign",
        "wave-001",
        "--confidence",
        "high",
        "--evidence-fingerprint",
        "f" * 64,
        "--reason",
        "Verified routine candidate",
    ]

    assert build_parser().parse_args(common).apply is False
    assert build_parser().parse_args([*common, "--apply"]).apply is True
