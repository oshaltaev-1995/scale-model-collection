"""Unit-level independent-review regressions for the R7B.1 corrective contract."""

from uuid import uuid4

import pytest

from scale_model_collection.r7_media_recovery import (
    ATTEMPT_STATE_MACHINE,
    R7ActorKind,
    R7ActorPrincipal,
    R7AttemptState,
    R7AuthorityKind,
    R7AuthorityPolicy,
    R7CompensationOutcome,
    R7Conflict,
    R7CorrectionState,
    R7HandoffDispatchOutcome,
    R7HandoffState,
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


def test_r7b1_url_canonicalization_is_structural_and_versioned() -> None:
    assert _reference_checksum("HTTPS://EXAMPLE.TEST:443/Model?Part=A") == _reference_checksum(
        "https://example.test/Model?Part=A"
    )
    assert _reference_checksum("http://example.test:80/") == _reference_checksum(
        "HTTP://EXAMPLE.TEST/"
    )
    assert _reference_checksum("https://münich.example/Model") == _reference_checksum(
        "https://xn--mnich-kva.example/Model"
    )
    assert _reference_checksum("https://example.test/%6dodel?Part=%4a") == _reference_checksum(
        "https://example.test/%6Dodel?Part=%4A"
    )
    assert _reference_checksum("https://example.test/%4Dodel") != _reference_checksum(
        "https://example.test/Model"
    )


@pytest.mark.parametrize(
    "source_identifier",
    [
        "https://example.test/Model#details",
        "https://user@example.test/Model",
        "https://user:secret@example.test/Model",
        "https://example.test/bad%2",
        "https://example.test/a path",
        "https://example.test\\Model",
        "https://bad_host.example/Model",
        "ftp://example.test/Model",
        "https:///Model",
    ],
)
def test_r7b1_ambiguous_or_credentialed_urls_are_rejected(source_identifier: str) -> None:
    with pytest.raises(R7Conflict, match="source_url"):
        _reference_checksum(source_identifier)


def test_r7b1_red_correction_required_attempt_cannot_complete() -> None:
    assert not ATTEMPT_STATE_MACHINE.allows(
        R7AttemptState.CORRECTION_REQUIRED,
        R7AttemptState.COMPLETED,
    )


def test_r7b1_transition_outcomes_are_typed_and_edge_specific() -> None:
    principal = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        user_id=None,
        non_user_identity="r7-orchestrator",
        operation_kind=R7OperationKind.HANDOFF_TRANSITION,
    )
    request = R7OperationRequest(
        operation_kind=R7OperationKind.HANDOFF_TRANSITION,
        job_id=uuid4(),
        resource_kind=R7ResourceKind.HANDOFF,
        resource_id=uuid4(),
        expected_state=R7HandoffState.PREPARED,
        target_state=R7HandoffState.DISPATCHED,
        expected_version=1,
        idempotency_key=uuid4(),
        request_fingerprint=b"r" * 32,
        authorization_reference="owner-intent:synthetic",
        audit_correlation_id=uuid4(),
    )
    with pytest.raises(R7Conflict, match="transition_outcome_required"):
        R7AuthorityPolicy().authorize(principal, request)

    R7AuthorityPolicy().authorize(
        principal,
        R7OperationRequest(
            **{
                **request.__dict__,
                "outcome": R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"p" * 32),
            }
        ),
    )
    with pytest.raises(R7Conflict, match="transition_outcome_not_allowed"):
        R7AuthorityPolicy().authorize(
            principal,
            R7OperationRequest(
                **{
                    **request.__dict__,
                    "expected_state": R7HandoffState.DISPATCHED,
                    "target_state": R7HandoffState.ACKNOWLEDGED,
                    "outcome": R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"p" * 32),
                }
            ),
        )


def test_r7b1_compensation_success_requires_zero_residuals() -> None:
    with pytest.raises(R7Conflict, match="transition_outcome_shape_invalid"):
        R7AuthorityPolicy()._validate_outcome(
            R7OperationRequest(
                operation_kind=R7OperationKind.CLEANUP_TRANSITION,
                job_id=uuid4(),
                resource_kind=R7ResourceKind.CLEANUP,
                resource_id=uuid4(),
                expected_state="executing",
                target_state="completed",
                expected_version=2,
                idempotency_key=uuid4(),
                request_fingerprint=b"r" * 32,
                authorization_reference="owner-intent:synthetic",
                audit_correlation_id=uuid4(),
                outcome=R7CompensationOutcome(
                    result_fingerprint=b"o" * 32,
                    residual_count=1,
                ),
            )
        )
