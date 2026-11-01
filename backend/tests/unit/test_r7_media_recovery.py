"""R7B exact state, checksum, and deny-by-default authority coverage."""

from itertools import product
from uuid import uuid4

import pytest

from scale_model_collection.r7_media_recovery import (
    ATTEMPT_STATE_MACHINE,
    COMPENSATION_STATE_MACHINE,
    CORRECTION_STATE_MACHINE,
    HANDOFF_STATE_MACHINE,
    JOB_STATE_MACHINE,
    MACHINES,
    NON_USER_ALLOWLIST,
    REGISTRATION_STATE_MACHINE,
    RESULT_STATE_MACHINE,
    R7ActorKind,
    R7ActorPrincipal,
    R7AttemptState,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7AuthorityPolicy,
    R7CompensationState,
    R7Conflict,
    R7CorrectionState,
    R7EvidenceWriteRequest,
    R7ExternalResultState,
    R7FoundationError,
    R7HandoffState,
    R7InvalidTransition,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7RegistrationState,
    R7ResourceKind,
    canonical_reference_record_checksum,
    canonical_sha256,
)


@pytest.mark.parametrize(
    ("machine", "states"),
    [
        (JOB_STATE_MACHINE, list(R7JobState)),
        (HANDOFF_STATE_MACHINE, list(R7HandoffState)),
        (ATTEMPT_STATE_MACHINE, list(R7AttemptState)),
        (RESULT_STATE_MACHINE, list(R7ExternalResultState)),
        (CORRECTION_STATE_MACHINE, list(R7CorrectionState)),
        (REGISTRATION_STATE_MACHINE, list(R7RegistrationState)),
        (COMPENSATION_STATE_MACHINE, list(R7CompensationState)),
    ],
)
def test_state_machines_are_exact_and_terminal_states_never_reopen(
    machine: object, states: list[object]
) -> None:
    typed_machine = machine
    for current, target in product(states, repeat=2):
        expected = target in typed_machine.transitions.get(current, frozenset())  # type: ignore[attr-defined]
        assert typed_machine.allows(current, target) is expected  # type: ignore[attr-defined]
    for terminal in typed_machine.terminal:  # type: ignore[attr-defined]
        assert typed_machine.transitions.get(terminal, frozenset()) == frozenset()  # type: ignore[attr-defined]


def _request(
    *,
    operation: R7OperationKind,
    resource: R7ResourceKind,
    current: str,
    target: str,
) -> R7OperationRequest:
    job_id = uuid4()
    return R7OperationRequest(
        operation_kind=operation,
        job_id=job_id,
        resource_kind=resource,
        resource_id=job_id,
        expected_state=current,
        target_state=target,
        expected_version=1,
        idempotency_key=uuid4(),
        request_fingerprint=b"r" * 32,
        authorization_reference="owner-grant:test",
        audit_correlation_id=uuid4(),
    )


def test_owner_authorizes_job_but_service_cannot_create_owner_authority() -> None:
    owner = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        user_id=uuid4(),
        non_user_identity=None,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_active=True,
        user_is_owner=True,
    )
    request = _request(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        current=R7JobState.DRAFT,
        target=R7JobState.READY,
    )
    R7AuthorityPolicy().authorize(owner, request)

    service = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        user_id=None,
        non_user_identity="r7-orchestrator",
        operation_kind=R7OperationKind.JOB_TRANSITION,
    )
    with pytest.raises(R7AuthorityDenied, match="job_authorization_owner_required"):
        R7AuthorityPolicy().authorize(service, request)


