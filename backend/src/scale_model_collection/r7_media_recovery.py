"""R7 controlled-media-recovery state, checksums, authority, and repository foundation.

R7B intentionally contains no provider adapter, raster handling, object-storage operation,
CatalogueMedia registration execution, or publication command.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Final, Protocol, TypeVar, cast
from urllib.parse import SplitResult, urlsplit, urlunsplit
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.models import CatalogueItem, User, UserStatus
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CorrectionRequest,
    R7ExternalResultReceipt,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7RightsDisposition,
    R7RollbackEvent,
    R7SourceReferenceVersion,
    R7StateTransitionAudit,
    R7SubjectIdentityVersion,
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


class R7PacketEvidenceMode(StrEnum):
    LICENSED_VISUAL_CONDITIONING = "licensed_visual_conditioning"
    OWNER_GUIDED_VISUAL_RECONSTRUCTION = "owner_guided_visual_reconstruction"
    RESEARCH_GROUNDED_TEXT_ONLY = "research_grounded_text_only"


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
    },
    terminal=frozenset(
        {
            R7AttemptState.CORRECTION_REQUIRED,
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
            {
                R7CompensationState.EXECUTING,
                R7CompensationState.FAILED,
                R7CompensationState.CANCELLED,
            }
        ),
        R7CompensationState.EXECUTING: frozenset(
            {
                R7CompensationState.COMPLETED,
                R7CompensationState.PARTIAL,
                R7CompensationState.FAILED,
                R7CompensationState.CANCELLED,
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
    outcome: R7TransitionOutcome | None = None


@dataclass(frozen=True)
class R7HandoffDispatchOutcome:
    """Receipt binding written exactly when a prepared handoff is dispatched."""

    provider_receipt_fingerprint: bytes


@dataclass(frozen=True)
class R7ExternalResultQuarantineOutcome:
    """Quarantine locator binding written on received -> quarantined."""

    quarantine_locator_fingerprint: bytes


@dataclass(frozen=True)
class R7AttemptCorrectionOutcome:
    """Exact correction request bound to the attempt that needs correction."""

    correction_request_id: UUID


@dataclass(frozen=True)
class R7CandidateRegistrationOutcome:
    """Exact CatalogueMedia row produced by registering one candidate."""

    catalogue_media_id: UUID


@dataclass(frozen=True)
class R7CompensationOutcome:
    """Bounded cleanup/rollback result written on a terminal edge."""

    result_fingerprint: bytes
    residual_count: int


R7TransitionOutcome = (
    R7HandoffDispatchOutcome
    | R7ExternalResultQuarantineOutcome
    | R7AttemptCorrectionOutcome
    | R7CandidateRegistrationOutcome
    | R7CompensationOutcome
)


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
            R7OperationKind.CORRECTION_TRANSITION,
            R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
        }
    ),
    (R7ActorKind.WORKER, "r7-ingress-worker"): frozenset(
        {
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
            or request.idempotency_key.int == 0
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
        self._validate_failure_shape(request)
        self._validate_outcome(request)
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
        expected_authorities: Final[dict[R7ActorKind, frozenset[R7AuthorityKind]]] = {
            R7ActorKind.USER: frozenset({R7AuthorityKind.OWNER, R7AuthorityKind.REVIEWER}),
            R7ActorKind.SERVICE: frozenset({R7AuthorityKind.BOUNDED_SERVICE}),
            R7ActorKind.WORKER: frozenset({R7AuthorityKind.BOUNDED_WORKER}),
            R7ActorKind.SYSTEM_RECOVERY: frozenset({R7AuthorityKind.SYSTEM_RECOVERY}),
        }
        if principal.authority_kind not in expected_authorities[principal.actor_kind]:
            raise R7AuthorityDenied("actor_authority_pair_invalid")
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
            if request.target_state == R7JobState.CANCEL_REQUESTED and not owner:
                raise R7AuthorityDenied("job_cancel_owner_required")
            if (
                request.target_state not in {R7JobState.READY, R7JobState.CANCEL_REQUESTED}
                and not service
            ):
                raise R7AuthorityDenied("job_execution_service_required")
        elif request.resource_kind == R7ResourceKind.HANDOFF and not service:
            raise R7AuthorityDenied("handoff_service_required")
        elif request.resource_kind == R7ResourceKind.ATTEMPT and not service:
            raise R7AuthorityDenied("attempt_service_required")
        elif request.resource_kind == R7ResourceKind.EXTERNAL_RESULT and not worker:
            raise R7AuthorityDenied("result_worker_required")
        elif request.resource_kind == R7ResourceKind.CORRECTION:
            if request.target_state in {R7CorrectionState.ACCEPTED, R7CorrectionState.REJECTED}:
                if not owner:
                    raise R7AuthorityDenied("correction_owner_required")
            elif request.target_state == R7CorrectionState.CONSUMED and not service:
                raise R7AuthorityDenied("correction_service_required")
            elif request.target_state == R7CorrectionState.CANCELLED and not owner:
                raise R7AuthorityDenied("correction_cancel_denied")
        elif request.resource_kind == R7ResourceKind.CANDIDATE_REGISTRATION and not service:
            raise R7AuthorityDenied("registration_service_required")
        elif request.resource_kind == R7ResourceKind.CLEANUP and not (owner or worker or recovery):
            raise R7AuthorityDenied("cleanup_operation_denied")
        elif request.resource_kind == R7ResourceKind.ROLLBACK and not (owner or recovery):
            raise R7AuthorityDenied("rollback_operation_denied")

    @staticmethod
    def _validate_failure_shape(request: R7OperationRequest) -> None:
        failure_targets: Final[dict[R7ResourceKind, frozenset[str]]] = {
            R7ResourceKind.JOB: frozenset({R7JobState.FAILED}),
            R7ResourceKind.HANDOFF: frozenset({R7HandoffState.TIMED_OUT, R7HandoffState.FAILED}),
            R7ResourceKind.ATTEMPT: frozenset({R7AttemptState.REJECTED, R7AttemptState.FAILED}),
            R7ResourceKind.EXTERNAL_RESULT: frozenset(
                {R7ExternalResultState.REJECTED, R7ExternalResultState.FAILED}
            ),
            R7ResourceKind.CORRECTION: frozenset(),
            R7ResourceKind.CANDIDATE_REGISTRATION: frozenset(
                {R7RegistrationState.FAILED, R7RegistrationState.CLEANUP_REQUIRED}
            ),
            R7ResourceKind.CLEANUP: frozenset(
                {R7CompensationState.PARTIAL, R7CompensationState.FAILED}
            ),
            R7ResourceKind.ROLLBACK: frozenset(
                {R7CompensationState.PARTIAL, R7CompensationState.FAILED}
            ),
        }
        requires_failure = request.target_state in failure_targets[request.resource_kind]
        if requires_failure != (request.failure_code is not None):
            raise R7Conflict("failure_code_shape_invalid")
        if request.failure_code is not None and not re.fullmatch(
            r"[a-z0-9_]{1,80}", request.failure_code
        ):
            raise R7Conflict("failure_code_invalid")

    @staticmethod
    def _validate_outcome(request: R7OperationRequest) -> None:
        expected_type: type[object] | None = None
        if (
            request.resource_kind == R7ResourceKind.HANDOFF
            and request.expected_state == R7HandoffState.PREPARED
            and request.target_state == R7HandoffState.DISPATCHED
        ):
            expected_type = R7HandoffDispatchOutcome
        elif (
            request.resource_kind == R7ResourceKind.EXTERNAL_RESULT
            and request.expected_state == R7ExternalResultState.RECEIVED
            and request.target_state == R7ExternalResultState.QUARANTINED
        ):
            expected_type = R7ExternalResultQuarantineOutcome
        elif (
            request.resource_kind == R7ResourceKind.ATTEMPT
            and request.expected_state == R7AttemptState.QA_PENDING
            and request.target_state == R7AttemptState.CORRECTION_REQUIRED
        ):
            expected_type = R7AttemptCorrectionOutcome
        elif (
            request.resource_kind == R7ResourceKind.CANDIDATE_REGISTRATION
            and request.expected_state == R7RegistrationState.REGISTERING
            and request.target_state == R7RegistrationState.REGISTERED
        ):
            expected_type = R7CandidateRegistrationOutcome
        elif (
            request.resource_kind in {R7ResourceKind.CLEANUP, R7ResourceKind.ROLLBACK}
            and request.target_state
            in {
                R7CompensationState.COMPLETED,
                R7CompensationState.PARTIAL,
                R7CompensationState.FAILED,
            }
            and (
                request.expected_state == R7CompensationState.EXECUTING
                or (
                    request.expected_state == R7CompensationState.PLANNED
                    and request.target_state == R7CompensationState.FAILED
                )
            )
        ):
            expected_type = R7CompensationOutcome

        if expected_type is None:
            if request.outcome is not None:
                raise R7Conflict("transition_outcome_not_allowed")
            return
        if not isinstance(request.outcome, expected_type):
            raise R7Conflict("transition_outcome_required")

        outcome = request.outcome
        if (
            isinstance(
                outcome,
                (R7HandoffDispatchOutcome, R7ExternalResultQuarantineOutcome),
            )
            and len(
                outcome.provider_receipt_fingerprint
                if isinstance(outcome, R7HandoffDispatchOutcome)
                else outcome.quarantine_locator_fingerprint
            )
            != 32
        ):
            raise R7Conflict("transition_outcome_fingerprint_invalid")
        if (
            isinstance(outcome, R7AttemptCorrectionOutcome)
            and outcome.correction_request_id.int == 0
        ):
            raise R7Conflict("transition_outcome_identity_invalid")
        if (
            isinstance(outcome, R7CandidateRegistrationOutcome)
            and outcome.catalogue_media_id.int == 0
        ):
            raise R7Conflict("transition_outcome_identity_invalid")
        if isinstance(outcome, R7CompensationOutcome):
            if len(outcome.result_fingerprint) != 32 or outcome.residual_count < 0:
                raise R7Conflict("transition_outcome_shape_invalid")
            if (
                request.target_state == R7CompensationState.COMPLETED
                and outcome.residual_count != 0
            ):
                raise R7Conflict("transition_outcome_shape_invalid")
            if request.target_state == R7CompensationState.PARTIAL and outcome.residual_count == 0:
                raise R7Conflict("transition_outcome_shape_invalid")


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


def canonical_packet_reference_set_fingerprint(
    rows: list[tuple[int, UUID, bytes, UUID, bytes]],
) -> bytes:
    """Hash the exact ordered reference/rights membership of one packet.

    PostgreSQL mirrors this byte layout with int4send/uuid_send.  A packet is
    sealable only with a contiguous 1-based ordinal sequence.
    """

    ordered = sorted(rows, key=lambda row: row[0])
    if not ordered or [row[0] for row in ordered] != list(range(1, len(ordered) + 1)):
        raise R7Conflict("packet_reference_ordinals_invalid")
    digest = hashlib.sha256()
    for ordinal, source_id, source_checksum, rights_id, rights_fingerprint in ordered:
        if (
            source_id.int == 0
            or rights_id.int == 0
            or len(source_checksum) != 32
            or len(rights_fingerprint) != 32
        ):
            raise R7Conflict("packet_reference_identity_invalid")
        digest.update(ordinal.to_bytes(4, "big", signed=True))
        digest.update(source_id.bytes)
        digest.update(source_checksum)
        digest.update(rights_id.bytes)
        digest.update(rights_fingerprint)
    return digest.digest()


R7_PACKET_EVIDENCE_MODE_VERSION: Final = 1
R7_FACTUAL_DOSSIER_SCHEMA_VERSION: Final = 1
R7_OWNER_REFERENCE_ATTESTATION_VERSION: Final = 1
R7_OWNER_GUIDED_HANDOFF_CAPABILITY: Final = "interactive_file_v1"
_DOSSIER_KEYS: Final = frozenset(
    {
        "catalogue_item_facts_fingerprint",
        "declaration",
        "packet_checksum",
        "packet_id",
        "required_facts",
        "schema_version",
        "subject_identity_fingerprint",
        "subject_identity_version_id",
        "target_granularity",
        "target_view",
    }
)
_DOSSIER_FACT_KEYS: Final = (
    "canonical_name",
    "colour",
    "manufacturer",
    "model_number",
    "scale",
)
_ATTESTATION_KEYS: Final = frozenset(
    {
        "catalogue_item_facts_fingerprint",
        "declarations",
        "factual_dossier_fingerprint",
        "owner_user_id",
        "packet_id",
        "reference_count",
        "scarce_evidence_basis",
        "schema_version",
        "subject_identity_version_id",
        "uncertainty_summary",
    }
)
_ATTESTATION_DECLARATIONS: Final = frozenset(
    {
        "legal_clearance_not_claimed",
        "oma_does_not_retain_redistribute_or_publish_reference_pixels",
        "output_must_be_new_rendering_not_source_reproduction",
        "owner_accepts_external_reference_responsibility",
    }
)
_DOSSIER_VIEWS: Final = frozenset(
    {"front", "front_three_quarter", "rear", "rear_three_quarter", "side"}
)
_DOSSIER_GRANULARITIES: Final = frozenset({"exact_modification", "base_vehicle", "vehicle_family"})
_PLACEHOLDER_FACTS: Final = frozenset({"inferred", "null", "tbd", "unknown"})


def _bounded_evidence_text(value: object, *, maximum: int = 300) -> str:
    if not isinstance(value, str):
        raise R7Conflict("packet_evidence_invalid")
    normalized = " ".join(value.split())
    if (
        not normalized
        or len(normalized) > maximum
        or normalized.casefold() in _PLACEHOLDER_FACTS
        or any(ord(character) < 32 or ord(character) == 127 for character in normalized)
    ):
        raise R7Conflict("packet_evidence_invalid")
    return normalized


def _evidence_text_bytes(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return len(encoded).to_bytes(4, "big", signed=True) + encoded


def _evidence_uuid(value: object) -> UUID:
    try:
        parsed = UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise R7Conflict("packet_evidence_invalid") from exc
    if parsed.int == 0:
        raise R7Conflict("packet_evidence_invalid")
    return parsed


def _evidence_digest(value: object) -> bytes:
    if not isinstance(value, str) or len(value) != 64:
        raise R7Conflict("packet_evidence_invalid")
    try:
        digest = bytes.fromhex(value)
    except ValueError as exc:
        raise R7Conflict("packet_evidence_invalid") from exc
    if len(digest) != 32:
        raise R7Conflict("packet_evidence_invalid")
    return digest


def canonical_factual_dossier_fingerprint(dossier: object) -> bytes:
    """Validate and fingerprint the bounded v1 facts required by nonvisual packet modes."""

    if not isinstance(dossier, dict) or set(dossier) != _DOSSIER_KEYS:
        raise R7Conflict("packet_dossier_invalid")
    if dossier.get("schema_version") != R7_FACTUAL_DOSSIER_SCHEMA_VERSION:
        raise R7Conflict("packet_dossier_invalid")
    packet_id = _evidence_uuid(dossier.get("packet_id"))
    subject_id = _evidence_uuid(dossier.get("subject_identity_version_id"))
    item_fingerprint = _evidence_digest(dossier.get("catalogue_item_facts_fingerprint"))
    subject_fingerprint = _evidence_digest(dossier.get("subject_identity_fingerprint"))
    packet_checksum = _evidence_digest(dossier.get("packet_checksum"))
    granularity = _bounded_evidence_text(dossier.get("target_granularity"), maximum=32)
    view = _bounded_evidence_text(dossier.get("target_view"), maximum=32)
    if granularity not in _DOSSIER_GRANULARITIES or view not in _DOSSIER_VIEWS:
        raise R7Conflict("packet_dossier_invalid")
    if dossier.get("declaration") != "no_third_party_reference_pixels_supplied":
        raise R7Conflict("packet_dossier_invalid")
    facts = dossier.get("required_facts")
    if not isinstance(facts, dict) or set(facts) != set(_DOSSIER_FACT_KEYS):
        raise R7Conflict("packet_dossier_invalid")
    normalized_facts = tuple(
        _bounded_evidence_text(facts.get(key), maximum=300) for key in _DOSSIER_FACT_KEYS
    )
    digest = hashlib.sha256()
    digest.update(b"r7-factual-dossier\x00")
    digest.update(R7_FACTUAL_DOSSIER_SCHEMA_VERSION.to_bytes(4, "big", signed=True))
    digest.update(packet_id.bytes)
    digest.update(subject_id.bytes)
    digest.update(item_fingerprint)
    digest.update(subject_fingerprint)
    digest.update(packet_checksum)
    digest.update(_evidence_text_bytes(granularity))
    digest.update(_evidence_text_bytes(view))
    for value in normalized_facts:
        digest.update(_evidence_text_bytes(value))
    return digest.digest()


def canonical_owner_reference_attestation_fingerprint(attestation: object) -> bytes:
    """Validate the Owner-only manual external-reference attestation and bind it exactly."""

    if not isinstance(attestation, dict) or set(attestation) != _ATTESTATION_KEYS:
        raise R7Conflict("packet_attestation_invalid")
    if attestation.get("schema_version") != R7_OWNER_REFERENCE_ATTESTATION_VERSION:
        raise R7Conflict("packet_attestation_invalid")
    packet_id = _evidence_uuid(attestation.get("packet_id"))
    subject_id = _evidence_uuid(attestation.get("subject_identity_version_id"))
    owner_id = _evidence_uuid(attestation.get("owner_user_id"))
    item_fingerprint = _evidence_digest(attestation.get("catalogue_item_facts_fingerprint"))
    dossier_fingerprint = _evidence_digest(attestation.get("factual_dossier_fingerprint"))
    reference_count = attestation.get("reference_count")
    if isinstance(reference_count, bool) or not isinstance(reference_count, int):
        raise R7Conflict("packet_attestation_invalid")
    if reference_count not in {1, 2}:
        raise R7Conflict("packet_attestation_invalid")
    evidence_basis = _bounded_evidence_text(attestation.get("scarce_evidence_basis"), maximum=48)
    if evidence_basis not in {"prototype_photographs", "scale_model_photograph", "mixed"}:
        raise R7Conflict("packet_attestation_invalid")
    uncertainty = _bounded_evidence_text(attestation.get("uncertainty_summary"), maximum=500)
    declarations = attestation.get("declarations")
    if (
        not isinstance(declarations, list)
        or len(declarations) != len(_ATTESTATION_DECLARATIONS)
        or set(declarations) != _ATTESTATION_DECLARATIONS
        or any(not isinstance(value, str) for value in declarations)
    ):
        raise R7Conflict("packet_attestation_invalid")
    digest = hashlib.sha256()
    digest.update(b"r7-owner-reference-attestation\x00")
    digest.update(R7_OWNER_REFERENCE_ATTESTATION_VERSION.to_bytes(4, "big", signed=True))
    digest.update(packet_id.bytes)
    digest.update(subject_id.bytes)
    digest.update(owner_id.bytes)
    digest.update(item_fingerprint)
    digest.update(dossier_fingerprint)
    digest.update(reference_count.to_bytes(4, "big", signed=True))
    digest.update(_evidence_text_bytes(evidence_basis))
    digest.update(_evidence_text_bytes(uncertainty))
    for value in sorted(_ATTESTATION_DECLARATIONS):
        digest.update(_evidence_text_bytes(value))
    return digest.digest()


def canonical_packet_evidence_fingerprint(
    *,
    evidence_mode: str,
    evidence_mode_version: int,
    platform_reference_pixels_supplied: bool,
    owner_external_reference_use_declared: bool,
    factual_dossier_fingerprint: bytes | None,
    owner_reference_attestation_fingerprint: bytes | None,
    membership_rows: list[tuple[int, UUID, bytes, UUID, bytes]],
) -> bytes:
    """Compute the mode-aware packet evidence fingerprint without weakening visual v1."""

    if evidence_mode_version != R7_PACKET_EVIDENCE_MODE_VERSION:
        raise R7Conflict("packet_evidence_mode_invalid")
    if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
        if (
            not platform_reference_pixels_supplied
            or owner_external_reference_use_declared
            or factual_dossier_fingerprint is not None
            or owner_reference_attestation_fingerprint is not None
        ):
            raise R7Conflict("packet_evidence_shape_invalid")
        return canonical_packet_reference_set_fingerprint(membership_rows)
    if membership_rows or platform_reference_pixels_supplied or factual_dossier_fingerprint is None:
        raise R7Conflict("packet_evidence_shape_invalid")
    digest = hashlib.sha256()
    digest.update(b"r7-packet-evidence\x00")
    digest.update(evidence_mode.encode("ascii"))
    digest.update(b"\x00")
    digest.update(evidence_mode_version.to_bytes(4, "big", signed=True))
    digest.update(factual_dossier_fingerprint)
    if evidence_mode == R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY:
        if (
            owner_external_reference_use_declared
            or owner_reference_attestation_fingerprint is not None
        ):
            raise R7Conflict("packet_evidence_shape_invalid")
        return digest.digest()
    if evidence_mode == R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION:
        if (
            not owner_external_reference_use_declared
            or owner_reference_attestation_fingerprint is None
        ):
            raise R7Conflict("packet_evidence_shape_invalid")
        digest.update(owner_reference_attestation_fingerprint)
        digest.update(R7_OWNER_GUIDED_HANDOFF_CAPABILITY.encode("ascii"))
        return digest.digest()
    raise R7Conflict("packet_evidence_mode_invalid")


def validate_packet_evidence_binding(
    *,
    packet: R7GenerationPacket,
    subject_id: UUID,
    subject_identity_fingerprint: bytes,
    subject_facts: dict[str, object],
    expected_item_facts_fingerprint: bytes,
    authorized_owner_user_id: UUID,
) -> None:
    """Bind nonvisual dossier/attestation evidence to the exact immutable packet graph."""

    if packet.evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
        return
    dossier = packet.factual_dossier_json
    if (
        packet.factual_dossier_schema_version != R7_FACTUAL_DOSSIER_SCHEMA_VERSION
        or dossier is None
        or packet.factual_dossier_fingerprint is None
        or canonical_factual_dossier_fingerprint(dossier) != packet.factual_dossier_fingerprint
    ):
        raise R7Conflict("packet_dossier_invalid")
    instructions = packet.packet_json.get("rendering_instructions")
    required_facts = dossier.get("required_facts")
    if (
        dossier.get("packet_id") != str(packet.id)
        or dossier.get("packet_checksum") != packet.packet_checksum.hex()
        or dossier.get("subject_identity_version_id") != str(subject_id)
        or dossier.get("subject_identity_fingerprint") != subject_identity_fingerprint.hex()
        or dossier.get("catalogue_item_facts_fingerprint") != expected_item_facts_fingerprint.hex()
        or dossier.get("target_granularity") != packet.packet_json.get("prototype_granularity")
        or not isinstance(instructions, dict)
        or dossier.get("target_view") != instructions.get("view")
        or not isinstance(required_facts, dict)
        or any(required_facts.get(key) != subject_facts.get(key) for key in _DOSSIER_FACT_KEYS)
    ):
        raise R7Conflict("packet_dossier_binding_invalid")
    if packet.evidence_mode == R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY:
        return
    attestation = packet.owner_reference_attestation_json
    if (
        packet.evidence_mode != R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION
        or packet.owner_reference_attestation_version != R7_OWNER_REFERENCE_ATTESTATION_VERSION
        or attestation is None
        or packet.owner_reference_attestation_fingerprint is None
        or canonical_owner_reference_attestation_fingerprint(attestation)
        != packet.owner_reference_attestation_fingerprint
        or attestation.get("packet_id") != str(packet.id)
        or attestation.get("subject_identity_version_id") != str(subject_id)
        or attestation.get("owner_user_id") != str(authorized_owner_user_id)
        or attestation.get("catalogue_item_facts_fingerprint")
        != expected_item_facts_fingerprint.hex()
        or attestation.get("factual_dossier_fingerprint")
        != packet.factual_dossier_fingerprint.hex()
    ):
        raise R7Conflict("packet_attestation_binding_invalid")


_URL_CONTROL_OR_SPACE = re.compile(r"[\x00-\x20\x7f]")
_PERCENT_TRIPLET = re.compile(r"%[0-9A-Fa-f]{2}")


def _canonical_percent_encoding(value: str) -> str:
    """Preserve escaped bytes while normalizing only percent-triplet hex case."""

    index = 0
    parts: list[str] = []
    while index < len(value):
        if value[index] != "%":
            parts.append(value[index])
            index += 1
            continue
        triplet = value[index : index + 3]
        if not _PERCENT_TRIPLET.fullmatch(triplet):
            raise R7Conflict("source_url_percent_encoding_invalid")
        parts.append("%" + triplet[1:].upper())
        index += 3
    return "".join(parts)


def canonical_source_url(source_identifier: str) -> str:
    """Canonicalize an HTTP(S) evidence URL without changing path/query meaning.

    The contract uses Python's built-in IDNA codec for DNS names, lowercases only
    scheme and host, removes the scheme's default port, preserves path/query case,
    and uppercases percent-triplet hex without decoding it.  Userinfo, fragments,
    control/space characters and backslashes are rejected as ambiguous evidence.
    """

    candidate = source_identifier.strip()
    if (
        not candidate
        or _URL_CONTROL_OR_SPACE.search(candidate)
        or "\\" in candidate
        or "#" in candidate
    ):
        raise R7Conflict("source_url_invalid")
    try:
        parsed = urlsplit(candidate)
        port = parsed.port
        hostname = parsed.hostname
    except (UnicodeError, ValueError) as exc:
        raise R7Conflict("source_url_invalid") from exc
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.netloc or hostname is None:
        raise R7Conflict("source_url_invalid")
    if parsed.username is not None or parsed.password is not None:
        raise R7Conflict("source_url_userinfo_forbidden")

    try:
        canonical_host = hostname.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise R7Conflict("source_url_idna_invalid") from exc
    if not canonical_host or canonical_host.startswith(".") or canonical_host.endswith("."):
        raise R7Conflict("source_url_host_invalid")
    if ":" in canonical_host:
        try:
            ipaddress.IPv6Address(canonical_host)
        except ValueError as exc:
            raise R7Conflict("source_url_host_invalid") from exc
        canonical_host = f"[{canonical_host}]"
    else:
        labels = canonical_host.split(".")
        if len(canonical_host) > 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
        ):
            raise R7Conflict("source_url_host_invalid")
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = canonical_host if port is None or default_port else f"{canonical_host}:{port}"
    path = _canonical_percent_encoding(parsed.path or "/")
    query = _canonical_percent_encoding(parsed.query)
    return urlunsplit(SplitResult(scheme, netloc, path, query, ""))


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
        normalized_identifier = canonical_source_url(normalized_identifier)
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


@dataclass(frozen=True)
class R7ConsumeCorrectionCommand:
    job_id: UUID
    correction_request_id: UUID
    expected_version: int
    idempotency_key: UUID
    request_fingerprint: bytes
    authorization_reference: str
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7CorrectionConsumptionResult:
    correction: R7CorrectionRequest
    next_attempt: R7RenderAttempt
    receipt: R7StateTransitionAudit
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


@dataclass(frozen=True)
class R7TransitionResult:
    """Current resource plus the immutable receipt for one exact transition."""

    resource: R7MutableMixinProtocol
    receipt: R7StateTransitionAudit
    replayed: bool

    def __iter__(self) -> Iterator[object]:
        """Retain the original two-value unpacking contract during R7B closeout."""

        yield self.resource
        yield self.replayed


def parent_phase_allows_transition(
    *,
    parent_state: str,
    resource_kind: R7ResourceKind,
    target_state: str,
    principal: R7ActorPrincipal,
) -> bool:
    """Mirror the PostgreSQL fail-closed parent-phase allowlist for mutable children."""

    if resource_kind == R7ResourceKind.JOB:
        return True
    if resource_kind in {R7ResourceKind.CLEANUP, R7ResourceKind.ROLLBACK}:
        return parent_state in {
            R7JobState.CANCEL_REQUESTED,
            R7JobState.CANCELLED,
            R7JobState.COMPLETED,
            R7JobState.FAILED,
        }
    if resource_kind == R7ResourceKind.CORRECTION:
        if (
            principal.actor_kind == R7ActorKind.USER
            and principal.authority_kind == R7AuthorityKind.OWNER
            and target_state
            in {
                R7CorrectionState.ACCEPTED,
                R7CorrectionState.REJECTED,
                R7CorrectionState.CANCELLED,
            }
        ):
            return parent_state in {R7JobState.RUNNING, R7JobState.PAUSED}
        return parent_state == R7JobState.RUNNING
    return parent_state == R7JobState.RUNNING


def _outcome_fingerprint_value(outcome: R7TransitionOutcome | None) -> object:
    if outcome is None:
        return None
    if isinstance(outcome, R7HandoffDispatchOutcome):
        return {"provider_receipt_fingerprint": outcome.provider_receipt_fingerprint.hex()}
    if isinstance(outcome, R7ExternalResultQuarantineOutcome):
        return {"quarantine_locator_fingerprint": outcome.quarantine_locator_fingerprint.hex()}
    if isinstance(outcome, R7AttemptCorrectionOutcome):
        return {"correction_request_id": str(outcome.correction_request_id)}
    if isinstance(outcome, R7CandidateRegistrationOutcome):
        return {"catalogue_media_id": str(outcome.catalogue_media_id)}
    return {
        "residual_count": outcome.residual_count,
        "result_fingerprint": outcome.result_fingerprint.hex(),
    }


def transition_request_fingerprint(request: R7OperationRequest) -> bytes:
    """Bind replay identity to both the caller request and typed edge outcome."""

    return canonical_sha256(
        {
            "audit_correlation_id": str(request.audit_correlation_id),
            "authorization_reference": request.authorization_reference,
            "base_request_fingerprint": request.request_fingerprint.hex(),
            "expected_state": request.expected_state,
            "expected_version": request.expected_version,
            "failure_code": request.failure_code,
            "idempotency_key": str(request.idempotency_key),
            "job_id": str(request.job_id),
            "operation_kind": request.operation_kind,
            "outcome": _outcome_fingerprint_value(request.outcome),
            "resource_id": str(request.resource_id),
            "resource_kind": request.resource_kind,
            "target_state": request.target_state,
            "version": 1,
        }
    )


def _apply_transition_outcome(
    row: R7MutableMixinProtocol, outcome: R7TransitionOutcome | None
) -> None:
    if isinstance(outcome, R7HandoffDispatchOutcome):
        cast(
            R7RenderHandoff, row
        ).provider_receipt_fingerprint = outcome.provider_receipt_fingerprint
    elif isinstance(outcome, R7ExternalResultQuarantineOutcome):
        cast(
            R7ExternalResultReceipt, row
        ).quarantine_locator_fingerprint = outcome.quarantine_locator_fingerprint
    elif isinstance(outcome, R7AttemptCorrectionOutcome):
        cast(R7RenderAttempt, row).correction_request_id = outcome.correction_request_id
    elif isinstance(outcome, R7CandidateRegistrationOutcome):
        cast(R7CandidateRegistrationOperation, row).catalogue_media_id = outcome.catalogue_media_id
    elif isinstance(outcome, R7CompensationOutcome):
        compensation = cast(R7CleanupEvent | R7RollbackEvent, row)
        compensation.result_fingerprint = outcome.result_fingerprint
        compensation.residual_count = outcome.residual_count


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
        if (
            actor.id.int == 0
            or actor.audit_correlation_id.int == 0
            or (actor.user_id is not None and actor.user_id.int == 0)
        ):
            raise R7AuthorityDenied("audit_identity_required")
        user = (
            await session.scalar(
                select(User)
                .where(User.id == actor.user_id)
                .execution_options(populate_existing=True)
            )
            if actor.user_id is not None
            else None
        )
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
        if (
            actor.id.int == 0
            or command.catalogue_item_id.int == 0
            or command.authorized_owner_user_id.int == 0
            or command.idempotency_key.int == 0
            or command.audit_correlation_id.int == 0
        ):
            raise R7Conflict("job_identity_invalid")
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
            select(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.idempotency_key == command.idempotency_key)
            .execution_options(populate_existing=True)
        )
        if row is None:  # pragma: no cover - unique conflict must identify a row
            raise R7Conflict("job_replay_missing")
        exact = (
            row.catalogue_item_id == command.catalogue_item_id
            and row.authorized_owner_user_id == command.authorized_owner_user_id
            and row.created_by_actor_id == actor.id
            and row.manifest_version == command.manifest_version
            and row.manifest_fingerprint == command.manifest_fingerprint
            and row.authorization_reference == command.authorization_reference
            and row.authorization_fingerprint == command.authorization_fingerprint
            and row.expected_item_facts_fingerprint == command.expected_item_facts_fingerprint
            and row.attempt_ceiling == command.attempt_ceiling
            and row.request_fingerprint == command.request_fingerprint
            and row.audit_correlation_id == command.audit_correlation_id
        )
        if not exact:
            raise R7Conflict("idempotency_conflict")
        return R7ReplayResult(resource=row, replayed=True)

    async def seal_generation_packet(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        job_id: UUID,
        packet_id: UUID,
        audit_correlation_id: UUID,
    ) -> R7GenerationPacket:
        """Seal one fully assembled packet against its canonical membership."""

        if job_id.int == 0 or packet_id.int == 0 or audit_correlation_id.int == 0:
            raise R7Conflict("packet_seal_identity_invalid")
        principal = await self.principal(session, actor)
        self.policy._authorize_actor_operation(principal, R7OperationKind.PACKET_RECORD)
        if principal.authority_kind != R7AuthorityKind.OWNER or principal.user_id is None:
            raise R7AuthorityDenied("packet_seal_owner_required")

        job = await session.scalar(
            select(R7MediaRecoveryJob)
            .where(
                R7MediaRecoveryJob.id == job_id,
                R7MediaRecoveryJob.authorized_owner_user_id == principal.user_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if job is None:
            raise R7AuthorityDenied("resource_scope_denied")
        item = await session.get(CatalogueItem, job.catalogue_item_id, with_for_update=True)
        if (
            item is None
            or item.merged_into_id is not None
            or item.editorial_state == "deleted"
            or item_facts_fingerprint(item) != job.expected_item_facts_fingerprint
        ):
            raise R7Conflict("packet_item_facts_stale")
        packet = await session.scalar(
            select(R7GenerationPacket)
            .where(
                R7GenerationPacket.id == packet_id,
                R7GenerationPacket.job_id == job.id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if packet is None:
            raise R7AuthorityDenied("resource_scope_denied")
        subject = await session.scalar(
            select(R7SubjectIdentityVersion)
            .where(
                R7SubjectIdentityVersion.id == packet.subject_identity_version_id,
                R7SubjectIdentityVersion.job_id == job.id,
                R7SubjectIdentityVersion.catalogue_item_id == job.catalogue_item_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if subject is None:
            raise R7Conflict("packet_dossier_binding_invalid")
        if await session.scalar(
            select(R7SubjectIdentityVersion.id).where(
                R7SubjectIdentityVersion.supersedes_id == subject.id
            )
        ):
            raise R7Conflict("packet_subject_not_current")
        membership_rows = list(
            (
                await session.execute(
                    select(
                        R7GenerationPacketReference.ordinal,
                        R7GenerationPacketReference.source_reference_version_id,
                        R7SourceReferenceVersion.reference_record_checksum,
                        R7GenerationPacketReference.rights_disposition_id,
                        R7RightsDisposition.disposition_fingerprint,
                    )
                    .join(
                        R7SourceReferenceVersion,
                        R7SourceReferenceVersion.id
                        == R7GenerationPacketReference.source_reference_version_id,
                    )
                    .join(
                        R7RightsDisposition,
                        R7RightsDisposition.id == R7GenerationPacketReference.rights_disposition_id,
                    )
                    .where(R7GenerationPacketReference.packet_id == packet.id)
                    .order_by(R7GenerationPacketReference.ordinal)
                )
            ).tuples()
        )
        validate_packet_evidence_binding(
            packet=packet,
            subject_id=subject.id,
            subject_identity_fingerprint=subject.identity_fingerprint,
            subject_facts=subject.identity_json,
            expected_item_facts_fingerprint=job.expected_item_facts_fingerprint,
            authorized_owner_user_id=job.authorized_owner_user_id,
        )
        fingerprint = canonical_packet_evidence_fingerprint(
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            platform_reference_pixels_supplied=packet.platform_reference_pixels_supplied,
            owner_external_reference_use_declared=packet.owner_external_reference_use_declared,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
            owner_reference_attestation_fingerprint=(
                packet.owner_reference_attestation_fingerprint
            ),
            membership_rows=membership_rows,
        )
        if packet.assembly_state == "sealed":
            if (
                packet.reference_set_fingerprint != fingerprint
                or packet.sealed_by_actor_id != actor.id
                or packet.seal_audit_correlation_id != audit_correlation_id
            ):
                raise R7Conflict("packet_seal_conflict")
            return packet
        if packet.assembly_state != "assembling":
            raise R7Conflict("packet_assembly_state_invalid")
        packet.reference_set_fingerprint = fingerprint
        packet.assembly_state = "sealed"
        packet.sealed_at = datetime.now().astimezone()
        packet.sealed_by_actor_id = actor.id
        packet.seal_audit_correlation_id = audit_correlation_id
        await session.flush([packet])
        await session.refresh(packet)
        return packet

    async def transition(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        request: R7OperationRequest,
    ) -> R7TransitionResult:
        # Actor/operation validity and a fresh role read precede every resource,
        # child, or replay lookup so denial is not an existence oracle.
        principal = await self.principal(session, actor)
        self.policy.authorize(principal, request)
        model = RESOURCE_MODEL[request.resource_kind]
        parent_scope = [R7MediaRecoveryJob.id == request.job_id]
        if principal.authority_kind == R7AuthorityKind.OWNER:
            parent_scope.append(R7MediaRecoveryJob.authorized_owner_user_id == principal.user_id)
        else:
            parent_scope.append(
                R7MediaRecoveryJob.authorization_reference == request.authorization_reference
            )
        parent_job = await session.scalar(
            select(R7MediaRecoveryJob)
            .where(*parent_scope)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if parent_job is None:
            raise R7AuthorityDenied("resource_scope_denied")
        row: R7MutableMixinProtocol | None
        if request.resource_kind == R7ResourceKind.JOB:
            if request.resource_id != parent_job.id:
                raise R7AuthorityDenied("resource_scope_denied")
            row = cast(R7MutableMixinProtocol, parent_job)
        else:
            row = cast(
                R7MutableMixinProtocol | None,
                await session.scalar(
                    select(model)
                    .where(
                        model.id == request.resource_id,
                        model.job_id == parent_job.id,
                    )
                    .with_for_update()
                    .execution_options(populate_existing=True)
                ),
            )
            if row is None:
                raise R7AuthorityDenied("resource_scope_denied")

        effective_fingerprint = transition_request_fingerprint(request)
        receipt = await session.scalar(
            select(R7StateTransitionAudit).where(
                R7StateTransitionAudit.idempotency_key == request.idempotency_key
            )
        )
        if receipt is not None:
            exact = (
                receipt.job_id == request.job_id
                and receipt.resource_kind == request.resource_kind
                and receipt.resource_id == request.resource_id
                and receipt.operation_kind == request.operation_kind
                and receipt.actor_id == actor.id
                and receipt.from_state == request.expected_state
                and receipt.to_state == request.target_state
                and receipt.from_version == request.expected_version
                and receipt.to_version == request.expected_version + 1
                and receipt.request_fingerprint == effective_fingerprint
                and receipt.authorization_reference == request.authorization_reference
                and receipt.audit_correlation_id == request.audit_correlation_id
                and receipt.outcome_code == "transition_applied"
            )
            if exact:
                return R7TransitionResult(row, receipt, True)
            raise R7Conflict("idempotency_conflict")
        if not parent_phase_allows_transition(
            parent_state=parent_job.state,
            resource_kind=request.resource_kind,
            target_state=request.target_state,
            principal=principal,
        ):
            raise R7Conflict("parent_job_phase_denied")
        if (
            row.authorization_reference != request.authorization_reference
            or parent_job.authorization_reference != request.authorization_reference
        ):
            raise R7AuthorityDenied("resource_authorization_mismatch")
        if row.state != request.expected_state or row.lock_version != request.expected_version:
            raise R7Conflict("stale_state_version")

        from_state = row.state
        _apply_transition_outcome(row, request.outcome)
        row.state = request.target_state
        row.lock_version += 1
        row.last_transition_actor_id = actor.id
        row.last_audit_correlation_id = request.audit_correlation_id
        row.last_transition_idempotency_key = request.idempotency_key
        row.last_transition_fingerprint = effective_fingerprint
        row.last_transition_from_state = from_state
        row.last_transition_at = datetime.now().astimezone()
        row.failure_code = request.failure_code
        await session.flush()
        receipt = await session.scalar(
            select(R7StateTransitionAudit).where(
                R7StateTransitionAudit.idempotency_key == request.idempotency_key
            )
        )
        if receipt is None:
            raise R7Conflict("transition_audit_missing")
        return R7TransitionResult(row, receipt, False)

    async def consume_correction_and_create_attempt(
        self,
        session: AsyncSession,
        *,
        correction_actor: R7OperationActor,
        attempt_actor: R7OperationActor,
        command: R7ConsumeCorrectionCommand,
    ) -> R7CorrectionConsumptionResult:
        """Consume one accepted correction and create its sole successor attempt atomically."""

        transition = R7OperationRequest(
            operation_kind=R7OperationKind.CORRECTION_TRANSITION,
            job_id=command.job_id,
            resource_kind=R7ResourceKind.CORRECTION,
            resource_id=command.correction_request_id,
            expected_state=R7CorrectionState.ACCEPTED,
            target_state=R7CorrectionState.CONSUMED,
            expected_version=command.expected_version,
            idempotency_key=command.idempotency_key,
            request_fingerprint=command.request_fingerprint,
            authorization_reference=command.authorization_reference,
            audit_correlation_id=command.audit_correlation_id,
        )
        # Authority is current and operation-specific before a historical receipt,
        # resource existence, or current parent phase can be disclosed.
        correction_principal = await self.principal(session, correction_actor)
        self.policy.authorize(correction_principal, transition)
        attempt_principal = await self.principal(session, attempt_actor)
        self.policy._authorize_actor_operation(
            attempt_principal, R7OperationKind.ATTEMPT_TRANSITION
        )
        if (
            attempt_principal.actor_kind != R7ActorKind.SERVICE
            or attempt_principal.non_user_identity != "r7-orchestrator"
        ):
            raise R7AuthorityDenied("attempt_creation_service_required")

        # An immutable receipt is read only to recover the authoritative scope for
        # an historical retry.  Authorization above deliberately precedes this
        # lookup, and no receipt data is returned until every command fact matches.
        receipt = await session.scalar(
            select(R7StateTransitionAudit).where(
                R7StateTransitionAudit.idempotency_key == command.idempotency_key
            )
        )
        locked_job_id = receipt.job_id if receipt is not None else command.job_id

        # Compound lock order: parent, correction aggregate, failed attempt,
        # packet, and the sole successor (if one already exists).
        job = await session.scalar(
            select(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == locked_job_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if job is None:
            raise R7Conflict("correction_lineage_missing")
        # Re-read after the parent lock.  A concurrent exact command on this job
        # may have committed while this transaction was waiting.
        receipt = await session.scalar(
            select(R7StateTransitionAudit)
            .where(R7StateTransitionAudit.idempotency_key == command.idempotency_key)
            .execution_options(populate_existing=True)
        )
        if receipt is not None and (
            receipt.job_id != job.id or receipt.resource_kind != R7ResourceKind.CORRECTION
        ):
            raise R7Conflict("idempotency_conflict")
        locked_correction_id = (
            receipt.resource_id if receipt is not None else command.correction_request_id
        )
        correction = await session.scalar(
            select(R7CorrectionRequest)
            .where(R7CorrectionRequest.id == locked_correction_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if correction is None:
            raise R7Conflict("correction_lineage_missing")
        failed_attempt = await session.scalar(
            select(R7RenderAttempt)
            .where(R7RenderAttempt.id == correction.failed_attempt_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if failed_attempt is None:  # pragma: no cover - protected by the foreign key
            raise R7Conflict("correction_lineage_missing")
        packet = await session.scalar(
            select(R7GenerationPacket)
            .where(R7GenerationPacket.id == failed_attempt.generation_packet_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if packet is None:  # pragma: no cover - protected by foreign key and delete fence
            raise R7Conflict("correction_lineage_missing")
        existing_attempt = await session.scalar(
            select(R7RenderAttempt)
            .where(
                R7RenderAttempt.correction_request_id == correction.id,
                R7RenderAttempt.id != correction.failed_attempt_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            correction.job_id != job.id
            or failed_attempt.job_id != job.id
            or packet.job_id != job.id
        ):
            raise R7Conflict("correction_lineage_missing")
        if receipt is None and (
            correction.job_id != command.job_id
            or correction.id != command.correction_request_id
            or correction.authorization_reference != command.authorization_reference
            or failed_attempt.authorization_reference != command.authorization_reference
            or job.authorization_reference != command.authorization_reference
        ):
            raise R7AuthorityDenied("resource_authorization_mismatch")

        next_ordinal = failed_attempt.ordinal + 1
        if (
            failed_attempt.state != R7AttemptState.CORRECTION_REQUIRED
            or failed_attempt.correction_request_id != correction.id
            or next_ordinal > correction.next_attempt_ceiling
            or next_ordinal > job.attempt_ceiling
            or correction.next_attempt_ceiling > job.attempt_ceiling
            or failed_attempt.attempt_ceiling > job.attempt_ceiling
            or failed_attempt.packet_checksum != packet.packet_checksum
        ):
            raise R7Conflict("correction_retry_boundary_invalid")
        attempt_fingerprint = canonical_sha256(
            {
                "authorization_reference": command.authorization_reference,
                "attempt_actor_id": str(attempt_actor.id),
                "attempt_ceiling": correction.next_attempt_ceiling,
                "audit_correlation_id": str(command.audit_correlation_id),
                "base_request_fingerprint": command.request_fingerprint.hex(),
                "correction_actor_id": str(correction_actor.id),
                "correction_request_id": str(correction.id),
                "correction_version": command.expected_version,
                "failed_attempt_id": str(failed_attempt.id),
                "generation_packet_id": str(packet.id),
                "idempotency_key": str(command.idempotency_key),
                "job_id": str(command.job_id),
                "job_attempt_ceiling": job.attempt_ceiling,
                "ordinal": next_ordinal,
                "packet_checksum": packet.packet_checksum.hex(),
                "version": 1,
            }
        )
        effective_transition_fingerprint = transition_request_fingerprint(transition)
        if (
            receipt is not None
            or correction.state == R7CorrectionState.CONSUMED
            or existing_attempt is not None
        ):
            exact = (
                receipt is not None
                and existing_attempt is not None
                and correction.state == R7CorrectionState.CONSUMED
                and job.id == command.job_id
                and correction.id == command.correction_request_id
                and correction.authorization_reference == command.authorization_reference
                and failed_attempt.authorization_reference == command.authorization_reference
                and job.authorization_reference == command.authorization_reference
                and correction.last_transition_actor_id == correction_actor.id
                and correction.last_audit_correlation_id == command.audit_correlation_id
                and correction.last_transition_idempotency_key == command.idempotency_key
                and correction.last_transition_fingerprint == effective_transition_fingerprint
                and correction.last_transition_from_state == R7CorrectionState.ACCEPTED
                and receipt.job_id == command.job_id
                and receipt.resource_kind == R7ResourceKind.CORRECTION
                and receipt.resource_id == correction.id
                and receipt.operation_kind == R7OperationKind.CORRECTION_TRANSITION
                and receipt.actor_id == correction_actor.id
                and receipt.from_state == R7CorrectionState.ACCEPTED
                and receipt.to_state == R7CorrectionState.CONSUMED
                and receipt.from_version == command.expected_version
                and receipt.to_version == command.expected_version + 1
                and receipt.request_fingerprint == effective_transition_fingerprint
                and receipt.authorization_reference == command.authorization_reference
                and receipt.audit_correlation_id == command.audit_correlation_id
                and receipt.outcome_code == "transition_applied"
                and existing_attempt.job_id == command.job_id
                and existing_attempt.generation_packet_id == packet.id
                and existing_attempt.correction_request_id == correction.id
                and existing_attempt.idempotency_key == command.idempotency_key
                and existing_attempt.ordinal == next_ordinal
                and existing_attempt.attempt_ceiling == correction.next_attempt_ceiling
                and existing_attempt.packet_checksum == packet.packet_checksum
                and existing_attempt.request_fingerprint == attempt_fingerprint
                and existing_attempt.authorization_reference == command.authorization_reference
                and existing_attempt.created_by_actor_id == attempt_actor.id
                and existing_attempt.audit_correlation_id == command.audit_correlation_id
            )
            if not exact:
                raise R7Conflict("idempotency_conflict")
            if existing_attempt is None or receipt is None:  # pragma: no cover - exact narrows both
                raise R7Conflict("idempotency_conflict")
            return R7CorrectionConsumptionResult(
                correction,
                existing_attempt,
                receipt,
                True,
            )
        if job.state != R7JobState.RUNNING:
            raise R7Conflict("job_not_active")
        if correction.state != R7CorrectionState.ACCEPTED or existing_attempt is not None:
            raise R7Conflict("stale_state_version")

        transition_result = await self.transition(
            session,
            actor=correction_actor,
            request=transition,
        )
        if transition_result.replayed:  # pragma: no cover - consumed replay returns above
            raise R7Conflict("correction_replay_inconsistent")
        correction = cast(R7CorrectionRequest, transition_result.resource)
        next_attempt = R7RenderAttempt(
            job_id=command.job_id,
            generation_packet_id=packet.id,
            correction_request_id=correction.id,
            idempotency_key=command.idempotency_key,
            ordinal=next_ordinal,
            attempt_ceiling=correction.next_attempt_ceiling,
            packet_checksum=packet.packet_checksum,
            state=R7AttemptState.PREPARED,
            request_fingerprint=attempt_fingerprint,
            authorization_reference=command.authorization_reference,
            created_by_actor_id=attempt_actor.id,
            audit_correlation_id=command.audit_correlation_id,
        )
        session.add(next_attempt)
        await session.flush([next_attempt])
        return R7CorrectionConsumptionResult(
            correction,
            next_attempt,
            transition_result.receipt,
            False,
        )
