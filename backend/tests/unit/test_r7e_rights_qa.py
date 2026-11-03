"""R7E fail-closed rights, provenance, QA, and receipt-key contract."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import SecretStr

from scale_model_collection.catalogue_media_review import _publication_rights_complete
from scale_model_collection.config import Settings
from scale_model_collection.r7_handoff import derive_r7_receipt_signing_key
from scale_model_collection.r7_media_recovery import R7Conflict
from scale_model_collection.r7_rights_qa import (
    R7_RIGHTS_POLICY_VERSION,
    R7EligibilityError,
    R7LegalReviewProjection,
    R7RightsPolicyInput,
    canonical_r7e_reference_checksum,
    evaluate_rights_policy,
    project_r7_public_attribution,
    validate_factual_findings,
    validate_packet_output_facts,
)


def _attribution_row(
    ordinal: int, licence: str, text: str | None
) -> tuple[int, SimpleNamespace, SimpleNamespace]:
    return (
        ordinal,
        SimpleNamespace(id=UUID(int=ordinal)),
        SimpleNamespace(licence_policy_identifier=licence, attribution_text=text),
    )


@pytest.mark.parametrize(
    "disposition",
    ["unknown", "unverified", "restricted", "forbidden", "legal_review_required"],
)
def test_blocked_dispositions_never_become_engineering_eligible(disposition: str) -> None:
    decision = evaluate_rights_policy(
        R7RightsPolicyInput(
            disposition=disposition,
            licence_policy_identifier="public-domain",
            attribution_required=False,
            attribution_text=None,
            transformation_use="generation_and_transformation",
            restrictions=(),
        )
    )

    assert decision.eligible is False
    assert decision.effective_disposition != "allowed"
    assert decision.issue_codes


@pytest.mark.parametrize(
    ("licence", "attribution_required", "attribution_text"),
    [
        ("public-domain", False, None),
        ("cc0-1.0", False, None),
        ("cc-by-4.0", True, "Fixture Author — CC BY 4.0"),
    ],
)
def test_supported_complete_engineering_policy_shapes_are_eligible(
    licence: str,
    attribution_required: bool,
    attribution_text: str | None,
) -> None:
    decision = evaluate_rights_policy(
        R7RightsPolicyInput(
            disposition="allowed",
            licence_policy_identifier=licence,
            attribution_required=attribution_required,
            attribution_text=attribution_text,
            transformation_use="generation_and_transformation",
            restrictions=(),
        )
    )

    assert decision.eligible is True
    assert decision.effective_disposition == "allowed"
    assert decision.issue_codes == ()


@pytest.mark.parametrize(
    ("licence", "attribution_required", "attribution_text", "expected_issue"),
    [
        ("cc-by-4.0", True, None, "attribution_incomplete"),
        ("cc-by-4.0", False, None, "attribution_incomplete"),
        ("custom-owner-note", False, None, "licence_policy_unsupported"),
        ("", False, None, "licence_policy_missing"),
    ],
)
def test_allowed_label_is_insufficient_without_complete_supported_metadata(
    licence: str,
    attribution_required: bool,
    attribution_text: str | None,
    expected_issue: str,
) -> None:
    decision = evaluate_rights_policy(
        R7RightsPolicyInput(
            disposition="allowed",
            licence_policy_identifier=licence,
            attribution_required=attribution_required,
            attribution_text=attribution_text,
            transformation_use="generation_and_transformation",
            restrictions=(),
        )
    )

    assert decision.eligible is False
    assert decision.effective_disposition == "legal_review_required"
    assert expected_issue in decision.issue_codes


def test_reference_checksum_binds_policy_canonical_url_role_and_retention() -> None:
    common = {
        "job_id": UUID("10000000-0000-0000-0000-000000000001"),
        "subject_identity_version_id": UUID("20000000-0000-0000-0000-000000000002"),
        "reference_key": "fixture-reference",
        "source_identifier": "HTTPS://Example.TEST:443/Ref/Car?Image=A%2fb",
        "canonical_source_identifier": "https://example.test/Ref/Car?Image=A%2Fb",
        "source_type": "url",
        "source_role": "generation_input",
        "author_publisher": "Fixture Publisher",
        "accessed_on": date(2026, 11, 3),
        "rights_metadata": {"licence": "cc-by-4.0"},
        "restrictions": [],
        "version": 1,
        "policy_version": R7_RIGHTS_POLICY_VERSION,
        "retained_asset_checksum": None,
        "retention_permission_reference": None,
    }
    first = canonical_r7e_reference_checksum(**common)
    equivalent = canonical_r7e_reference_checksum(
        **{**common, "source_identifier": "https://example.test/Ref/Car?Image=A%2Fb"}
    )
    verification_only = canonical_r7e_reference_checksum(
        **{**common, "source_role": "visual_verification_only"}
    )

    assert first != equivalent
    assert first != verification_only


def test_reference_checksum_rejects_retained_bytes_without_permission() -> None:
    with pytest.raises(R7Conflict, match="retention_permission_required"):
        canonical_r7e_reference_checksum(
            job_id=UUID("10000000-0000-0000-0000-000000000001"),
            subject_identity_version_id=UUID("20000000-0000-0000-0000-000000000002"),
            reference_key="fixture-reference",
            source_identifier="https://example.test/reference",
            canonical_source_identifier="https://example.test/reference",
            source_type="url",
            source_role="generation_input",
            author_publisher="Fixture Publisher",
            accessed_on=date(2026, 11, 3),
            rights_metadata={"licence": "cc0-1.0"},
            restrictions=[],
            version=1,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            retained_asset_checksum=b"r" * 32,
            retention_permission_reference=None,
        )


def test_reference_checksum_rejects_credential_bearing_url() -> None:
    with pytest.raises(R7Conflict, match="source_url_userinfo_forbidden"):
        canonical_r7e_reference_checksum(
            job_id=UUID("10000000-0000-0000-0000-000000000001"),
            subject_identity_version_id=UUID("20000000-0000-0000-0000-000000000002"),
            reference_key="fixture-reference",
            source_identifier="https://user:secret@example.test/reference",
            canonical_source_identifier="https://user:secret@example.test/reference",
            source_type="url",
            source_role="generation_input",
            author_publisher="Fixture Publisher",
            accessed_on=date(2026, 11, 3),
            rights_metadata={"licence": "cc0-1.0"},
            restrictions=[],
            version=1,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            retained_asset_checksum=None,
            retention_permission_reference=None,
        )


def test_packet_output_facts_use_the_exact_packet_limits() -> None:
    constraints = {
        "allowed_media_types": ["image/png"],
        "max_bytes": 1_000,
        "max_width": 100,
        "max_height": 80,
    }
    assert (
        validate_packet_output_facts(
            constraints,
            byte_size=1_000,
            media_type="image/png",
            width=100,
            height=80,
        )
        == ()
    )
    assert "packet_max_bytes_exceeded" in validate_packet_output_facts(
        constraints,
        byte_size=1_001,
        media_type="image/png",
        width=100,
        height=80,
    )
    assert "packet_media_type_denied" in validate_packet_output_facts(
        constraints,
        byte_size=900,
        media_type="image/jpeg",
        width=100,
        height=80,
    )


def test_factual_findings_use_a_bounded_positive_schema() -> None:
    assert validate_factual_findings(
        [
            {"code": "identity_consistent", "outcome": "pass", "detail": "fixture"},
            {"code": "geometry_consistent", "outcome": "pass"},
            {"code": "colour_consistent", "outcome": "pass"},
            {"code": "markings_consistent", "outcome": "pass"},
        ]
    ) == (
        {"code": "identity_consistent", "detail": "fixture", "outcome": "pass"},
        {"code": "geometry_consistent", "outcome": "pass"},
        {"code": "colour_consistent", "outcome": "pass"},
        {"code": "markings_consistent", "outcome": "pass"},
    )
    with pytest.raises(R7Conflict, match="factual_findings_invalid"):
        validate_factual_findings(
            [{"code": "identity_consistent", "outcome": "pass", "raw_prompt": "secret"}]
        )


@pytest.mark.parametrize(
    ("extra", "error"),
    [
        ({"code": "identity_consistent", "outcome": "pass"}, "duplicate"),
        ({"code": "visual_ambiguity", "outcome": "pass"}, "blocker_invalid"),
    ],
)
def test_factual_findings_reject_duplicate_or_false_positive_blocker(
    extra: dict[str, object], error: str
) -> None:
    findings = [
        {"code": "identity_consistent", "outcome": "pass"},
        {"code": "geometry_consistent", "outcome": "pass"},
        {"code": "colour_consistent", "outcome": "pass"},
        {"code": "markings_consistent", "outcome": "pass"},
        extra,
    ]
    with pytest.raises(R7Conflict, match=error):
        validate_factual_findings(findings)


def test_public_attribution_projection_is_stable_deduplicated_and_provider_neutral() -> None:
    fingerprint = b"r" * 32
    projection = project_r7_public_attribution(
        reference_rows=(
            _attribution_row(1, "public-domain", None),
            _attribution_row(2, "cc-by-4.0", "Fixture  Author — CC BY 4.0"),
            _attribution_row(3, "cc-by-4.0", "Fixture Author — CC BY 4.0"),
            _attribution_row(4, "cc-by-4.0", "Second Author — CC BY 4.0"),
        ),
        rights_set_fingerprint=fingerprint,
    )

    assert projection.attribution_required is True
    assert projection.public_attribution == (
        "Fixture Author — CC BY 4.0 · Second Author — CC BY 4.0"
    )
    assert projection.credits == (
        "Fixture Author — CC BY 4.0",
        "Second Author — CC BY 4.0",
    )
    assert projection.rights_set_fingerprint == fingerprint
    assert len(projection.projection_fingerprint) == 32


def test_public_attribution_projection_is_empty_for_pd_and_cc0() -> None:
    projection = project_r7_public_attribution(
        reference_rows=(
            _attribution_row(1, "public-domain", None),
            _attribution_row(2, "cc0-1.0", None),
        ),
        rights_set_fingerprint=b"r" * 32,
    )

    assert projection.attribution_required is False
    assert projection.public_attribution is None
    assert projection.credits == ()


@pytest.mark.parametrize("credit", ["bad\ncredit", "x" * 1001])
def test_public_attribution_projection_rejects_unsafe_credit(credit: str) -> None:
    with pytest.raises(R7EligibilityError, match="attribution_projection"):
        project_r7_public_attribution(
            reference_rows=(_attribution_row(1, "cc-by-4.0", credit),),
            rights_set_fingerprint=b"r" * 32,
        )


def test_publication_rights_require_exact_credit_when_attribution_is_required() -> None:
    media = SimpleNamespace(
        rights_confirmed=True,
        rights_basis="generated",
        rights_declaration_version="fixture-v1",
        rights_declared_at=date(2026, 11, 3),
        attribution_required=True,
        public_attribution=None,
        evidence_note="Protected R7 evidence graph",
    )
    assert _publication_rights_complete(media) is False
    media.public_attribution = "Fixture Author — CC BY 4.0"
    assert _publication_rights_complete(media) is True


def test_legal_review_projection_is_an_explicit_privacy_allowlist() -> None:
    projection = R7LegalReviewProjection(
        case_id="case_opaque",
        state="open",
        issue_codes=("licence_policy_unsupported",),
        policy_version=R7_RIGHTS_POLICY_VERSION,
    )

    assert projection.as_dict() == {
        "case_id": "case_opaque",
        "issue_codes": ["licence_policy_unsupported"],
        "policy_version": R7_RIGHTS_POLICY_VERSION,
        "state": "open",
    }
    serialized = repr(projection.as_dict()).lower()
    for forbidden in (
        "source_identifier",
        "storage_key",
        "token",
        "credential",
        "rights_metadata",
        "legal_note",
    ):
        assert forbidden not in serialized


def test_r7_receipt_signing_key_is_versioned_and_domain_separated() -> None:
    settings = Settings()
    root = settings.email_payload_key.get_secret_value().encode("utf-8")
    first = derive_r7_receipt_signing_key(settings)
    second = derive_r7_receipt_signing_key(settings)

    assert first == second
    assert first != root
    assert len(first) == 32

    changed = derive_r7_receipt_signing_key(
        settings.model_copy(update={"email_payload_key": SecretStr("different-test-root")})
    )
    assert changed != first