def test_service_worker_and_recovery_allowlists_are_exact() -> None:
    assert NON_USER_ALLOWLIST == {
        (R7ActorKind.SERVICE, "r7-orchestrator"): frozenset(
            {
                R7OperationKind.JOB_TRANSITION,
                R7OperationKind.HANDOFF_TRANSITION,
                R7OperationKind.ATTEMPT_TRANSITION,
                R7OperationKind.CORRECTION_TRANSITION,
                R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
            }
        ),
        (R7ActorKind.WORKER, "r7-ingress-worker"): frozenset(
            {
                R7OperationKind.ATTEMPT_TRANSITION,
                R7OperationKind.RESULT_TRANSITION,
                R7OperationKind.TECHNICAL_QA_RECORD,
                R7OperationKind.FACTUAL_QA_RECORD,
                R7OperationKind.CLEANUP_TRANSITION,
            }
        ),
        (R7ActorKind.SYSTEM_RECOVERY, "r7-recovery"): frozenset(
            {R7OperationKind.CLEANUP_TRANSITION, R7OperationKind.ROLLBACK_TRANSITION}
        ),
    }
    all_granted = set().union(*NON_USER_ALLOWLIST.values())
    assert not {
        "approve",
        "reject",
        "select",
        "mark_suitable",
        "publish",
        "unpublish",
        "private_media_read",
        "collection_item_read",
    }.intersection(operation.value for operation in all_granted)

    worker = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        user_id=None,
        non_user_identity="r7-ingress-worker",
        operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
    )
    R7AuthorityPolicy().authorize_evidence(
        worker,
        R7EvidenceWriteRequest(
            operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
            job_id=uuid4(),
            resource_id=uuid4(),
            request_fingerprint=b"e" * 32,
            authorization_reference="manifest:test",
            audit_correlation_id=uuid4(),
        ),
    )


def test_reviewer_and_unknown_non_user_fail_closed() -> None:
    request = _request(
        operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
        resource=R7ResourceKind.CANDIDATE_REGISTRATION,
        current=R7RegistrationState.PREPARED,
        target=R7RegistrationState.REGISTERING,
    )
    reviewer = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.REVIEWER,
        user_id=uuid4(),
        non_user_identity=None,
        operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
        user_active=True,
        user_is_reviewer=True,
    )
    with pytest.raises(R7AuthorityDenied, match="reviewer_operation_denied"):
        R7AuthorityPolicy().authorize(reviewer, request)

    unknown_service = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        user_id=None,
        non_user_identity="unknown-service",
        operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
    )
    with pytest.raises(R7AuthorityDenied, match="non_user_operation_denied"):
        R7AuthorityPolicy().authorize(unknown_service, request)


def test_user_and_non_user_identity_shapes_are_mutually_exclusive() -> None:
    request = _request(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        current=R7JobState.DRAFT,
        target=R7JobState.READY,
    )
    fake_user = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        user_id=uuid4(),
        non_user_identity="fake-owner-service",
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_active=True,
        user_is_owner=True,
    )
    with pytest.raises(R7AuthorityDenied, match="user_actor_shape_invalid"):
        R7AuthorityPolicy().authorize(fake_user, request)


def test_unknown_and_disallowed_transitions_are_sanitized() -> None:
    owner = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        user_id=uuid4(),
        non_user_identity=None,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_active=True,
        user_is_owner=True,
    )
    unknown = _request(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        current="published",
        target=R7JobState.READY,
    )
    with pytest.raises(R7InvalidTransition, match="state_unknown"):
        R7AuthorityPolicy().authorize(owner, unknown)
    with pytest.raises(ValueError, match="not sanitized"):
        R7FoundationError("unsafe error: secret/path")
    assert R7Conflict("stale_state_version").code == "stale_state_version"


def test_canonical_reference_record_and_byte_checksum_semantics_are_separate() -> None:
    first = canonical_reference_record_checksum(
        source_identifier=" HTTPS://EXAMPLE.TEST/model ",
        source_type="url",
        source_role="visual_verification_only",
        author_publisher=" Archive ",
        accessed_on="2026-11-01",
        rights_metadata={"disposition": "allowed", "license": "CC0"},
        restrictions=[" attribution ", "no-private-media"],
        version=1,
    )
    reordered = canonical_reference_record_checksum(
        source_identifier="https://example.test/model",
        source_type="url",
        source_role="visual_verification_only",
        author_publisher="Archive",
        accessed_on="2026-11-01",
        rights_metadata={"license": "CC0", "disposition": "allowed"},
        restrictions=["no-private-media", "attribution"],
        version=1,
    )
    assert first == reordered
    assert first != canonical_sha256(b"optional retained bytes".hex())
    assert first != canonical_reference_record_checksum(
        source_identifier="https://example.test/model",
        source_type="url",
        source_role="generation_input",
        author_publisher="Archive",
        accessed_on="2026-11-01",
        rights_metadata={"license": "CC0", "disposition": "allowed"},
        restrictions=["attribution", "no-private-media"],
        version=1,
    )


def test_factory_completion_vocabulary_never_contains_publication() -> None:
    assert "published" not in {state.value for state in R7JobState}
    assert "published" not in {state.value for state in R7RegistrationState}
    assert set(MACHINES) == set(R7ResourceKind)
