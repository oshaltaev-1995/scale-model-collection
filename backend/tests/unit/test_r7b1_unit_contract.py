"""Unit-level independent-review regressions for the R7B.1 corrective contract."""

from uuid import uuid4

from scale_model_collection.r7_media_recovery import (
    ATTEMPT_STATE_MACHINE,
    R7ActorKind,
    R7ActorPrincipal,
    R7AttemptState,
    R7AuthorityKind,
    R7AuthorityPolicy,
    R7CorrectionState,
    R7OperationKind,
    R7OperationRequest,
    R7ResourceKind,
    canonical_reference_record_checksum,
)


def _reference_checksum(source_identifier: str, *, source_type: str = "url") -> bytes:
    return canonical_reference_record_checksum(
        source_identifier=source_identifier,
        source_type=source_type,
        source_role="visual_verification_only",
        author_publisher="Synthetic archive",
        accessed_on="2026-11-01",
        rights_metadata={"disposition": "allowed", "license": "CC0"},
        restrictions=[],
        version=1,
    )


def test_r7b1_red_correction_accept_to_consumed_is_authorized_for_orchestrator() -> None:
    job_id = uuid4()
    principal = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        user_id=None,
        non_user_identity="r7-orchestrator",
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
    )
    request = R7OperationRequest(
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        job_id=job_id,
        resource_kind=R7ResourceKind.CORRECTION,
        resource_id=uuid4(),
        expected_state=R7CorrectionState.ACCEPTED,
        target_state=R7CorrectionState.CONSUMED,
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"c" * 32,
        authorization_reference="owner-intent:synthetic",
        audit_correlation_id=uuid4(),
    )

    R7AuthorityPolicy().authorize(principal, request)


def test_r7b1_red_url_path_and_query_case_remain_distinct() -> None:
    assert _reference_checksum("HTTPS://EXAMPLE.TEST/Model?Part=A") != _reference_checksum(
        "https://example.test/model?part=a"
    )


def test_r7b1_red_local_identifiers_are_not_url_normalized() -> None:
    assert _reference_checksum(
        "Archive/Model-A", source_type="local_identifier"
    ) != _reference_checksum("archive/model-a", source_type="local_identifier")


def test_r7b1_red_correction_required_attempt_cannot_complete() -> None:
    assert not ATTEMPT_STATE_MACHINE.allows(
        R7AttemptState.CORRECTION_REQUIRED,
        R7AttemptState.COMPLETED,
    )
