"""R7 controlled-media-recovery state, checksums, authority, and repository foundation.

R7B intentionally contains no provider adapter, raster handling, object-storage operation,
CatalogueMedia registration execution, or publication command.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Final, Protocol, TypeVar, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import User, UserStatus
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CorrectionRequest,
    R7ExternalResultReceipt,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7RollbackEvent,
    R7StateTransitionAudit,
)


class R7ActorKind(StrEnum):
    USER = "user"
    SERVICE = "service"
    WORKER = "worker"
    SYSTEM_RECOVERY = "system_recovery"


class R7AuthorityKind(StrEnum):
    OWNER = "owner"
    REVIEWER = "reviewer"
    BOUNDED_SERVICE = "bounded_service"
    BOUNDED_WORKER = "bounded_worker"
    SYSTEM_RECOVERY = "system_recovery"


class R7OperationKind(StrEnum):
    JOB_CREATE = "job_create"
    JOB_TRANSITION = "job_transition"
    SUBJECT_RECORD = "subject_record"
    SOURCE_REFERENCE_RECORD = "source_reference_record"
    RIGHTS_DISPOSITION_RECORD = "rights_disposition_record"
    PACKET_RECORD = "packet_record"
    HANDOFF_TRANSITION = "handoff_transition"
    ATTEMPT_TRANSITION = "attempt_transition"
    RESULT_TRANSITION = "result_transition"
    TECHNICAL_QA_RECORD = "technical_qa_record"
    FACTUAL_QA_RECORD = "factual_qa_record"
    CORRECTION_TRANSITION = "correction_transition"
    CANDIDATE_REGISTRATION_TRANSITION = "candidate_registration_transition"
    REVIEWER_RECOMMENDATION_RECORD = "reviewer_recommendation_record"
    CLEANUP_TRANSITION = "cleanup_transition"
    ROLLBACK_TRANSITION = "rollback_transition"


class R7ResourceKind(StrEnum):
    JOB = "job"
    HANDOFF = "handoff"
    ATTEMPT = "attempt"
    EXTERNAL_RESULT = "external_result"
    CORRECTION = "correction"
    CANDIDATE_REGISTRATION = "candidate_registration"
    CLEANUP = "cleanup"
    ROLLBACK = "rollback"


class R7JobState(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"


class R7HandoffState(StrEnum):
    PREPARED = "prepared"
    DISPATCHED = "dispatched"
    ACKNOWLEDGED = "acknowledged"
    RESULT_RECEIVED = "result_received"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    FAILED = "failed"


class R7AttemptState(StrEnum):
    PREPARED = "prepared"
    HANDOFF_PENDING = "handoff_pending"
    RENDERING = "rendering"
    RESULT_RECEIVED = "result_received"
    QA_PENDING = "qa_pending"
    CORRECTION_REQUIRED = "correction_required"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    FAILED = "failed"


class R7ExternalResultState(StrEnum):
    RECEIVED = "received"
    QUARANTINED = "quarantined"
    ACCEPTED_FOR_QA = "accepted_for_qa"
    REJECTED = "rejected"
    FAILED = "failed"


class R7CorrectionState(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CONSUMED = "consumed"
    CANCELLED = "cancelled"


class R7RegistrationState(StrEnum):
    PREPARED = "prepared"
    REGISTERING = "registering"
    REGISTERED = "registered"
    FAILED = "failed"
    CLEANUP_REQUIRED = "cleanup_required"
    CANCELLED = "cancelled"


class R7CompensationState(StrEnum):
    PLANNED = "planned"
    EXECUTING = "executing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


StateT = TypeVar("StateT", bound=StrEnum)


@dataclass(frozen=True)
class R7StateMachine[StateT]:
    transitions: dict[StateT, frozenset[StateT]]
    terminal: frozenset[StateT]

    def allows(self, current: StateT, target: StateT) -> bool:
        return target in self.transitions.get(current, frozenset())


JOB_STATE_MACHINE = R7StateMachine(
    transitions={
        R7JobState.DRAFT: frozenset({R7JobState.READY}),
        R7JobState.READY: frozenset(
            {R7JobState.RUNNING, R7JobState.CANCEL_REQUESTED, R7JobState.FAILED}
        ),
        R7JobState.RUNNING: frozenset(
            {
                R7JobState.PAUSED,
                R7JobState.CANCEL_REQUESTED,
                R7JobState.COMPLETED,
                R7JobState.FAILED,
            }
        ),
        R7JobState.PAUSED: frozenset(
            {R7JobState.RUNNING, R7JobState.CANCEL_REQUESTED, R7JobState.FAILED}
        ),
        R7JobState.CANCEL_REQUESTED: frozenset({R7JobState.CANCELLED, R7JobState.FAILED}),
    },
    terminal=frozenset({R7JobState.CANCELLED, R7JobState.COMPLETED, R7JobState.FAILED}),
)

HANDOFF_STATE_MACHINE = R7StateMachine(
    transitions={
        R7HandoffState.PREPARED: frozenset(
            {R7HandoffState.DISPATCHED, R7HandoffState.CANCELLED, R7HandoffState.FAILED}
        ),
        R7HandoffState.DISPATCHED: frozenset(
            {
                R7HandoffState.ACKNOWLEDGED,
                R7HandoffState.RESULT_RECEIVED,
                R7HandoffState.CANCELLED,
                R7HandoffState.TIMED_OUT,
                R7HandoffState.FAILED,
            }
        ),
        R7HandoffState.ACKNOWLEDGED: frozenset(
            {
                R7HandoffState.RESULT_RECEIVED,
                R7HandoffState.CANCELLED,
                R7HandoffState.TIMED_OUT,
                R7HandoffState.FAILED,
            }
        ),
    },
    terminal=frozenset(
        {
            R7HandoffState.RESULT_RECEIVED,
            R7HandoffState.CANCELLED,
            R7HandoffState.TIMED_OUT,
            R7HandoffState.FAILED,
        }
    ),
)

ATTEMPT_STATE_MACHINE = R7StateMachine(
    transitions={
        R7AttemptState.PREPARED: frozenset(
            {R7AttemptState.HANDOFF_PENDING, R7AttemptState.CANCELLED, R7AttemptState.FAILED}
        ),
        R7AttemptState.HANDOFF_PENDING: frozenset(
            {R7AttemptState.RENDERING, R7AttemptState.CANCELLED, R7AttemptState.FAILED}
        ),
        R7AttemptState.RENDERING: frozenset(
            {R7AttemptState.RESULT_RECEIVED, R7AttemptState.CANCELLED, R7AttemptState.FAILED}
        ),
        R7AttemptState.RESULT_RECEIVED: frozenset(
            {R7AttemptState.QA_PENDING, R7AttemptState.REJECTED, R7AttemptState.FAILED}
        ),
        R7AttemptState.QA_PENDING: frozenset(
            {
                R7AttemptState.CORRECTION_REQUIRED,
                R7AttemptState.COMPLETED,
                R7AttemptState.REJECTED,
                R7AttemptState.FAILED,
            }
        ),
        R7AttemptState.CORRECTION_REQUIRED: frozenset(
            {
                R7AttemptState.COMPLETED,
                R7AttemptState.REJECTED,
                R7AttemptState.CANCELLED,
                R7AttemptState.FAILED,
            }
        ),
    },
    terminal=frozenset(
        {
            R7AttemptState.COMPLETED,
            R7AttemptState.REJECTED,
            R7AttemptState.CANCELLED,
            R7AttemptState.FAILED,
        }
    ),
)

RESULT_STATE_MACHINE = R7StateMachine(
    transitions={
        R7ExternalResultState.RECEIVED: frozenset(
            {
                R7ExternalResultState.QUARANTINED,
                R7ExternalResultState.REJECTED,
                R7ExternalResultState.FAILED,
            }
        ),
        R7ExternalResultState.QUARANTINED: frozenset(
            {
                R7ExternalResultState.ACCEPTED_FOR_QA,
                R7ExternalResultState.REJECTED,
                R7ExternalResultState.FAILED,
            }
        ),
    },
    terminal=frozenset(
        {
            R7ExternalResultState.ACCEPTED_FOR_QA,
            R7ExternalResultState.REJECTED,
            R7ExternalResultState.FAILED,
        }
    ),
)

CORRECTION_STATE_MACHINE = R7StateMachine(
    transitions={
        R7CorrectionState.OPEN: frozenset(
            {R7CorrectionState.ACCEPTED, R7CorrectionState.REJECTED, R7CorrectionState.CANCELLED}
        ),
        R7CorrectionState.ACCEPTED: frozenset(
            {R7CorrectionState.CONSUMED, R7CorrectionState.CANCELLED}
        ),
    },
    terminal=frozenset(
        {R7CorrectionState.REJECTED, R7CorrectionState.CONSUMED, R7CorrectionState.CANCELLED}
    ),
)

REGISTRATION_STATE_MACHINE = R7StateMachine(
    transitions={
        R7RegistrationState.PREPARED: frozenset(
            {
                R7RegistrationState.REGISTERING,
                R7RegistrationState.CANCELLED,
                R7RegistrationState.FAILED,
            }
        ),
        R7RegistrationState.REGISTERING: frozenset(
            {
                R7RegistrationState.REGISTERED,
                R7RegistrationState.FAILED,
                R7RegistrationState.CLEANUP_REQUIRED,
            }
        ),
        R7RegistrationState.CLEANUP_REQUIRED: frozenset({R7RegistrationState.FAILED}),
    },
    terminal=frozenset(
        {R7RegistrationState.REGISTERED, R7RegistrationState.CANCELLED, R7RegistrationState.FAILED}
    ),
)

COMPENSATION_STATE_MACHINE = R7StateMachine(
    transitions={
        R7CompensationState.PLANNED: frozenset(
            {R7CompensationState.EXECUTING, R7CompensationState.CANCELLED}
        ),
        R7CompensationState.EXECUTING: frozenset(
            {
                R7CompensationState.COMPLETED,
                R7CompensationState.PARTIAL,
                R7CompensationState.FAILED,
            }
        ),
    },
    terminal=frozenset(
        {
            R7CompensationState.COMPLETED,
            R7CompensationState.PARTIAL,
            R7CompensationState.FAILED,
            R7CompensationState.CANCELLED,
        }
    ),
)


MACHINES: Final[dict[R7ResourceKind, R7StateMachine[Any]]] = {
    R7ResourceKind.JOB: JOB_STATE_MACHINE,
    R7ResourceKind.HANDOFF: HANDOFF_STATE_MACHINE,
    R7ResourceKind.ATTEMPT: ATTEMPT_STATE_MACHINE,
    R7ResourceKind.EXTERNAL_RESULT: RESULT_STATE_MACHINE,
    R7ResourceKind.CORRECTION: CORRECTION_STATE_MACHINE,
    R7ResourceKind.CANDIDATE_REGISTRATION: REGISTRATION_STATE_MACHINE,
    R7ResourceKind.CLEANUP: COMPENSATION_STATE_MACHINE,
    R7ResourceKind.ROLLBACK: COMPENSATION_STATE_MACHINE,
}

RESOURCE_OPERATION: Final[dict[R7ResourceKind, R7OperationKind]] = {
    R7ResourceKind.JOB: R7OperationKind.JOB_TRANSITION,
    R7ResourceKind.HANDOFF: R7OperationKind.HANDOFF_TRANSITION,
    R7ResourceKind.ATTEMPT: R7OperationKind.ATTEMPT_TRANSITION,
    R7ResourceKind.EXTERNAL_RESULT: R7OperationKind.RESULT_TRANSITION,
    R7ResourceKind.CORRECTION: R7OperationKind.CORRECTION_TRANSITION,
    R7ResourceKind.CANDIDATE_REGISTRATION: R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
    R7ResourceKind.CLEANUP: R7OperationKind.CLEANUP_TRANSITION,
    R7ResourceKind.ROLLBACK: R7OperationKind.ROLLBACK_TRANSITION,
}

RESOURCE_MODEL: Final[dict[R7ResourceKind, Any]] = {}


class R7FoundationError(RuntimeError):
    """Base fail-closed error carrying only an allowlisted code."""

    def __init__(self, code: str) -> None:
        if not re.fullmatch(r"[a-z0-9_]{1,80}", code):
            raise ValueError("R7 error code is not sanitized")
        self.code = code
        super().__init__(code)


class R7AuthorityDenied(R7FoundationError):
    pass


class R7Conflict(R7FoundationError):
    pass


class R7InvalidTransition(R7FoundationError):
    pass


@dataclass(frozen=True)
class R7ActorPrincipal:
    actor_id: UUID
    actor_kind: R7ActorKind
    authority_kind: R7AuthorityKind
    user_id: UUID | None
    non_user_identity: str | None
    operation_kind: R7OperationKind
    user_active: bool = False
    user_is_owner: bool = False
    user_is_reviewer: bool = False


@dataclass(frozen=True)
class R7OperationRequest:
    operation_kind: R7OperationKind
    job_id: UUID
    resource_kind: R7ResourceKind
    resource_id: UUID
    expected_state: str
    target_state: str
    expected_version: int
    idempotency_key: UUID
    request_fingerprint: bytes
    authorization_reference: str
    audit_correlation_id: UUID
    failure_code: str | None = None


@dataclass(frozen=True)
class R7EvidenceWriteRequest:
    operation_kind: R7OperationKind
    job_id: UUID
    resource_id: UUID
    request_fingerprint: bytes
    authorization_reference: str
    audit_correlation_id: UUID


NON_USER_ALLOWLIST: Final[dict[tuple[R7ActorKind, str], frozenset[R7OperationKind]]] = {
    (R7ActorKind.SERVICE, "r7-orchestrator"): frozenset(
        {
            R7OperationKind.JOB_TRANSITION,
            R7OperationKind.HANDOFF_TRANSITION,
            R7OperationKind.ATTEMPT_TRANSITION,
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

OWNER_OPERATIONS: Final[frozenset[R7OperationKind]] = frozenset(
    {
        R7OperationKind.JOB_CREATE,
        R7OperationKind.JOB_TRANSITION,
        R7OperationKind.SUBJECT_RECORD,
        R7OperationKind.SOURCE_REFERENCE_RECORD,
        R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        R7OperationKind.PACKET_RECORD,
        R7OperationKind.CORRECTION_TRANSITION,
        R7OperationKind.CLEANUP_TRANSITION,
        R7OperationKind.ROLLBACK_TRANSITION,
    }
)

REVIEWER_OPERATIONS: Final[frozenset[R7OperationKind]] = frozenset(
    {R7OperationKind.REVIEWER_RECOMMENDATION_RECORD}
)

OWNER_ONLY_PRODUCT_EFFECT_OPERATIONS: Final[frozenset[str]] = frozenset(
    {"approve", "reject", "select", "mark_suitable", "publish", "unpublish"}
)


class R7AuthorityPolicy:
    """Deny-by-default exact-operation policy; grants no participant or storage credential."""

    def authorize(self, principal: R7ActorPrincipal, request: R7OperationRequest) -> None:
        if (
            principal.actor_id.int == 0
            or request.job_id.int == 0
            or request.resource_id.int == 0
            or request.audit_correlation_id.int == 0
        ):
            raise R7AuthorityDenied("audit_identity_required")
        if request.expected_version < 1:
            raise R7AuthorityDenied("expected_version_invalid")
        self._authorize_actor_operation(principal, request.operation_kind)
        if RESOURCE_OPERATION.get(request.resource_kind) != request.operation_kind:
            raise R7AuthorityDenied("resource_operation_mismatch")
        if len(request.request_fingerprint) != 32:
            raise R7AuthorityDenied("request_fingerprint_invalid")
        if not request.authorization_reference.strip():
            raise R7AuthorityDenied("authorization_reference_required")
        machine = MACHINES[request.resource_kind]
        current = self._state_member(machine, request.expected_state)
        target = self._state_member(machine, request.target_state)
        if not machine.allows(current, target):
            raise R7InvalidTransition("transition_not_allowed")
        self._authorize_transition_actor(principal, request)

    def authorize_evidence(
        self, principal: R7ActorPrincipal, request: R7EvidenceWriteRequest
    ) -> None:
        """Authorize one exact immutable-evidence write without granting a transition."""

        if (
            principal.actor_id.int == 0
            or request.job_id.int == 0
            or request.resource_id.int == 0
            or request.audit_correlation_id.int == 0
        ):
            raise R7AuthorityDenied("audit_identity_required")
        if len(request.request_fingerprint) != 32:
            raise R7AuthorityDenied("request_fingerprint_invalid")
        if not request.authorization_reference.strip():
            raise R7AuthorityDenied("authorization_reference_required")
        self._authorize_actor_operation(principal, request.operation_kind)

    @staticmethod
    def _authorize_actor_operation(
        principal: R7ActorPrincipal, operation_kind: R7OperationKind
    ) -> None:
        if principal.operation_kind != operation_kind:
            raise R7AuthorityDenied("actor_operation_mismatch")
        if principal.actor_kind == R7ActorKind.USER:
            if principal.user_id is None or principal.non_user_identity is not None:
                raise R7AuthorityDenied("user_actor_shape_invalid")
            if not principal.user_active:
                raise R7AuthorityDenied("user_inactive")
            if principal.authority_kind == R7AuthorityKind.OWNER:
                if not principal.user_is_owner or operation_kind not in OWNER_OPERATIONS:
                    raise R7AuthorityDenied("owner_operation_denied")
            elif principal.authority_kind == R7AuthorityKind.REVIEWER:
                if not principal.user_is_reviewer or operation_kind not in REVIEWER_OPERATIONS:
                    raise R7AuthorityDenied("reviewer_operation_denied")
            else:
                raise R7AuthorityDenied("user_authority_invalid")
        else:
            if principal.user_id is not None or not principal.non_user_identity:
                raise R7AuthorityDenied("non_user_actor_shape_invalid")
            allowed = NON_USER_ALLOWLIST.get(
                (principal.actor_kind, principal.non_user_identity), frozenset()
            )
            if operation_kind not in allowed:
                raise R7AuthorityDenied("non_user_operation_denied")

    @staticmethod
    def _state_member(machine: R7StateMachine[Any], value: str) -> StrEnum:
        for state in set(machine.transitions) | set(machine.terminal):
            if state.value == value:
                return cast(StrEnum, state)
        raise R7InvalidTransition("state_unknown")

    @staticmethod
    def _authorize_transition_actor(
        principal: R7ActorPrincipal, request: R7OperationRequest
    ) -> None:
        owner = principal.authority_kind == R7AuthorityKind.OWNER
        service = principal.actor_kind == R7ActorKind.SERVICE
        worker = principal.actor_kind == R7ActorKind.WORKER
        recovery = principal.actor_kind == R7ActorKind.SYSTEM_RECOVERY
        if request.resource_kind == R7ResourceKind.JOB:
            if request.target_state == R7JobState.READY and not owner:
                raise R7AuthorityDenied("job_authorization_owner_required")
            if request.target_state == R7JobState.CANCEL_REQUESTED and not (owner or recovery):
                raise R7AuthorityDenied("job_cancel_owner_required")
            if request.target_state not in {R7JobState.READY, R7JobState.CANCEL_REQUESTED} and not (
                service or recovery
            ):
                raise R7AuthorityDenied("job_execution_service_required")
        elif request.resource_kind == R7ResourceKind.HANDOFF and not (service or recovery):
            raise R7AuthorityDenied("handoff_service_required")
        elif request.resource_kind == R7ResourceKind.ATTEMPT and not (
            service or worker or recovery
        ):
            raise R7AuthorityDenied("attempt_operation_denied")
        elif request.resource_kind == R7ResourceKind.EXTERNAL_RESULT and not (worker or recovery):
            raise R7AuthorityDenied("result_worker_required")
        elif request.resource_kind == R7ResourceKind.CORRECTION:
            if request.target_state in {R7CorrectionState.ACCEPTED, R7CorrectionState.REJECTED}:
                if not owner:
                    raise R7AuthorityDenied("correction_owner_required")
            elif request.target_state == R7CorrectionState.CONSUMED and not service:
                raise R7AuthorityDenied("correction_service_required")
            elif request.target_state == R7CorrectionState.CANCELLED and not (owner or recovery):
                raise R7AuthorityDenied("correction_cancel_denied")
        elif request.resource_kind == R7ResourceKind.CANDIDATE_REGISTRATION and not (
            service or recovery
        ):
            raise R7AuthorityDenied("registration_service_required")
        elif request.resource_kind == R7ResourceKind.CLEANUP and not (owner or worker or recovery):
            raise R7AuthorityDenied("cleanup_operation_denied")
        elif request.resource_kind == R7ResourceKind.ROLLBACK and not (owner or recovery):
            raise R7AuthorityDenied("rollback_operation_denied")


def canonical_json_bytes(value: object) -> bytes:
    """Return the only canonical JSON encoding used by R7 checksums."""

    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def canonical_sha256(value: object) -> bytes:
    return hashlib.sha256(canonical_json_bytes(value)).digest()


def canonical_reference_record_checksum(
    *,
    source_identifier: str,
    source_type: str,
    source_role: str,
    author_publisher: str | None,
    accessed_on: str,
    rights_metadata: dict[str, object],
    restrictions: list[str],
    version: int,
) -> bytes:
    """Bind reference metadata independently from optional retained reference bytes."""

    normalized_identifier = source_identifier.strip()
    if source_type == "url":
        normalized_identifier = normalized_identifier.casefold()
    return canonical_sha256(
        {
            "accessed_on": accessed_on,
            "author_publisher": author_publisher.strip() if author_publisher else None,
            "reference_version": version,
            "restrictions": sorted(item.strip() for item in restrictions),
            "rights_metadata": rights_metadata,
            "source_identifier": normalized_identifier,
            "source_role": source_role,
            "source_type": source_type,
        }
    )


@dataclass(frozen=True)
class R7CreateJobCommand:
    catalogue_item_id: UUID
    authorized_owner_user_id: UUID
    idempotency_key: UUID
    manifest_version: str
    manifest_fingerprint: bytes
    authorization_reference: str
    authorization_fingerprint: bytes
    expected_item_facts_fingerprint: bytes
    attempt_ceiling: int
    request_fingerprint: bytes
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7ReplayResult:
    resource: R7MediaRecoveryJob
    replayed: bool


class R7MutableMixinProtocol(Protocol):
    id: UUID
    job_id: UUID
    state: str
    lock_version: int
    request_fingerprint: bytes
    authorization_reference: str
    last_transition_actor_id: UUID | None
    last_audit_correlation_id: UUID | None
    last_transition_idempotency_key: UUID | None
    last_transition_fingerprint: bytes | None
    last_transition_from_state: str | None
    last_transition_at: Any
    failure_code: str | None


RESOURCE_MODEL.update(
    {
        R7ResourceKind.JOB: R7MediaRecoveryJob,
        R7ResourceKind.HANDOFF: R7RenderHandoff,
        R7ResourceKind.ATTEMPT: R7RenderAttempt,
        R7ResourceKind.EXTERNAL_RESULT: R7ExternalResultReceipt,
        R7ResourceKind.CORRECTION: R7CorrectionRequest,
        R7ResourceKind.CANDIDATE_REGISTRATION: R7CandidateRegistrationOperation,
        R7ResourceKind.CLEANUP: R7CleanupEvent,
        R7ResourceKind.ROLLBACK: R7RollbackEvent,
    }
)


class R7FoundationRepository:
    def __init__(self, policy: R7AuthorityPolicy | None = None) -> None:
        self.policy = policy or R7AuthorityPolicy()

    async def principal(self, session: AsyncSession, actor: R7OperationActor) -> R7ActorPrincipal:
        user = await session.get(User, actor.user_id) if actor.user_id is not None else None
        return R7ActorPrincipal(
            actor_id=actor.id,
            actor_kind=R7ActorKind(actor.actor_kind),
            authority_kind=R7AuthorityKind(actor.authority_kind),
            user_id=actor.user_id,
            non_user_identity=actor.non_user_identity,
            operation_kind=R7OperationKind(actor.operation_kind),
            user_active=user is not None and user.status == UserStatus.ACTIVE,
            user_is_owner=user is not None and user.is_owner_admin,
            user_is_reviewer=user is not None and user.is_catalogue_reviewer,
        )

    async def create_job(
        self, session: AsyncSession, *, actor: R7OperationActor, command: R7CreateJobCommand
    ) -> R7ReplayResult:
        principal = await self.principal(session, actor)
        if (
            principal.actor_kind != R7ActorKind.USER
            or principal.authority_kind != R7AuthorityKind.OWNER
            or not principal.user_active
            or not principal.user_is_owner
            or principal.user_id != command.authorized_owner_user_id
            or principal.operation_kind != R7OperationKind.JOB_CREATE
        ):
            raise R7AuthorityDenied("job_create_owner_required")
        if any(
            len(value) != 32
            for value in (
                command.manifest_fingerprint,
                command.authorization_fingerprint,
                command.expected_item_facts_fingerprint,
                command.request_fingerprint,
            )
        ):
            raise R7Conflict("job_fingerprint_invalid")
        if not command.authorization_reference.strip():
            raise R7AuthorityDenied("authorization_reference_required")

        values = {
            "catalogue_item_id": command.catalogue_item_id,
            "authorized_owner_user_id": command.authorized_owner_user_id,
            "idempotency_key": command.idempotency_key,
            "manifest_version": command.manifest_version,
            "manifest_fingerprint": command.manifest_fingerprint,
            "authorization_reference": command.authorization_reference,
            "authorization_fingerprint": command.authorization_fingerprint,
            "expected_item_facts_fingerprint": command.expected_item_facts_fingerprint,
            "attempt_ceiling": command.attempt_ceiling,
            "request_fingerprint": command.request_fingerprint,
            "audit_correlation_id": command.audit_correlation_id,
            "created_by_actor_id": actor.id,
            "state": R7JobState.DRAFT,
            "lock_version": 1,
            "schema_version": 1,
        }
        result = await session.execute(
            insert(R7MediaRecoveryJob)
            .values(**values)
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(R7MediaRecoveryJob.id)
        )
        created_id = result.scalar_one_or_none()
        if created_id is not None:
            row = await session.get(R7MediaRecoveryJob, created_id)
            if row is None:  # pragma: no cover - guarded by RETURNING
                raise R7Conflict("job_create_lost")
            return R7ReplayResult(resource=row, replayed=False)

        row = await session.scalar(
            select(R7MediaRecoveryJob).where(
                R7MediaRecoveryJob.idempotency_key == command.idempotency_key
            )
        )
        if row is None:  # pragma: no cover - unique conflict must identify a row
            raise R7Conflict("job_replay_missing")
        exact = (
            row.catalogue_item_id == command.catalogue_item_id
            and row.authorized_owner_user_id == command.authorized_owner_user_id
            and row.manifest_version == command.manifest_version
            and row.manifest_fingerprint == command.manifest_fingerprint
            and row.authorization_reference == command.authorization_reference
            and row.authorization_fingerprint == command.authorization_fingerprint
            and row.expected_item_facts_fingerprint == command.expected_item_facts_fingerprint
            and row.attempt_ceiling == command.attempt_ceiling
            and row.request_fingerprint == command.request_fingerprint
        )
        if not exact:
            raise R7Conflict("idempotency_conflict")
        return R7ReplayResult(resource=row, replayed=True)

    async def transition(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        request: R7OperationRequest,
    ) -> tuple[R7MutableMixinProtocol, bool]:
        model = RESOURCE_MODEL[request.resource_kind]
        row = cast(
            R7MutableMixinProtocol | None,
            await session.scalar(
                select(model).where(model.id == request.resource_id).with_for_update()
            ),
        )
        if row is None:
            raise R7Conflict("resource_not_found")
        row_job_id = row.id if request.resource_kind == R7ResourceKind.JOB else row.job_id
        if (
            row_job_id != request.job_id
            or row.authorization_reference != request.authorization_reference
        ):
            raise R7AuthorityDenied("resource_authorization_mismatch")

        # Authorization always precedes replay recognition.  Knowledge of a prior
        # idempotency key must never turn a denied actor into a successful caller.
        principal = await self.principal(session, actor)
        self.policy.authorize(principal, request)

        if row.last_transition_idempotency_key == request.idempotency_key:
            if (
                row.last_transition_fingerprint == request.request_fingerprint
                and row.last_transition_from_state == request.expected_state
                and row.state == request.target_state
                and row.lock_version == request.expected_version + 1
            ):
                return row, True
            raise R7Conflict("idempotency_conflict")
        if row.state != request.expected_state or row.lock_version != request.expected_version:
            raise R7Conflict("stale_state_version")

        if request.failure_code is not None and not re.fullmatch(
            r"[a-z0-9_]{1,80}", request.failure_code
        ):
            raise R7Conflict("failure_code_invalid")

        from_state = row.state
        from_version = row.lock_version
        row.state = request.target_state
        row.lock_version += 1
        row.last_transition_actor_id = actor.id
        row.last_audit_correlation_id = request.audit_correlation_id
        row.last_transition_idempotency_key = request.idempotency_key
        row.last_transition_fingerprint = request.request_fingerprint
        row.last_transition_from_state = from_state
        row.last_transition_at = datetime.now().astimezone()
        row.failure_code = request.failure_code
        session.add(
            R7StateTransitionAudit(
                job_id=request.job_id,
                resource_kind=request.resource_kind,
                resource_id=request.resource_id,
                operation_kind=request.operation_kind,
                actor_id=actor.id,
                from_state=from_state,
                to_state=request.target_state,
                from_version=from_version,
                to_version=row.lock_version,
                idempotency_key=request.idempotency_key,
                request_fingerprint=request.request_fingerprint,
                authorization_reference=request.authorization_reference,
                audit_correlation_id=request.audit_correlation_id,
                outcome_code="transition_applied",
            )
        )
        await session.flush()
        return row, False
