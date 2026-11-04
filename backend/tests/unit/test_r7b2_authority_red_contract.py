"""RED contract for the bounded R7B.2 authority closeout.

These tests intentionally describe the accepted R7B.2 behaviour before the
foundation implementation is changed.
"""

from uuid import uuid4

import pytest

from scale_model_collection.r7_media_recovery import (
    MACHINES,
    RESOURCE_OPERATION,
    R7ActorKind,
    R7ActorPrincipal,
    R7AttemptCorrectionOutcome,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7AuthorityPolicy,
    R7CandidateRegistrationOutcome,
    R7CompensationOutcome,
    R7CompensationState,
    R7CorrectionState,
    R7ExternalResultQuarantineOutcome,
    R7ExternalResultState,
    R7HandoffDispatchOutcome,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7ResourceKind,
)


@pytest.mark.parametrize(
    ("actor_kind", "authority_kind", "identity"),
    [
        (R7ActorKind.SERVICE, R7AuthorityKind.OWNER, "r7-orchestrator"),
        (R7ActorKind.SERVICE, R7AuthorityKind.REVIEWER, "r7-orchestrator"),
        (R7ActorKind.WORKER, R7AuthorityKind.BOUNDED_SERVICE, "r7-ingress-worker"),
        (
            R7ActorKind.SYSTEM_RECOVERY,
            R7AuthorityKind.BOUNDED_WORKER,
            "r7-recovery",
        ),
    ],
)
def test_r7b2_red_non_user_actor_authority_pairs_fail_closed(
    actor_kind: R7ActorKind,
    authority_kind: R7AuthorityKind,
    identity: str,
) -> None:
    principal = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=actor_kind,
        authority_kind=authority_kind,
        user_id=None,
        non_user_identity=identity,
        operation_kind=R7OperationKind.JOB_TRANSITION,
    )
    request = R7OperationRequest(
        operation_kind=R7OperationKind.JOB_TRANSITION,
        job_id=uuid4(),
        resource_kind=R7ResourceKind.JOB,
        resource_id=uuid4(),
        expected_state=R7JobState.READY,
        target_state=R7JobState.RUNNING,
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"r" * 32,
        authorization_reference="owner-intent:red",
        audit_correlation_id=uuid4(),
    )

    with pytest.raises(R7AuthorityDenied, match="actor_authority_pair_invalid"):
        R7AuthorityPolicy().authorize(principal, request)


def test_r7b2_red_user_cannot_carry_non_user_authority() -> None:
    principal = R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        user_id=uuid4(),
        non_user_identity=None,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_active=True,
        user_is_owner=True,
    )
    request = R7OperationRequest(
        operation_kind=R7OperationKind.JOB_TRANSITION,
        job_id=uuid4(),
        resource_kind=R7ResourceKind.JOB,
        resource_id=uuid4(),
        expected_state=R7JobState.DRAFT,
        target_state=R7JobState.READY,
        expected_version=1,
        idempotency_key=uuid4(),
        request_fingerprint=b"r" * 32,
        authorization_reference="owner-intent:red",
        audit_correlation_id=uuid4(),
    )

    with pytest.raises(R7AuthorityDenied, match="actor_authority_pair_invalid"):
        R7AuthorityPolicy().authorize(principal, request)


def _principal(
    actor_kind: R7ActorKind,
    operation: R7OperationKind,
) -> R7ActorPrincipal:
    authority = {
        R7ActorKind.USER: R7AuthorityKind.OWNER,
        R7ActorKind.SERVICE: R7AuthorityKind.BOUNDED_SERVICE,
        R7ActorKind.WORKER: R7AuthorityKind.BOUNDED_WORKER,
        R7ActorKind.SYSTEM_RECOVERY: R7AuthorityKind.SYSTEM_RECOVERY,
    }[actor_kind]
    return R7ActorPrincipal(
        actor_id=uuid4(),
        actor_kind=actor_kind,
        authority_kind=authority,
        user_id=uuid4() if actor_kind == R7ActorKind.USER else None,
        non_user_identity={
            R7ActorKind.USER: None,
            R7ActorKind.SERVICE: "r7-orchestrator",
            R7ActorKind.WORKER: "r7-ingress-worker",
            R7ActorKind.SYSTEM_RECOVERY: "r7-recovery",
        }[actor_kind],
        operation_kind=operation,
        user_active=True,
        user_is_owner=actor_kind == R7ActorKind.USER,
    )


