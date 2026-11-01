"""RED contract for the bounded R7B.2 authority closeout.

These tests intentionally describe the accepted R7B.2 behaviour before the
foundation implementation is changed.
"""

from uuid import uuid4

import pytest

from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7ActorPrincipal,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7AuthorityPolicy,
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