def _edge_request(
    resource: R7ResourceKind,
    current: str,
    target: str,
) -> R7OperationRequest:
    outcome = None
    if resource == R7ResourceKind.HANDOFF and (
        current == R7HandoffState.PREPARED and target == R7HandoffState.DISPATCHED
    ):
        outcome = R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"h" * 32)
    elif resource == R7ResourceKind.EXTERNAL_RESULT and (
        current == R7ExternalResultState.RECEIVED and target == R7ExternalResultState.QUARANTINED
    ):
        outcome = R7ExternalResultQuarantineOutcome(quarantine_locator_fingerprint=b"q" * 32)
    elif resource == R7ResourceKind.ATTEMPT and target == "correction_required":
        outcome = R7AttemptCorrectionOutcome(correction_request_id=uuid4())
    elif resource == R7ResourceKind.CANDIDATE_REGISTRATION and target == "registered":
        outcome = R7CandidateRegistrationOutcome(catalogue_media_id=uuid4())
    elif resource in {R7ResourceKind.CLEANUP, R7ResourceKind.ROLLBACK} and (
        (
            current == R7CompensationState.EXECUTING
            or (current == R7CompensationState.PLANNED and target == R7CompensationState.FAILED)
        )
        and target
        in {
            R7CompensationState.COMPLETED,
            R7CompensationState.PARTIAL,
            R7CompensationState.FAILED,
        }
    ):
        outcome = R7CompensationOutcome(
            result_fingerprint=b"c" * 32,
            residual_count=0 if target == R7CompensationState.COMPLETED else 1,
        )
    failure_targets = {
        R7ResourceKind.JOB: {"failed"},
        R7ResourceKind.HANDOFF: {"timed_out", "failed"},
        R7ResourceKind.ATTEMPT: {"rejected", "failed"},
        R7ResourceKind.EXTERNAL_RESULT: {"rejected", "failed"},
        R7ResourceKind.CORRECTION: set(),
        R7ResourceKind.CANDIDATE_REGISTRATION: {"failed", "cleanup_required"},
        R7ResourceKind.CLEANUP: {"partial", "failed"},
        R7ResourceKind.ROLLBACK: {"partial", "failed"},
    }
    job_id = uuid4()
    return R7OperationRequest(
        operation_kind=RESOURCE_OPERATION[resource],
        job_id=job_id,
        resource_kind=resource,
        resource_id=job_id if resource == R7ResourceKind.JOB else uuid4(),
        expected_state=current,
        target_state=target,
        expected_version=1,
        idempotency_key=uuid4(),
        request_fingerprint=b"r" * 32,
        authorization_reference="owner-intent:matrix",
        audit_correlation_id=uuid4(),
        failure_code="matrix_failure" if target in failure_targets[resource] else None,
        outcome=outcome,
    )


def test_r7b2_actor_authority_matrix_covers_every_python_edge() -> None:
    checked = 0
    for resource, machine in MACHINES.items():
        for current, targets in machine.transitions.items():
            for target in targets:
                request = _edge_request(resource, current, target)
                for actor_kind in R7ActorKind:
                    allowed = False
                    if resource == R7ResourceKind.JOB:
                        allowed = (
                            actor_kind == R7ActorKind.USER
                            if target in {R7JobState.READY, R7JobState.CANCEL_REQUESTED}
                            else actor_kind == R7ActorKind.SERVICE
                        )
                    elif resource in {
                        R7ResourceKind.HANDOFF,
                        R7ResourceKind.ATTEMPT,
                        R7ResourceKind.CANDIDATE_REGISTRATION,
                    }:
                        allowed = actor_kind == R7ActorKind.SERVICE
                    elif resource == R7ResourceKind.EXTERNAL_RESULT:
                        allowed = actor_kind == R7ActorKind.WORKER
                    elif resource == R7ResourceKind.CORRECTION:
                        allowed = (
                            actor_kind == R7ActorKind.SERVICE
                            if target == R7CorrectionState.CONSUMED
                            else actor_kind == R7ActorKind.USER
                        )
                    elif resource == R7ResourceKind.CLEANUP:
                        allowed = actor_kind in {
                            R7ActorKind.USER,
                            R7ActorKind.WORKER,
                            R7ActorKind.SYSTEM_RECOVERY,
                        }
                    elif resource == R7ResourceKind.ROLLBACK:
                        allowed = actor_kind in {
                            R7ActorKind.USER,
                            R7ActorKind.SYSTEM_RECOVERY,
                        }
                    if allowed:
                        R7AuthorityPolicy().authorize(
                            _principal(actor_kind, request.operation_kind), request
                        )
                    else:
                        with pytest.raises(R7AuthorityDenied):
                            R7AuthorityPolicy().authorize(
                                _principal(actor_kind, request.operation_kind), request
                            )
                    checked += 1
    assert checked > 100
