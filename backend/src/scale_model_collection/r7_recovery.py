"""Deterministic manifests and durable exact-target recovery for R7.

This module is an internal operator/worker boundary.  It deliberately exposes no participant HTTP
route, provider adapter, moderation command, selection, suitability, or publication operation.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from importlib.metadata import version as package_version
from typing import Final, cast
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.auth import AuthenticatedContext
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import (
    DERIVATIVE_MEDIA_TYPE,
    DERIVATIVE_QUALITY,
    DERIVATIVE_SPECS,
    ImageRejected,
    process_image,
)
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    JobStatus,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.r7_candidate_registration import (
    r7_qa_set_fingerprint,
    r7_rights_set_fingerprint,
)
from scale_model_collection.r7_media_recovery import (
    R7CompensationOutcome,
    R7CompensationState,
    R7FoundationRepository,
    R7OperationKind,
    R7OperationRequest,
    R7ResourceKind,
    canonical_json_bytes,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7CompensationTarget,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7OwnerRecoveryGrant,
    R7RightsDisposition,
    R7RollbackEvent,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7EligibilityError,
    inspect_raster_bytes,
    validate_r7_packet_eligibility,
)
from scale_model_collection.storage import (
    ObjectStorage,
    StorageAtomicDeleteUnsupported,
    StorageNotFound,
    StorageVersionMismatch,
)

R7G_MANIFEST_VERSION: Final = "r7g-manifest-v1"
R7G_DRY_RUN_PLAN_VERSION: Final = "r7g-dry-run-plan-v1"
R7G_PROCESSOR_COMPATIBILITY_VERSION: Final = "r7g-media-processor-v1"
R7G_DEFAULT_SUBJECT_LIMIT: Final = 10
R7G_HARD_SUBJECT_LIMIT: Final = 25
R7G_ATTEMPT_CEILING: Final = 3
R7G_TIMEOUT_POLICY: Final = "bounded-15m-v1"
R7G_OPERATION_TIMEOUT: Final = timedelta(minutes=15)
R7G_OWNER_GRANT_TTL: Final = timedelta(minutes=10)
R7G_EXTENDED_ATTEMPT_ALLOWANCE: Final = 1
R7G_RECOVERY_INTENT: Final = "exact-recorded-objects-v1"
R7G_CLEANUP_JOB_KIND: Final = "r7_exact_cleanup"
R7G_ROLLBACK_JOB_KIND: Final = "r7_exact_rollback"

_R7G_NAMESPACE: Final = UUID("ff8e1c52-0fa7-5ae2-87ca-38fd6433df08")

_MANIFEST_FIELDS: Final = frozenset(
    {
        "version",
        "idempotency_key",
        "owner_user_id",
        "owner_authorization_reference",
        "extended_batch_authorization_reference",
        "attempt_ceiling",
        "timeout_policy",
        "recovery_intent",
        "subjects",
    }
)
_SUBJECT_FIELDS: Final = frozenset(
    {
        "subject_key",
        "catalogue_item_id",
        "job_id",
        "subject_identity_version_id",
        "candidate_registration_id",
        "expected_item_facts_fingerprint",
        "expected_packet_fingerprint",
        "expected_rights_fingerprint",
        "expected_qa_fingerprint",
        "expected_result_fingerprint",
        "operation_kind",
        "committed_boundary",
    }
)
_OPERATION_KINDS: Final = frozenset(
    {"cleanup_rejected_candidate", "rollback_uncommitted_registration"}
)
_COMMITTED_BOUNDARIES: Final = frozenset({"none", "database", "storage", "database_and_storage"})
_PLANNED_STAGES: Final = frozenset({"would_create", "would_resume", "would_block", "would_clean"})
_REASON_CODE = re.compile(r"^[a-z0-9_]{1,80}$")


class R7RecoveryError(RuntimeError):
    """Sanitized fail-closed error for internal R7G operations."""

    def __init__(self, code: str) -> None:
        if not _REASON_CODE.fullmatch(code):
            raise ValueError("R7G error code is not sanitized")
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class R7RecoverySubject:
    subject_key: str
    catalogue_item_id: UUID
    job_id: UUID
    subject_identity_version_id: UUID
    candidate_registration_id: UUID
    expected_item_facts_fingerprint: bytes
    expected_packet_fingerprint: bytes
    expected_rights_fingerprint: bytes
    expected_qa_fingerprint: bytes
    expected_result_fingerprint: bytes
    operation_kind: str
    committed_boundary: str


@dataclass(frozen=True)
class R7RecoveryManifest:
    version: str
    idempotency_key: UUID
    owner_user_id: UUID
    owner_authorization_reference: str
    extended_batch_authorization_reference: str | None
    attempt_ceiling: int
    timeout_policy: str
    recovery_intent: str
    subjects: tuple[R7RecoverySubject, ...]


@dataclass(frozen=True)
class R7DryRunSubjectEvaluation:
    subject: R7RecoverySubject
    planned_stage: str
    reason_code: str
    target_count: int
    residual_count: int


@dataclass(frozen=True)
class R7DryRunSubjectPlan:
    subject_key: str
    catalogue_item_id: str
    job_id: str
    subject_identity_version_id: str
    candidate_registration_id: str
    item_facts_fingerprint: str
    packet_fingerprint: str
    rights_fingerprint: str
    qa_fingerprint: str
    result_fingerprint: str
    operation_kind: str
    committed_boundary: str
    planned_stage: str
    reason_code: str
    target_count: int
    residual_count: int


@dataclass(frozen=True)
class R7DryRunPlan:
    version: str
    manifest_version: str
    manifest_fingerprint: str
    operation_kind: str
    aggregate_status: str
    subject_count: int
    would_create: int
    would_resume: int
    would_block: int
    would_clean: int
    residual_count: int
    subjects: tuple[R7DryRunSubjectPlan, ...]
    mutation_authorization: None = None


@dataclass(frozen=True)
class R7ExactTargetIdentity:
    operation_id: UUID
    registration_id: UUID
    catalogue_media_id: UUID | None
    ordinal: int
    target_kind: str
    protected_object_reference: str
    expected_checksum: bytes
    expected_byte_size: int
    expected_media_type: str


def _uuid(value: object, code: str) -> UUID:
    try:
        result = UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise R7RecoveryError(code) from exc
    if result.int == 0:
        raise R7RecoveryError(code)
    return result


def _digest(value: object, code: str) -> bytes:
    if not isinstance(value, str) or len(value) != 64 or value != value.lower():
        raise R7RecoveryError(code)
    try:
        result = bytes.fromhex(value)
    except ValueError as exc:
        raise R7RecoveryError(code) from exc
    if len(result) != 32:
        raise R7RecoveryError(code)
    return result


def _bounded_text(value: object, *, code: str, maximum: int = 200) -> str:
    if not isinstance(value, str):
        raise R7RecoveryError(code)
    normalized = " ".join(unicodedata.normalize("NFC", value).split())
    if not normalized or len(normalized) > maximum:
        raise R7RecoveryError(code)
    if any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in normalized):
        raise R7RecoveryError(code)
    return normalized


def _subject_key(value: object) -> str:
    return _bounded_text(value, code="manifest_subject_key_invalid", maximum=500).casefold()


def _parse_subject(value: object) -> R7RecoverySubject:
    if not isinstance(value, dict) or frozenset(value) != _SUBJECT_FIELDS:
        raise R7RecoveryError("manifest_subject_fields_invalid")
    payload = cast(dict[str, object], value)
    operation_kind = payload["operation_kind"]
    boundary = payload["committed_boundary"]
    if operation_kind not in _OPERATION_KINDS:
        raise R7RecoveryError("manifest_operation_invalid")
    if boundary not in _COMMITTED_BOUNDARIES:
        raise R7RecoveryError("manifest_boundary_invalid")
    if operation_kind == "cleanup_rejected_candidate" and boundary != "database_and_storage":
        raise R7RecoveryError("manifest_boundary_invalid")
    return R7RecoverySubject(
        subject_key=_subject_key(payload["subject_key"]),
        catalogue_item_id=_uuid(payload["catalogue_item_id"], "manifest_subject_identity_invalid"),
        job_id=_uuid(payload["job_id"], "manifest_subject_identity_invalid"),
        subject_identity_version_id=_uuid(
            payload["subject_identity_version_id"], "manifest_subject_identity_invalid"
        ),
        candidate_registration_id=_uuid(
            payload["candidate_registration_id"], "manifest_subject_identity_invalid"
        ),
        expected_item_facts_fingerprint=_digest(
            payload["expected_item_facts_fingerprint"], "manifest_fingerprint_invalid"
        ),
        expected_packet_fingerprint=_digest(
            payload["expected_packet_fingerprint"], "manifest_fingerprint_invalid"
        ),
        expected_rights_fingerprint=_digest(
            payload["expected_rights_fingerprint"], "manifest_fingerprint_invalid"
        ),
        expected_qa_fingerprint=_digest(
            payload["expected_qa_fingerprint"], "manifest_fingerprint_invalid"
        ),
        expected_result_fingerprint=_digest(
            payload["expected_result_fingerprint"], "manifest_fingerprint_invalid"
        ),
        operation_kind=operation_kind,
        committed_boundary=boundary,
    )


def parse_recovery_manifest(value: object) -> R7RecoveryManifest:
    """Parse the sole strict R7G manifest format without creating authority or effects."""

    if not isinstance(value, dict) or frozenset(value) != _MANIFEST_FIELDS:
        raise R7RecoveryError("manifest_fields_invalid")
    payload = cast(dict[str, object], value)
    if payload["version"] != R7G_MANIFEST_VERSION:
        raise R7RecoveryError("manifest_version_unsupported")
    raw_subjects = payload["subjects"]
    if not isinstance(raw_subjects, list) or not raw_subjects:
        raise R7RecoveryError("manifest_subjects_invalid")
    if len(raw_subjects) > R7G_HARD_SUBJECT_LIMIT:
        raise R7RecoveryError("manifest_subject_limit_exceeded")
    extended_reference = payload["extended_batch_authorization_reference"]
    if extended_reference is not None:
        extended_reference = _bounded_text(
            extended_reference,
            code="extended_batch_authorization_invalid",
        )
    if len(raw_subjects) > R7G_DEFAULT_SUBJECT_LIMIT and extended_reference is None:
        raise R7RecoveryError("extended_batch_authorization_required")
    attempt_ceiling = payload["attempt_ceiling"]
    if isinstance(attempt_ceiling, bool) or attempt_ceiling != R7G_ATTEMPT_CEILING:
        raise R7RecoveryError("manifest_attempt_ceiling_invalid")
    if payload["timeout_policy"] != R7G_TIMEOUT_POLICY:
        raise R7RecoveryError("manifest_timeout_policy_invalid")
    if payload["recovery_intent"] != R7G_RECOVERY_INTENT:
        raise R7RecoveryError("manifest_recovery_intent_invalid")

    subjects = tuple(
        sorted(
            (_parse_subject(subject) for subject in raw_subjects),
            key=lambda subject: (subject.subject_key, subject.catalogue_item_id.bytes),
        )
    )
    identities: set[tuple[UUID, UUID]] = set()
    subject_identities: set[tuple[str, UUID]] = set()
    operation_kinds: set[str] = set()
    for subject in subjects:
        registration_identity = (subject.job_id, subject.candidate_registration_id)
        semantic_identity = (subject.subject_key, subject.catalogue_item_id)
        if registration_identity in identities or semantic_identity in subject_identities:
            raise R7RecoveryError("manifest_subject_duplicate")
        identities.add(registration_identity)
        subject_identities.add(semantic_identity)
        operation_kinds.add(subject.operation_kind)
    if len(operation_kinds) != 1:
        raise R7RecoveryError("manifest_operation_mixed")
    return R7RecoveryManifest(
        version=R7G_MANIFEST_VERSION,
        idempotency_key=_uuid(payload["idempotency_key"], "manifest_idempotency_invalid"),
        owner_user_id=_uuid(payload["owner_user_id"], "manifest_owner_invalid"),
        owner_authorization_reference=_bounded_text(
            payload["owner_authorization_reference"],
            code="manifest_authorization_invalid",
        ),
        extended_batch_authorization_reference=extended_reference,
        attempt_ceiling=R7G_ATTEMPT_CEILING,
        timeout_policy=R7G_TIMEOUT_POLICY,
        recovery_intent=R7G_RECOVERY_INTENT,
        subjects=subjects,
    )


def _subject_payload(subject: R7RecoverySubject) -> dict[str, object]:
    return {
        "candidate_registration_id": str(subject.candidate_registration_id),
        "catalogue_item_id": str(subject.catalogue_item_id),
        "committed_boundary": subject.committed_boundary,
        "expected_item_facts_fingerprint": subject.expected_item_facts_fingerprint.hex(),
        "expected_packet_fingerprint": subject.expected_packet_fingerprint.hex(),
        "expected_qa_fingerprint": subject.expected_qa_fingerprint.hex(),
        "expected_result_fingerprint": subject.expected_result_fingerprint.hex(),
        "expected_rights_fingerprint": subject.expected_rights_fingerprint.hex(),
        "job_id": str(subject.job_id),
        "operation_kind": subject.operation_kind,
        "subject_identity_version_id": str(subject.subject_identity_version_id),
        "subject_key": subject.subject_key,
    }


def _manifest_payload(manifest: R7RecoveryManifest) -> dict[str, object]:
    return {
        "attempt_ceiling": manifest.attempt_ceiling,
        "extended_batch_authorization_reference": manifest.extended_batch_authorization_reference,
        "idempotency_key": str(manifest.idempotency_key),
        "owner_authorization_reference": manifest.owner_authorization_reference,
        "owner_user_id": str(manifest.owner_user_id),
        "recovery_intent": manifest.recovery_intent,
        "subjects": [_subject_payload(subject) for subject in manifest.subjects],
        "timeout_policy": manifest.timeout_policy,
        "version": manifest.version,
    }


def canonical_manifest_bytes(manifest: R7RecoveryManifest) -> bytes:
    return canonical_json_bytes(_manifest_payload(manifest))


def manifest_fingerprint(manifest: R7RecoveryManifest) -> bytes:
    return canonical_sha256(_manifest_payload(manifest))


def assert_manifest_replay_exact(existing: R7RecoveryManifest, replay: R7RecoveryManifest) -> None:
    if existing.idempotency_key != replay.idempotency_key or manifest_fingerprint(
        existing
    ) != manifest_fingerprint(replay):
        raise R7RecoveryError("manifest_idempotency_conflict")


def build_dry_run_plan(
    manifest: R7RecoveryManifest,
    evaluations: tuple[R7DryRunSubjectEvaluation, ...],
) -> R7DryRunPlan:
    if tuple(evaluation.subject for evaluation in evaluations) != manifest.subjects:
        raise R7RecoveryError("dry_run_subject_mismatch")
    if any(
        evaluation.planned_stage not in _PLANNED_STAGES
        or not _REASON_CODE.fullmatch(evaluation.reason_code)
        or evaluation.target_count < 0
        or evaluation.residual_count < 0
        or evaluation.residual_count > evaluation.target_count
        for evaluation in evaluations
    ):
        raise R7RecoveryError("dry_run_evaluation_invalid")
    counts = {
        stage: sum(evaluation.planned_stage == stage for evaluation in evaluations)
        for stage in _PLANNED_STAGES
    }
    blocked = counts["would_block"] > 0
    residuals = sum(evaluation.residual_count for evaluation in evaluations)
    aggregate_status = "blocked" if blocked else "partial" if residuals else "ready"
    operation_kind = manifest.subjects[0].operation_kind
    return R7DryRunPlan(
        version=R7G_DRY_RUN_PLAN_VERSION,
        manifest_version=manifest.version,
        manifest_fingerprint=manifest_fingerprint(manifest).hex(),
        operation_kind=operation_kind,
        aggregate_status=aggregate_status,
        subject_count=len(manifest.subjects),
        would_create=counts["would_create"],
        would_resume=counts["would_resume"],
        would_block=counts["would_block"],
        would_clean=counts["would_clean"],
        residual_count=residuals,
        subjects=tuple(
            R7DryRunSubjectPlan(
                subject_key=evaluation.subject.subject_key,
                catalogue_item_id=str(evaluation.subject.catalogue_item_id),
                job_id=str(evaluation.subject.job_id),
                subject_identity_version_id=str(evaluation.subject.subject_identity_version_id),
                candidate_registration_id=str(evaluation.subject.candidate_registration_id),
                item_facts_fingerprint=evaluation.subject.expected_item_facts_fingerprint.hex(),
                packet_fingerprint=evaluation.subject.expected_packet_fingerprint.hex(),
                rights_fingerprint=evaluation.subject.expected_rights_fingerprint.hex(),
                qa_fingerprint=evaluation.subject.expected_qa_fingerprint.hex(),
                result_fingerprint=evaluation.subject.expected_result_fingerprint.hex(),
                operation_kind=evaluation.subject.operation_kind,
                committed_boundary=evaluation.subject.committed_boundary,
                planned_stage=evaluation.planned_stage,
                reason_code=evaluation.reason_code,
                target_count=evaluation.target_count,
                residual_count=evaluation.residual_count,
            )
            for evaluation in evaluations
        ),
    )


def _dry_run_plan_payload(plan: R7DryRunPlan) -> dict[str, object]:
    return {
        "aggregate_status": plan.aggregate_status,
        "manifest_fingerprint": plan.manifest_fingerprint,
        "manifest_version": plan.manifest_version,
        "mutation_authorization": None,
        "operation_kind": plan.operation_kind,
        "residual_count": plan.residual_count,
        "subject_count": plan.subject_count,
        "subjects": [
            {field: getattr(subject, field) for field in R7DryRunSubjectPlan.__dataclass_fields__}
            for subject in plan.subjects
        ],
        "version": plan.version,
        "would_block": plan.would_block,
        "would_clean": plan.would_clean,
        "would_create": plan.would_create,
        "would_resume": plan.would_resume,
    }


def canonical_dry_run_plan_bytes(plan: R7DryRunPlan) -> bytes:
    return canonical_json_bytes(_dry_run_plan_payload(plan))


def processor_compatibility_fingerprint(*, processor_version: str | None = None) -> bytes:
    """Bind recovery to the deterministic processor/settings implementation, not image bytes."""

    explicit_version = processor_version or R7G_PROCESSOR_COMPATIBILITY_VERSION
    try:
        pillow_version = package_version("pillow")
    except Exception:  # pragma: no cover - Pillow is a required runtime dependency
        pillow_version = "unavailable"
    return canonical_sha256(
        {
            "derivative_media_type": DERIVATIVE_MEDIA_TYPE,
            "derivative_quality": DERIVATIVE_QUALITY,
            "derivative_specs": {
                key: list(value) for key, value in sorted(DERIVATIVE_SPECS.items())
            },
            "pillow_version": pillow_version,
            "processor_version": explicit_version,
            "version": 1,
        }
    )


def _delimited_sha256(*parts: object) -> bytes:
    return hashlib.sha256(
        "\x1f".join("" if value is None else str(value) for value in parts).encode()
    ).digest()


def subject_facts_fingerprint(subject: R7RecoverySubject) -> bytes:
    return _delimited_sha256(
        "r7g1-subject-v1",
        subject.subject_key,
        subject.catalogue_item_id,
        subject.job_id,
        subject.subject_identity_version_id,
        subject.candidate_registration_id,
        subject.expected_item_facts_fingerprint.hex(),
        subject.expected_packet_fingerprint.hex(),
        subject.expected_rights_fingerprint.hex(),
        subject.expected_qa_fingerprint.hex(),
        subject.expected_result_fingerprint.hex(),
        subject.operation_kind,
        subject.committed_boundary,
    )


def exact_target_fingerprint(target: R7ExactTargetIdentity) -> bytes:
    if (
        target.operation_id.int == 0
        or target.registration_id.int == 0
        or (target.catalogue_media_id is not None and target.catalogue_media_id.int == 0)
        or not 1 <= target.ordinal <= 500
        or len(target.expected_checksum) != 32
        or target.expected_byte_size <= 0
    ):
        raise R7RecoveryError("target_identity_invalid")
    reference = target.protected_object_reference
    if (
        not reference
        or len(reference) > 500
        or reference.startswith("/")
        or reference.endswith("/")
        or "*" in reference
        or "//" in reference
        or any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in reference)
    ):
        raise R7RecoveryError("target_reference_invalid")
    if target.target_kind not in {
        "temporary_result",
        "catalogue_quarantine",
        "catalogue_original",
        "catalogue_derivative",
    }:
        raise R7RecoveryError("target_kind_invalid")
    if target.expected_media_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise R7RecoveryError("target_media_type_invalid")
    return _delimited_sha256(
        "r7g1-target-v1",
        target.operation_id,
        target.registration_id,
        target.catalogue_media_id,
        target.ordinal,
        target.target_kind,
        reference,
        target.expected_checksum.hex(),
        target.expected_byte_size,
        target.expected_media_type,
    )


@dataclass(frozen=True)
class _PlannedTarget:
    identity: R7ExactTargetIdentity
    ownership_fingerprint: bytes


@dataclass(frozen=True)
class _SubjectAssessment:
    evaluation: R7DryRunSubjectEvaluation
    targets: tuple[_PlannedTarget, ...]


@dataclass(frozen=True)
class R7AuthorizedEvent:
    event_id: UUID
    authorization_id: UUID
    background_job_id: UUID
    event_kind: str
    state: str
    replayed: bool


@dataclass(frozen=True)
class R7IssuedOwnerGrant:
    grant_id: UUID
    action: str
    expires_at: datetime
    audit_correlation_id: UUID
    subject_count: int
    replayed: bool


@dataclass(frozen=True)
class R7ExecutionResult:
    event_id: UUID
    event_kind: str
    state: str
    residual_count: int
    target_outcomes: tuple[str, ...]
    result_fingerprint: bytes | None


@dataclass(frozen=True)
class R7SchemaRollbackPreflight:
    registration_v2_rows: int
    attribution_v2_rows: int
    active_compensation_events: int
    retained_r7_media_rows: int
    safe_below_0075: bool
    reason_codes: tuple[str, ...]


def _stable_uuid(label: str) -> UUID:
    return uuid5(_R7G_NAMESPACE, label)


def _target_manifest_fingerprint(targets: tuple[_PlannedTarget, ...]) -> bytes:
    value = "|".join(
        f"{target.identity.ordinal}:{target.ownership_fingerprint.hex()}:"
        f"{exact_target_fingerprint(target.identity).hex()}"
        for target in targets
    )
    return hashlib.sha256(value.encode()).digest()


def _rebind_targets(
    targets: tuple[_PlannedTarget, ...], *, event_id: UUID
) -> tuple[_PlannedTarget, ...]:
    """Bind copied durable targets to the newly authorized compensation event."""

    return tuple(
        _PlannedTarget(
            replace(target.identity, operation_id=event_id),
            target.ownership_fingerprint,
        )
        for target in targets
    )


def _planned_target_from_row(target: R7CompensationTarget, *, event_id: UUID) -> _PlannedTarget:
    identity = R7ExactTargetIdentity(
        operation_id=event_id,
        registration_id=target.candidate_registration_id,
        catalogue_media_id=target.catalogue_media_id,
        ordinal=target.ordinal,
        target_kind=target.target_kind,
        protected_object_reference=target.protected_object_reference,
        expected_checksum=target.expected_checksum,
        expected_byte_size=target.expected_byte_size,
        expected_media_type=target.expected_media_type,
    )
    if exact_target_fingerprint(identity) != target.target_fingerprint:
        raise R7RecoveryError("durable_target_fingerprint_invalid")
    return _PlannedTarget(identity, target.ownership_fingerprint)


def _result_fingerprint(
    *,
    event_id: UUID,
    event_kind: str,
    target_manifest_fingerprint: bytes,
    targets: tuple[R7CompensationTarget, ...],
    actor_id: UUID,
) -> bytes:
    return canonical_sha256(
        {
            "actor_id": str(actor_id),
            "event_id": str(event_id),
            "event_kind": event_kind,
            "target_manifest_fingerprint": target_manifest_fingerprint.hex(),
            "targets": [
                {
                    "ordinal": target.ordinal,
                    "outcome_code": target.outcome_code,
                    "state": target.state,
                    "target_fingerprint": target.target_fingerprint.hex(),
                }
                for target in targets
            ],
            "version": 1,
        }
    )


def _normalize_existing_subject_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split()).casefold()


def _event_identity(manifest: R7RecoveryManifest, subject: R7RecoverySubject) -> UUID:
    return _stable_uuid(
        f"event:{manifest.idempotency_key}:{subject.operation_kind}:"
        f"{subject.candidate_registration_id}"
    )


def _background_identity(event_id: UUID) -> UUID:
    return _stable_uuid(f"background:{event_id}")


def _authorization_identity(event_id: UUID, kind: str, idempotency_key: UUID) -> UUID:
    return _stable_uuid(f"authorization:{event_id}:{kind}:{idempotency_key}")


def _grant_identity(
    manifest: R7RecoveryManifest,
    *,
    action: str,
    prior_event_map: dict[UUID, UUID],
    issuance_nonce: UUID,
) -> UUID:
    prior = ",".join(f"{key}:{prior_event_map[key]}" for key in sorted(prior_event_map))
    return _stable_uuid(
        f"owner-grant:{manifest.owner_user_id}:{manifest.idempotency_key}:{action}:"
        f"{prior}:{issuance_nonce}"
    )


def _successor_event_identity(
    manifest: R7RecoveryManifest,
    *,
    action: str,
    registration_id: UUID,
    prior_event_id: UUID,
) -> UUID:
    """Keep operation identity stable across replacement consent grants."""

    return _stable_uuid(
        f"successor:{manifest.idempotency_key}:{registration_id}:{prior_event_id}:{action}"
    )


async def _database_result_reference(
    session: AsyncSession,
    *,
    grant_id: UUID,
    result_identity_map: dict[str, object],
) -> bytes:
    value = await session.scalar(
        text(
            "SELECT r7_owner_grant_result_reference(:grant_id, CAST(:result_identity_map AS jsonb))"
        ),
        {
            "grant_id": grant_id,
            "result_identity_map": json.dumps(result_identity_map, sort_keys=True),
        },
    )
    if not isinstance(value, bytes) or len(value) != 32:
        raise R7RecoveryError("owner_grant_invalid")
    return value


async def _database_result_fingerprint(
    session: AsyncSession,
    *,
    grant_id: UUID,
    result_identity_map: dict[str, object],
) -> bytes:
    value = await session.scalar(
        text(
            "SELECT r7_owner_grant_result_fingerprint("
            ":grant_id, CAST(:result_identity_map AS jsonb))"
        ),
        {
            "grant_id": grant_id,
            "result_identity_map": json.dumps(result_identity_map, sort_keys=True),
        },
    )
    if not isinstance(value, bytes) or len(value) != 32:
        raise R7RecoveryError("owner_grant_invalid")
    return value


async def _database_background_payload_fingerprint(
    session: AsyncSession,
    payload: dict[str, object],
) -> bytes:
    value = await session.scalar(
        text(
            "SELECT r7_background_authority_payload_fingerprint(CAST(:authority_payload AS jsonb))"
        ),
        {"authority_payload": json.dumps(payload, sort_keys=True)},
    )
    if not isinstance(value, bytes) or len(value) != 32:
        raise R7RecoveryError("owner_grant_invalid")
    return value


def _background_authority_payload(
    *,
    action: str,
    authorization_id: UUID,
    background_job_id: UUID,
    event_id: UUID,
    event_kind: str,
    grant_id: UUID,
    manifest_fingerprint: bytes,
    registration_id: UUID,
    result_reference: bytes,
) -> dict[str, object]:
    return {
        "action": action,
        "authorization_id": str(authorization_id),
        "background_job_id": str(background_job_id),
        "event_id": str(event_id),
        "event_kind": event_kind,
        "grant_id": str(grant_id),
        "manifest_fingerprint": manifest_fingerprint.hex(),
        "registration_id": str(registration_id),
        "result_reference": result_reference.hex(),
        "version": 1,
    }


async def _result_identity_contract(
    session: AsyncSession,
    *,
    action: str,
    grant_id: UUID,
    manifest_fingerprint: bytes,
    authorization_idempotency_key: UUID,
    subjects: tuple[R7RecoverySubject, ...],
    expected_event_map: dict[str, str],
    include_background: bool,
) -> tuple[dict[str, object], bytes, bytes, dict[UUID, dict[str, object]]]:
    result_map: dict[str, object] = {}
    for subject in sorted(subjects, key=lambda value: value.candidate_registration_id):
        registration_id = subject.candidate_registration_id
        event_id = UUID(expected_event_map[str(registration_id)])
        event_kind = _event_kind(subject)
        authorization_id = _authorization_identity(
            event_id,
            action,
            authorization_idempotency_key,
        )
        background_id = _background_identity(event_id) if include_background else None
        result_map[str(registration_id)] = {
            "authorization_id": str(authorization_id),
            "background_job_id": str(background_id) if background_id is not None else None,
            "background_job_kind": (
                R7G_CLEANUP_JOB_KIND
                if include_background and event_kind == "cleanup"
                else R7G_ROLLBACK_JOB_KIND
                if include_background
                else None
            ),
            "background_payload_fingerprint": None,
            "event_id": str(event_id),
            "event_kind": event_kind,
        }
    result_reference = await _database_result_reference(
        session,
        grant_id=grant_id,
        result_identity_map=result_map,
    )
    payloads: dict[UUID, dict[str, object]] = {}
    if include_background:
        for subject in sorted(subjects, key=lambda value: value.candidate_registration_id):
            registration_id = subject.candidate_registration_id
            entry = cast(dict[str, object], result_map[str(registration_id)])
            background_id = UUID(str(entry["background_job_id"]))
            payload = _background_authority_payload(
                action=action,
                authorization_id=UUID(str(entry["authorization_id"])),
                background_job_id=background_id,
                event_id=UUID(str(entry["event_id"])),
                event_kind=str(entry["event_kind"]),
                grant_id=grant_id,
                manifest_fingerprint=manifest_fingerprint,
                registration_id=registration_id,
                result_reference=result_reference,
            )
            entry["background_payload_fingerprint"] = (
                await _database_background_payload_fingerprint(session, payload)
            ).hex()
            payloads[registration_id] = payload
    result_fingerprint = await _database_result_fingerprint(
        session,
        grant_id=grant_id,
        result_identity_map=result_map,
    )
    return result_map, result_reference, result_fingerprint, payloads


def _grant_fingerprint(
    manifest: R7RecoveryManifest,
    *,
    action: str,
    prior_event_map: dict[UUID, UUID],
    graph_fingerprint: bytes,
    extended_batch_authorized: bool,
) -> bytes:
    return canonical_sha256(
        {
            "action": action,
            "extended_batch_authorized": extended_batch_authorized,
            "graph_fingerprint": graph_fingerprint.hex(),
            "manifest_fingerprint": manifest_fingerprint(manifest).hex(),
            "prior_event_map": {
                str(key): str(prior_event_map[key]) for key in sorted(prior_event_map)
            },
            "version": 1,
        }
    )


async def _database_grant_fingerprint(
    session: AsyncSession,
    *,
    owner_user_id: UUID,
    action: str,
    manifest_digest: bytes,
    graph_digest: bytes,
    nonce_digest: bytes,
    authorization_reference: str,
    prior_event_map: dict[str, str],
    expected_event_map: dict[str, str],
    target_manifest_map: dict[str, str],
    result_identity_map: dict[str, object],
    result_reference: bytes,
    subject_count: int,
    extended_batch_authorized: bool,
) -> bytes:
    value = await session.scalar(
        text(
            "SELECT r7_owner_grant_fingerprint("
            ":owner_user_id, :action, :manifest_digest, :graph_digest, :nonce_digest, "
            ":authorization_reference, CAST(:prior_event_map AS jsonb), "
            "CAST(:expected_event_map AS jsonb), CAST(:target_manifest_map AS jsonb), "
            "CAST(:result_identity_map AS jsonb), :result_reference, "
            ":subject_count, :extended_batch_authorized)"
        ),
        {
            "owner_user_id": owner_user_id,
            "action": action,
            "manifest_digest": manifest_digest,
            "graph_digest": graph_digest,
            "nonce_digest": nonce_digest,
            "authorization_reference": authorization_reference,
            "prior_event_map": json.dumps(prior_event_map, sort_keys=True),
            "expected_event_map": json.dumps(expected_event_map, sort_keys=True),
            "target_manifest_map": json.dumps(target_manifest_map, sort_keys=True),
            "result_identity_map": json.dumps(result_identity_map, sort_keys=True),
            "result_reference": result_reference,
            "subject_count": subject_count,
            "extended_batch_authorized": extended_batch_authorized,
        },
    )
    if not isinstance(value, bytes) or len(value) != 32:
        raise R7RecoveryError("owner_grant_invalid")
    return value


def _authorization_fingerprint(
    *,
    event_id: UUID,
    authorization_kind: str,
    manifest_digest: bytes,
    target_manifest_digest: bytes,
    processor_digest: bytes,
    subject_digest: bytes,
    owner_grant_id: UUID,
    prior_event_id: UUID | None,
    chain_id: UUID,
    chain_attempt_offset: int,
    chain_attempt_limit: int,
) -> bytes:
    return _delimited_sha256(
        "r7g1-authorization-v1",
        event_id,
        authorization_kind,
        manifest_digest.hex(),
        target_manifest_digest.hex(),
        processor_digest.hex(),
        subject_digest.hex(),
        owner_grant_id,
        prior_event_id,
        chain_id,
        chain_attempt_offset,
        chain_attempt_limit,
    )


def _event_kind(subject: R7RecoverySubject) -> str:
    return "cleanup" if subject.operation_kind == "cleanup_rejected_candidate" else "rollback"


async def _compensation_event(
    session: AsyncSession,
    *,
    event_id: UUID,
    event_kind: str,
    by_idempotency: bool = False,
    lock: bool = False,
) -> R7CleanupEvent | R7RollbackEvent | None:
    if event_kind == "cleanup":
        cleanup_statement = select(R7CleanupEvent).where(
            (R7CleanupEvent.idempotency_key if by_idempotency else R7CleanupEvent.id) == event_id
        )
        if lock:
            cleanup_statement = cleanup_statement.with_for_update()
        return cast(R7CleanupEvent | None, await session.scalar(cleanup_statement))
    elif event_kind == "rollback":
        rollback_statement = select(R7RollbackEvent).where(
            (R7RollbackEvent.idempotency_key if by_idempotency else R7RollbackEvent.id) == event_id
        )
        if lock:
            rollback_statement = rollback_statement.with_for_update()
        return cast(R7RollbackEvent | None, await session.scalar(rollback_statement))
    raise R7RecoveryError("event_kind_invalid")


def _expected_target(
    *,
    event_id: UUID,
    registration_id: UUID,
    catalogue_media_id: UUID | None,
    ordinal: int,
    target_kind: str,
    key: str,
    body: bytes,
    media_type: str,
) -> _PlannedTarget:
    facts = inspect_raster_bytes(body, claimed_media_type=media_type)
    identity = R7ExactTargetIdentity(
        operation_id=event_id,
        registration_id=registration_id,
        catalogue_media_id=catalogue_media_id,
        ordinal=ordinal,
        target_kind=target_kind,
        protected_object_reference=key,
        expected_checksum=facts.checksum,
        expected_byte_size=facts.byte_size,
        expected_media_type=facts.media_type,
    )
    ownership = _delimited_sha256(
        "r7g1-ownership-v1",
        registration_id,
        catalogue_media_id,
        target_kind,
        hashlib.sha256(key.encode("utf-8")).hexdigest(),
    )
    return _PlannedTarget(identity, ownership)


async def _object_or_none(storage: ObjectStorage, *, key: str) -> bytes | None:
    try:
        return await storage.get(key=key)
    except StorageNotFound:
        return None


async def _cleanup_targets(
    *,
    storage: ObjectStorage,
    settings: Settings,
    event_id: UUID,
    registration: R7CandidateRegistrationOperation,
    media: CatalogueMedia,
    derivatives: tuple[CatalogueMediaDerivative, ...],
) -> tuple[tuple[_PlannedTarget, ...], str | None]:
    if media.original_storage_key is None or media.content_sha256 is None:
        return (), "media_original_facts_missing"
    original = await _object_or_none(storage, key=media.original_storage_key)
    if original is None:
        return (), "media_original_already_absent"
    try:
        original_facts = inspect_raster_bytes(
            original,
            claimed_media_type=media.detected_media_type or media.declared_media_type,
        )
        processed = process_image(
            original,
            media.detected_media_type or media.declared_media_type,
            settings,
        )
    except ImageRejected, R7EligibilityError:
        return (), "media_bytes_invalid"
    if (
        original_facts.checksum != media.content_sha256
        or original_facts.byte_size != media.byte_size
        or original_facts.width != media.width
        or original_facts.height != media.height
        or original_facts.media_type != media.detected_media_type
    ):
        return (), "media_bytes_changed"
    expected_derivatives = {row.kind: row for row in processed.derivatives}
    if set(expected_derivatives) != {row.kind for row in derivatives}:
        return (), "derivative_manifest_changed"

    planned: list[_PlannedTarget] = [
        _expected_target(
            event_id=event_id,
            registration_id=registration.id,
            catalogue_media_id=media.id,
            ordinal=1,
            target_kind="catalogue_original",
            key=media.original_storage_key,
            body=original,
            media_type=original_facts.media_type,
        )
    ]
    for ordinal, derivative in enumerate(sorted(derivatives, key=lambda row: row.kind), start=2):
        body = await _object_or_none(storage, key=derivative.storage_key)
        expected = expected_derivatives[derivative.kind]
        if body is None:
            return (), "derivative_already_absent"
        if (
            body != expected.body
            or derivative.byte_size != len(expected.body)
            or derivative.media_type != expected.media_type
            or derivative.width != expected.width
            or derivative.height != expected.height
        ):
            return (), "derivative_bytes_changed"
        planned.append(
            _expected_target(
                event_id=event_id,
                registration_id=registration.id,
                catalogue_media_id=media.id,
                ordinal=ordinal,
                target_kind="catalogue_derivative",
                key=derivative.storage_key,
                body=body,
                media_type=derivative.media_type,
            )
        )
    return tuple(planned), None


async def _rollback_targets(
    *,
    storage: ObjectStorage,
    event_id: UUID,
    registration: R7CandidateRegistrationOperation,
    result: R7ExternalResultReceipt,
) -> tuple[tuple[_PlannedTarget, ...], str | None]:
    candidates: list[tuple[str, str]] = []
    if registration.temporary_storage_key:
        candidates.append(("temporary_result", registration.temporary_storage_key))
    if registration.catalogue_media_id is None and registration.intended_quarantine_storage_key:
        candidates.append(("catalogue_quarantine", registration.intended_quarantine_storage_key))
    deduplicated: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kind, key in candidates:
        if key not in seen:
            seen.add(key)
            deduplicated.append((kind, key))
    if not deduplicated:
        return (), "rollback_targets_missing"
    planned: list[_PlannedTarget] = []
    for ordinal, (kind, key) in enumerate(deduplicated, start=1):
        body = await _object_or_none(storage, key=key)
        if body is None:
            return (), "rollback_target_already_absent"
        try:
            facts = inspect_raster_bytes(body, claimed_media_type=result.media_type)
        except R7EligibilityError:
            return (), "rollback_target_invalid"
        if facts.checksum != result.output_checksum or facts.byte_size != result.byte_size:
            return (), "rollback_target_changed"
        planned.append(
            _expected_target(
                event_id=event_id,
                registration_id=registration.id,
                catalogue_media_id=registration.catalogue_media_id,
                ordinal=ordinal,
                target_kind=kind,
                key=key,
                body=body,
                media_type=result.media_type,
            )
        )
    return tuple(planned), None


async def _media_has_product_effects(session: AsyncSession, media_id: UUID) -> bool:
    counts = await session.execute(
        select(
            select(func.count())
            .select_from(CatalogueItemMediaSelection)
            .where(CatalogueItemMediaSelection.catalogue_media_id == media_id)
            .scalar_subquery(),
            select(func.count())
            .select_from(CatalogueItemMediaDecision)
            .where(CatalogueItemMediaDecision.catalogue_media_id == media_id)
            .scalar_subquery(),
            select(func.count())
            .select_from(CatalogueMediaItemPublication)
            .where(CatalogueMediaItemPublication.catalogue_media_id == media_id)
            .scalar_subquery(),
            select(func.count())
            .select_from(CatalogueMediaCohortPublicationItem)
            .where(CatalogueMediaCohortPublicationItem.catalogue_media_id == media_id)
            .scalar_subquery(),
        )
    )
    return any(int(value) for value in counts.one())


class R7RecoveryService:
    """Shared no-write planner and exact worker executor for R7 compensation."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        storage: ObjectStorage,
        settings: Settings,
    ) -> None:
        self._sessions = sessions
        self._storage = storage
        self._settings = settings
        self._repository = R7FoundationRepository()

    @staticmethod
    async def _database_now(session: AsyncSession) -> datetime:
        value = await session.scalar(select(func.clock_timestamp()))
        if not isinstance(value, datetime):
            raise R7RecoveryError("recovery_database_time_invalid")
        return value

    async def _assess_subject(
        self,
        session: AsyncSession,
        manifest: R7RecoveryManifest,
        subject: R7RecoverySubject,
    ) -> _SubjectAssessment:
        event_id = _event_identity(manifest, subject)
        event_kind = _event_kind(subject)
        existing = await _compensation_event(
            session,
            event_id=event_id,
            event_kind=event_kind,
            by_idempotency=True,
        )
        if existing is not None and existing.request_fingerprint != manifest_fingerprint(manifest):
            return _SubjectAssessment(
                R7DryRunSubjectEvaluation(
                    subject, "would_block", "manifest_idempotency_conflict", 0, 0
                ),
                (),
            )
        job = await session.get(R7MediaRecoveryJob, subject.job_id)
        identity = await session.get(R7SubjectIdentityVersion, subject.subject_identity_version_id)
        registration = await session.get(
            R7CandidateRegistrationOperation, subject.candidate_registration_id
        )
        if job is None or identity is None or registration is None:
            evaluation = R7DryRunSubjectEvaluation(
                subject, "would_block", "subject_graph_missing", 0, 0
            )
            return _SubjectAssessment(evaluation, ())
        packet = (
            await session.get(R7GenerationPacket, registration.generation_packet_id)
            if registration.generation_packet_id
            else None
        )
        result = await session.get(R7ExternalResultReceipt, registration.external_result_id)
        technical = await session.get(R7TechnicalQaResult, registration.technical_qa_result_id)
        factual = await session.get(
            R7FactualVisualQaResult, registration.factual_visual_qa_result_id
        )
        reference_rows = tuple(
            (
                await session.execute(
                    select(
                        R7GenerationPacketReference.ordinal,
                        R7SourceReferenceVersion,
                        R7RightsDisposition,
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
                    .where(
                        R7GenerationPacketReference.packet_id == registration.generation_packet_id
                    )
                    .order_by(R7GenerationPacketReference.ordinal)
                )
            ).all()
        )
        current_rights = (
            r7_rights_set_fingerprint(
                [
                    (
                        ordinal,
                        source.id,
                        source.reference_record_checksum,
                        rights.id,
                        rights.disposition_fingerprint,
                    )
                    for ordinal, source, rights in reference_rows
                ]
            )
            if reference_rows
            else None
        )
        current_qa = (
            r7_qa_set_fingerprint(
                technical_qa_result_id=technical.id,
                technical_outcome=technical.outcome,
                technical_evidence_checksum=technical.evidence_checksum,
                factual_visual_qa_result_id=factual.id,
                factual_outcome=factual.outcome,
                factual_evidence_checksum=factual.evidence_checksum,
            )
            if technical is not None and factual is not None
            else None
        )
        current_owner = await session.get(User, job.authorized_owner_user_id)
        operation_state_current = (
            job.state in {"cancelled", "completed", "failed"}
            if subject.operation_kind == "cleanup_rejected_candidate"
            else job.state in {"cancelled", "failed"}
        )
        eligibility_current = False
        if (
            packet is not None
            and result is not None
            and technical is not None
            and factual is not None
        ):
            try:
                await validate_r7_packet_eligibility(
                    session,
                    job_id=job.id,
                    packet_id=packet.id,
                    require_current_job=False,
                    technical_qa_result_id=technical.id,
                    factual_visual_qa_result_id=factual.id,
                    external_result_id=result.id,
                    # Mutating authority paths lock the complete graph before this
                    # assessment; dry-run deliberately remains read-only.
                    lock=False,
                )
                eligibility_current = True
            except R7EligibilityError:
                eligibility_current = False
        lineage_valid = (
            eligibility_current
            and operation_state_current
            and current_owner is not None
            and current_owner.status == UserStatus.ACTIVE
            and current_owner.deleted_at is None
            and current_owner.is_owner_admin
            and job.authorized_owner_user_id == manifest.owner_user_id
            and job.authorization_reference == manifest.owner_authorization_reference
            and job.catalogue_item_id == subject.catalogue_item_id
            and job.expected_item_facts_fingerprint == subject.expected_item_facts_fingerprint
            and identity.job_id == job.id
            and identity.catalogue_item_id == subject.catalogue_item_id
            and identity.facts_fingerprint == subject.expected_item_facts_fingerprint
            and _normalize_existing_subject_key(identity.normalized_identity) == subject.subject_key
            and registration.job_id == job.id
            and registration.catalogue_item_id == subject.catalogue_item_id
            and registration.subject_identity_version_id == identity.id
            and registration.expected_item_facts_fingerprint
            == subject.expected_item_facts_fingerprint
            and registration.rights_set_fingerprint == subject.expected_rights_fingerprint
            and registration.qa_set_fingerprint == subject.expected_qa_fingerprint
            and registration.expected_output_checksum == subject.expected_result_fingerprint
            and packet is not None
            and packet.job_id == job.id
            and packet.subject_identity_version_id == identity.id
            and packet.packet_checksum == subject.expected_packet_fingerprint
            and packet.packet_checksum == canonical_sha256(packet.packet_json)
            and packet.reference_set_fingerprint == current_rights
            and result is not None
            and result.id == registration.external_result_id
            and result.job_id == job.id
            and result.output_checksum == subject.expected_result_fingerprint
            and technical is not None
            and technical.job_id == job.id
            and technical.external_result_id == result.id
            and technical.generation_packet_id == packet.id
            and technical.result_checksum == result.output_checksum
            and factual is not None
            and factual.job_id == job.id
            and factual.subject_identity_version_id == identity.id
            and factual.generation_packet_id == packet.id
            and factual.external_result_id == result.id
            and factual.result_checksum == result.output_checksum
            and current_rights == subject.expected_rights_fingerprint
            and current_qa == subject.expected_qa_fingerprint
        )
        item = await session.get(CatalogueItem, subject.catalogue_item_id)
        if not lineage_valid or item is None or item.merged_into_id is not None:
            return _SubjectAssessment(
                R7DryRunSubjectEvaluation(subject, "would_block", "manifest_facts_stale", 0, 0),
                (),
            )
        if item_facts_fingerprint(item) != subject.expected_item_facts_fingerprint:
            return _SubjectAssessment(
                R7DryRunSubjectEvaluation(subject, "would_block", "item_facts_stale", 0, 0),
                (),
            )

        # Exact replay must be reconstructible after the authorized objects have been removed.
        # The immutable target rows, rather than current storage availability, are authoritative
        # for the already-created operation. Current Owner authority and source facts have still
        # been revalidated above.
        if existing is not None:
            predicate = (
                R7CompensationTarget.cleanup_event_id == existing.id
                if event_kind == "cleanup"
                else R7CompensationTarget.rollback_event_id == existing.id
            )
            durable_rows = tuple(
                await session.scalars(
                    select(R7CompensationTarget)
                    .where(predicate)
                    .order_by(R7CompensationTarget.ordinal)
                )
            )
            targets = tuple(
                _planned_target_from_row(target, event_id=existing.id) for target in durable_rows
            )
            event_manifest = (
                existing.target_manifest_fingerprint
                if isinstance(existing, R7CleanupEvent)
                else existing.compensation_manifest_fingerprint
            )
            if not targets or event_manifest != _target_manifest_fingerprint(targets):
                return _SubjectAssessment(
                    R7DryRunSubjectEvaluation(
                        subject,
                        "would_block",
                        "durable_target_manifest_invalid",
                        len(targets),
                        0,
                    ),
                    (),
                )
            if subject.operation_kind == "cleanup_rejected_candidate":
                media = (
                    await session.get(CatalogueMedia, registration.catalogue_media_id)
                    if registration.catalogue_media_id
                    else None
                )
                expected_deleted = existing.state == "completed" and not int(
                    existing.residual_count or 0
                )
                if (
                    registration.state != "registered"
                    or media is None
                    or media.processing_status != "rejected"
                    or (media.objects_deleted_at is not None) != expected_deleted
                ):
                    return _SubjectAssessment(
                        R7DryRunSubjectEvaluation(
                            subject,
                            "would_block",
                            "cleanup_state_ineligible",
                            len(targets),
                            int(existing.residual_count or 0),
                        ),
                        (),
                    )
                if await _media_has_product_effects(session, media.id):
                    return _SubjectAssessment(
                        R7DryRunSubjectEvaluation(
                            subject,
                            "would_block",
                            "blocked_current",
                            len(targets),
                            int(existing.residual_count or 0),
                        ),
                        (),
                    )
                for row in durable_rows:
                    original_mismatch = row.target_kind == "catalogue_original" and (
                        row.catalogue_media_id != media.id
                        or media.original_storage_key != row.protected_object_reference
                    )
                    derivative_mismatch = row.target_kind == "catalogue_derivative" and (
                        row.catalogue_media_id != media.id
                        or await session.scalar(
                            select(CatalogueMediaDerivative.id).where(
                                CatalogueMediaDerivative.catalogue_media_id == media.id,
                                CatalogueMediaDerivative.storage_key
                                == row.protected_object_reference,
                            )
                        )
                        is None
                    )
                    if original_mismatch or derivative_mismatch:
                        return _SubjectAssessment(
                            R7DryRunSubjectEvaluation(
                                subject,
                                "would_block",
                                "current_recovery_facts_stale",
                                len(targets),
                                int(existing.residual_count or 0),
                            ),
                            (),
                        )
            else:
                if (
                    registration.state not in {"cancelled", "failed", "cleanup_required"}
                    or registration.catalogue_media_id is not None
                ):
                    return _SubjectAssessment(
                        R7DryRunSubjectEvaluation(
                            subject,
                            "would_block",
                            "rollback_state_ineligible",
                            len(targets),
                            int(existing.residual_count or 0),
                        ),
                        (),
                    )
                for row in durable_rows:
                    result_mismatch = (
                        row.target_kind == "temporary_result"
                        and registration.temporary_storage_key != row.protected_object_reference
                    )
                    quarantine_mismatch = (
                        row.target_kind == "catalogue_quarantine"
                        and registration.intended_quarantine_storage_key
                        != row.protected_object_reference
                    )
                    if result_mismatch or quarantine_mismatch:
                        return _SubjectAssessment(
                            R7DryRunSubjectEvaluation(
                                subject,
                                "would_block",
                                "current_recovery_facts_stale",
                                len(targets),
                                int(existing.residual_count or 0),
                            ),
                            (),
                        )
            stage = (
                "would_resume"
                if existing.state in {"planned", "executing", "partial", "failed"}
                else "would_clean"
            )
            return _SubjectAssessment(
                R7DryRunSubjectEvaluation(
                    subject,
                    stage,
                    "existing_exact_operation",
                    len(targets),
                    int(existing.residual_count or 0),
                ),
                targets,
            )

        if subject.operation_kind == "cleanup_rejected_candidate":
            media = (
                await session.get(CatalogueMedia, registration.catalogue_media_id)
                if registration.catalogue_media_id
                else None
            )
            if (
                job.state not in {"cancelled", "completed", "failed"}
                or registration.state != "registered"
                or media is None
                or media.processing_status != "rejected"
                or media.objects_deleted_at is not None
            ):
                return _SubjectAssessment(
                    R7DryRunSubjectEvaluation(
                        subject, "would_block", "cleanup_state_ineligible", 0, 0
                    ),
                    (),
                )
            if await _media_has_product_effects(session, media.id):
                return _SubjectAssessment(
                    R7DryRunSubjectEvaluation(subject, "would_block", "blocked_current", 0, 0),
                    (),
                )
            derivatives = tuple(
                await session.scalars(
                    select(CatalogueMediaDerivative)
                    .where(CatalogueMediaDerivative.catalogue_media_id == media.id)
                    .order_by(CatalogueMediaDerivative.kind)
                )
            )
            targets, blocker = await _cleanup_targets(
                storage=self._storage,
                settings=self._settings,
                event_id=event_id,
                registration=registration,
                media=media,
                derivatives=derivatives,
            )
        else:
            if (
                job.state not in {"cancelled", "failed"}
                or registration.state not in {"cancelled", "failed", "cleanup_required"}
                or result is None
            ):
                return _SubjectAssessment(
                    R7DryRunSubjectEvaluation(
                        subject, "would_block", "rollback_state_ineligible", 0, 0
                    ),
                    (),
                )
            targets, blocker = await _rollback_targets(
                storage=self._storage,
                event_id=event_id,
                registration=registration,
                result=result,
            )
        if blocker is not None:
            return _SubjectAssessment(
                R7DryRunSubjectEvaluation(subject, "would_block", blocker, 0, 0), ()
            )

        return _SubjectAssessment(
            R7DryRunSubjectEvaluation(
                subject, "would_create", "eligible_for_cleanup", len(targets), 0
            ),
            targets,
        )

    async def _assess_manifest(
        self, session: AsyncSession, manifest: R7RecoveryManifest
    ) -> tuple[_SubjectAssessment, ...]:
        owner = await session.scalar(
            select(User)
            .where(User.id == manifest.owner_user_id)
            .execution_options(populate_existing=True)
        )
        if (
            owner is None
            or owner.status != UserStatus.ACTIVE
            or owner.deleted_at is not None
            or not owner.is_owner_admin
        ):
            raise R7RecoveryError("owner_authority_denied")
        return tuple(
            [
                await self._assess_subject(session, manifest, subject)
                for subject in manifest.subjects
            ]
        )

    async def _validate_original_manifest(
        self,
        session: AsyncSession,
        manifest: R7RecoveryManifest,
        *,
        lock_subjects: bool = True,
        allowed_blockers: frozenset[str] = frozenset(),
    ) -> tuple[_SubjectAssessment, ...]:
        """Lock and revalidate every subject sealed by the original authority manifest.

        Resume selection controls only which successor effects may be created.  It must
        never narrow the lineage, rights, QA, product-fact or cleanup-state authority
        boundary established by the complete immutable manifest.
        """

        if lock_subjects:
            await self._lock_exact_subject_graphs(session, manifest.subjects)
        assessments = await self._assess_manifest(session, manifest)
        blocked = next(
            (
                assessment.evaluation.reason_code
                for assessment in assessments
                if assessment.evaluation.planned_stage == "would_block"
                and assessment.evaluation.reason_code not in allowed_blockers
            ),
            None,
        )
        if blocked is not None:
            raise R7RecoveryError(blocked)
        return assessments

    async def _authenticated_owner(
        self,
        session: AsyncSession,
        authenticated_owner: AuthenticatedContext,
    ) -> User:
        """Lock and revalidate the exact session which authenticated the Owner request."""

        stored_session = await session.scalar(
            select(Session)
            .where(Session.id == authenticated_owner.session.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        owner = await session.scalar(
            select(User)
            .where(User.id == authenticated_owner.user.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        now = await self._database_now(session)
        if (
            stored_session is None
            or owner is None
            or stored_session.user_id != owner.id
            or stored_session.revoked_at is not None
            or stored_session.idle_expires_at <= now
            or stored_session.absolute_expires_at <= now
            or owner.status != UserStatus.ACTIVE
            or owner.deleted_at is not None
            or not owner.is_owner_admin
        ):
            raise R7RecoveryError("owner_authenticated_grant_required")
        return owner

    async def _current_grant_owner(
        self,
        session: AsyncSession,
        grant: R7OwnerRecoveryGrant,
    ) -> User:
        """Revalidate authority in the global grant -> session -> Owner lock order.

        ``authorize`` locks the exact grant before entering this helper.  The migration
        triggers use the same order, so a revocation either commits first and is
        observed here, or waits until this consumption transaction commits.
        """

        stored_session = await session.scalar(
            select(Session)
            .where(Session.id == grant.issued_session_id, Session.user_id == grant.owner_user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        owner = await session.scalar(
            select(User)
            .where(User.id == grant.owner_user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        now = await self._database_now(session)
        if (
            stored_session is None
            or owner is None
            or stored_session.revoked_at is not None
            or stored_session.idle_expires_at <= now
            or stored_session.absolute_expires_at <= now
            or owner.status != UserStatus.ACTIVE
            or owner.deleted_at is not None
            or not owner.is_owner_admin
        ):
            raise R7RecoveryError("owner_grant_stale")
        return owner

    async def _lock_exact_subject_graph(
        self,
        session: AsyncSession,
        subject: R7RecoverySubject,
    ) -> None:
        """Serialize every mutable/current fact used by authorization assessment."""

        job = await session.scalar(
            select(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == subject.job_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        item = await session.scalar(
            select(CatalogueItem)
            .where(CatalogueItem.id == subject.catalogue_item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        identity = await session.scalar(
            select(R7SubjectIdentityVersion)
            .where(R7SubjectIdentityVersion.id == subject.subject_identity_version_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        registration = await session.scalar(
            select(R7CandidateRegistrationOperation)
            .where(R7CandidateRegistrationOperation.id == subject.candidate_registration_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if job is None or item is None or identity is None or registration is None:
            raise R7RecoveryError("subject_graph_missing")
        owner = await session.scalar(
            select(User)
            .where(User.id == job.authorized_owner_user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if owner is None:
            raise R7RecoveryError("subject_graph_missing")
        if registration.catalogue_media_id is not None:
            media = await session.scalar(
                select(CatalogueMedia)
                .where(CatalogueMedia.id == registration.catalogue_media_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if media is None:
                raise R7RecoveryError("subject_graph_missing")
            # The parent media lock also serializes new FK-backed selection,
            # suitability and publication effects.  Existing derivative rows are
            # locked in stable key order because their exact ownership participates
            # in the physical cleanup boundary.
            await session.scalars(
                select(CatalogueMediaDerivative)
                .where(CatalogueMediaDerivative.catalogue_media_id == media.id)
                .order_by(CatalogueMediaDerivative.storage_key)
                .with_for_update()
            )
        if registration.generation_packet_id is None:
            raise R7RecoveryError("subject_graph_missing")
        packet = await session.scalar(
            select(R7GenerationPacket)
            .where(R7GenerationPacket.id == registration.generation_packet_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        result = await session.scalar(
            select(R7ExternalResultReceipt)
            .where(R7ExternalResultReceipt.id == registration.external_result_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        technical = await session.scalar(
            select(R7TechnicalQaResult)
            .where(R7TechnicalQaResult.id == registration.technical_qa_result_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        factual = await session.scalar(
            select(R7FactualVisualQaResult)
            .where(R7FactualVisualQaResult.id == registration.factual_visual_qa_result_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if packet is None or result is None or technical is None or factual is None:
            raise R7RecoveryError("subject_graph_missing")
        references = tuple(
            await session.scalars(
                select(R7GenerationPacketReference)
                .where(R7GenerationPacketReference.packet_id == packet.id)
                .order_by(R7GenerationPacketReference.ordinal)
                .with_for_update()
            )
        )
        reference_ids = [reference.source_reference_version_id for reference in references]
        rights_ids = [reference.rights_disposition_id for reference in references]
        if reference_ids:
            await session.scalars(
                select(R7SourceReferenceVersion)
                .where(R7SourceReferenceVersion.id.in_(reference_ids))
                .order_by(R7SourceReferenceVersion.id)
                .with_for_update()
            )
        if rights_ids:
            await session.scalars(
                select(R7RightsDisposition)
                .where(R7RightsDisposition.id.in_(rights_ids))
                .order_by(R7RightsDisposition.id)
                .with_for_update()
            )

    async def _locked_assessments(
        self,
        session: AsyncSession,
        manifest: R7RecoveryManifest,
    ) -> tuple[_SubjectAssessment, ...]:
        for subject in manifest.subjects:
            await self._lock_exact_subject_graph(session, subject)
        return await self._assess_manifest(session, manifest)

    async def _prior_event_assessment(
        self,
        session: AsyncSession,
        *,
        manifest: R7RecoveryManifest,
        subject: R7RecoverySubject,
        prior_event_id: UUID,
        authorization_kind: str,
    ) -> tuple[_SubjectAssessment, R7CleanupEvent | R7RollbackEvent, int, int]:
        event_kind = _event_kind(subject)
        prior = await _compensation_event(
            session,
            event_id=prior_event_id,
            event_kind=event_kind,
            lock=True,
        )
        if (
            prior is None
            or prior.job_id != subject.job_id
            or prior.candidate_registration_id != subject.candidate_registration_id
            or prior.request_fingerprint != manifest_fingerprint(manifest)
            or prior.subject_facts_fingerprint != subject_facts_fingerprint(subject)
            or prior.state not in {"cancelled", "partial", "failed"}
        ):
            raise R7RecoveryError("resume_authorization_invalid")
        predicate = (
            R7CompensationTarget.cleanup_event_id == prior.id
            if event_kind == "cleanup"
            else R7CompensationTarget.rollback_event_id == prior.id
        )
        rows = tuple(
            await session.scalars(
                select(R7CompensationTarget)
                .where(predicate)
                .order_by(R7CompensationTarget.ordinal)
                .with_for_update()
            )
        )
        current = await self._assess_subject(session, manifest, subject)
        if current.evaluation.planned_stage == "would_block":
            raise R7RecoveryError(current.evaluation.reason_code)
        for row in rows:
            if row.state not in {
                "deleted",
                "already_absent",
            } and not await self._target_ownership_current(session, row, event_kind):
                raise R7RecoveryError("current_recovery_facts_stale")
        media_ids = {row.catalogue_media_id for row in rows if row.catalogue_media_id is not None}
        for media_id in media_ids:
            if await _media_has_product_effects(session, media_id):
                raise R7RecoveryError("blocked_current")
        targets = tuple(_planned_target_from_row(row, event_id=prior.id) for row in rows)
        prior_manifest = (
            prior.target_manifest_fingerprint
            if isinstance(prior, R7CleanupEvent)
            else prior.compensation_manifest_fingerprint
        )
        if not targets or _target_manifest_fingerprint(targets) != prior_manifest:
            raise R7RecoveryError("durable_target_manifest_invalid")
        prior_background = await session.scalar(
            select(BackgroundJob)
            .where(BackgroundJob.idempotency_key == f"r7g-{event_kind}:{prior.id}")
            .with_for_update()
        )
        if prior_background is None:
            raise R7RecoveryError("recovery_replay_incomplete")
        offset = prior.chain_attempt_offset + prior_background.attempts
        if authorization_kind == "resume":
            if offset >= R7G_ATTEMPT_CEILING or (
                prior.state == "failed" and prior.failure_code == "recovery_attempts_exhausted"
            ):
                raise R7RecoveryError("recovery_attempts_exhausted")
            limit = R7G_ATTEMPT_CEILING
        elif authorization_kind == "extended_attempt":
            existing_extension = await session.scalar(
                select(R7CompensationAuthorization.id).where(
                    R7CompensationAuthorization.chain_id == prior.chain_id,
                    R7CompensationAuthorization.authorization_kind == "extended_attempt",
                )
            )
            if (
                prior.state != "failed"
                or prior.failure_code != "recovery_attempts_exhausted"
                or offset != R7G_ATTEMPT_CEILING
                or prior.chain_attempt_limit != R7G_ATTEMPT_CEILING
                or existing_extension is not None
            ):
                raise R7RecoveryError("recovery_attempts_exhausted")
            limit = R7G_ATTEMPT_CEILING + R7G_EXTENDED_ATTEMPT_ALLOWANCE
        else:
            raise R7RecoveryError("authorization_kind_invalid")
        evaluation = R7DryRunSubjectEvaluation(
            subject,
            "would_resume",
            "existing_exact_operation",
            len(targets),
            int(prior.residual_count or 0),
        )
        return _SubjectAssessment(evaluation, targets), prior, offset, limit

    async def dry_run(self, value: object) -> R7DryRunPlan:
        """Return a deterministic plan from a server-enforced read-only transaction."""

        manifest = parse_recovery_manifest(value)
        async with self._sessions() as session, session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            assessments = await self._assess_manifest(session, manifest)
        return build_dry_run_plan(
            manifest, tuple(assessment.evaluation for assessment in assessments)
        )

    async def issue_owner_grant(
        self,
        value: object,
        *,
        authenticated_owner: AuthenticatedContext,
        action: str,
        nonce: UUID,
        prior_event_map: dict[UUID, UUID] | None = None,
        extended_batch_authorized: bool = False,
    ) -> R7IssuedOwnerGrant:
        """Record exact, expiring consent from a currently authenticated Owner session."""

        manifest = parse_recovery_manifest(value)
        if action not in {"execute", "resume", "extended_attempt"}:
            raise R7RecoveryError("authorization_kind_invalid")
        priors = dict(prior_event_map or {})
        selected_subjects = self._selected_subjects(manifest, action=action, prior_event_map=priors)
        selected_count = len(selected_subjects)
        if selected_count > R7G_DEFAULT_SUBJECT_LIMIT and not extended_batch_authorized:
            raise R7RecoveryError("extended_batch_authorization_required")
        if selected_count <= R7G_DEFAULT_SUBJECT_LIMIT:
            extended_batch_authorized = False
        grant_id = _grant_identity(
            manifest,
            action=action,
            prior_event_map=priors,
            issuance_nonce=nonce,
        )
        nonce_digest = hashlib.sha256(str(nonce).encode()).digest()
        manifest_digest = manifest_fingerprint(manifest)
        processor_digest = processor_compatibility_fingerprint()
        async with self._sessions.begin() as session:
            owner = await self._authenticated_owner(session, authenticated_owner)
            if owner.id != manifest.owner_user_id:
                raise R7RecoveryError("owner_authority_denied")
            existing = await session.scalar(
                select(R7OwnerRecoveryGrant)
                .where(R7OwnerRecoveryGrant.id == grant_id)
                .with_for_update()
            )
            assessments: list[_SubjectAssessment] = []
            prior_rows: dict[UUID, R7CleanupEvent | R7RollbackEvent] = {}
            offsets: dict[UUID, int] = {}
            limits: dict[UUID, int] = {}
            if action == "execute":
                original_assessments = await self._validate_original_manifest(session, manifest)
                assessments.extend(original_assessments)
            else:
                # Lock the complete original graph before checking the selected
                # predecessors.  A mismatched prior remains a resume-contract error,
                # while the subsequent full assessment still validates every retained
                # subject rather than only the subset selected for new effects.
                await self._lock_exact_subject_graphs(session, manifest.subjects)
                for subject in selected_subjects:
                    assessment, prior, offset, limit = await self._prior_event_assessment(
                        session,
                        manifest=manifest,
                        subject=subject,
                        prior_event_id=priors[subject.candidate_registration_id],
                        authorization_kind=action,
                    )
                    assessments.append(assessment)
                    prior_rows[subject.candidate_registration_id] = prior
                    offsets[subject.candidate_registration_id] = offset
                    limits[subject.candidate_registration_id] = limit
                await self._validate_original_manifest(
                    session,
                    manifest,
                    lock_subjects=False,
                )
            blocked = next(
                (
                    assessment.evaluation.reason_code
                    for assessment in assessments
                    if assessment.evaluation.planned_stage == "would_block"
                ),
                None,
            )
            if blocked is not None:
                raise R7RecoveryError(blocked)
            expected_events: dict[str, str] = {}
            target_manifests: dict[str, str] = {}
            graph_subjects: list[dict[str, object]] = []
            for assessment in assessments:
                subject = assessment.evaluation.subject
                registration_id = subject.candidate_registration_id
                event_id = (
                    _event_identity(manifest, subject)
                    if action == "execute"
                    else _successor_event_identity(
                        manifest,
                        action=action,
                        registration_id=registration_id,
                        prior_event_id=priors[registration_id],
                    )
                )
                targets = _rebind_targets(assessment.targets, event_id=event_id)
                target_manifest = _target_manifest_fingerprint(targets)
                expected_events[str(registration_id)] = str(event_id)
                target_manifests[str(registration_id)] = target_manifest.hex()
                graph_subjects.append(
                    {
                        "chain_attempt_limit": limits.get(registration_id, R7G_ATTEMPT_CEILING),
                        "chain_attempt_offset": offsets.get(registration_id, 0),
                        "event_id": str(event_id),
                        "prior_event_id": (
                            str(priors[registration_id]) if registration_id in priors else None
                        ),
                        "processor_fingerprint": processor_digest.hex(),
                        "subject_fingerprint": subject_facts_fingerprint(subject).hex(),
                        "target_manifest_fingerprint": target_manifest.hex(),
                    }
                )
            graph_digest = canonical_sha256(
                {"action": action, "subjects": graph_subjects, "version": 1}
            )
            prior_payload = {str(key): str(value) for key, value in priors.items()}
            result_identity_map, result_reference, _, _ = await _result_identity_contract(
                session,
                action=action,
                grant_id=grant_id,
                manifest_fingerprint=manifest_digest,
                authorization_idempotency_key=manifest.idempotency_key,
                subjects=selected_subjects,
                expected_event_map=expected_events,
                include_background=True,
            )
            grant_digest = await _database_grant_fingerprint(
                session,
                owner_user_id=owner.id,
                action=action,
                manifest_digest=manifest_digest,
                graph_digest=graph_digest,
                nonce_digest=nonce_digest,
                authorization_reference=manifest.owner_authorization_reference,
                prior_event_map=prior_payload,
                expected_event_map=expected_events,
                target_manifest_map=target_manifests,
                result_identity_map=result_identity_map,
                result_reference=result_reference,
                subject_count=selected_count,
                extended_batch_authorized=extended_batch_authorized,
            )
            if existing is not None:
                if (
                    existing.owner_user_id != owner.id
                    or existing.action != action
                    or existing.nonce_fingerprint != nonce_digest
                    or existing.manifest_fingerprint != manifest_digest
                    or existing.graph_fingerprint != graph_digest
                    or existing.grant_fingerprint != grant_digest
                    or existing.prior_event_map != prior_payload
                    or existing.result_identity_map != result_identity_map
                    or existing.result_reference != result_reference
                ):
                    raise R7RecoveryError("owner_grant_replay_conflict")
                return R7IssuedOwnerGrant(
                    existing.id,
                    existing.action,
                    existing.expires_at,
                    existing.audit_correlation_id,
                    existing.subject_count,
                    True,
                )
            consumed_operation = await session.scalar(
                select(R7OwnerRecoveryGrant.id)
                .where(
                    R7OwnerRecoveryGrant.owner_user_id == owner.id,
                    R7OwnerRecoveryGrant.action == action,
                    R7OwnerRecoveryGrant.manifest_fingerprint == manifest_digest,
                    R7OwnerRecoveryGrant.prior_event_map == prior_payload,
                    R7OwnerRecoveryGrant.state == "consumed",
                )
                .limit(1)
            )
            if consumed_operation is not None:
                raise R7RecoveryError("owner_grant_operation_consumed")
            event_kinds = {_event_kind(subject) for subject in selected_subjects}
            if len(event_kinds) != 1:
                raise R7RecoveryError("manifest_operation_mixed")
            operation_kind = (
                R7OperationKind.CLEANUP_TRANSITION
                if event_kinds == {"cleanup"}
                else R7OperationKind.ROLLBACK_TRANSITION
            )
            audit_correlation_id = uuid4()
            actor = R7OperationActor(
                actor_kind="user",
                authority_kind="owner",
                user_id=owner.id,
                non_user_identity=None,
                operation_kind=operation_kind,
                audit_correlation_id=audit_correlation_id,
            )
            session.add(actor)
            await session.flush([actor])
            issued_session = await session.get(Session, authenticated_owner.session.id)
            if issued_session is None:
                raise R7RecoveryError("owner_authenticated_grant_required")
            database_now = await self._database_now(session)
            expires_at = min(
                database_now + R7G_OWNER_GRANT_TTL,
                issued_session.idle_expires_at,
                issued_session.absolute_expires_at,
            )
            grant = R7OwnerRecoveryGrant(
                id=grant_id,
                owner_user_id=owner.id,
                issued_session_id=authenticated_owner.session.id,
                owner_actor_id=actor.id,
                action=action,
                idempotency_key=grant_id,
                manifest_version=manifest.version,
                manifest_fingerprint=manifest_digest,
                graph_fingerprint=graph_digest,
                nonce_fingerprint=nonce_digest,
                grant_fingerprint=grant_digest,
                authorization_reference=manifest.owner_authorization_reference,
                manifest_payload=_manifest_payload(manifest),
                prior_event_map=prior_payload,
                expected_event_map=expected_events,
                target_manifest_map=target_manifests,
                result_identity_map=result_identity_map,
                result_reference=result_reference,
                subject_count=selected_count,
                extended_batch_authorized=extended_batch_authorized,
                audit_correlation_id=audit_correlation_id,
                expires_at=expires_at,
                state="issued",
            )
            session.add(grant)
            return R7IssuedOwnerGrant(
                grant.id,
                grant.action,
                grant.expires_at,
                grant.audit_correlation_id,
                grant.subject_count,
                False,
            )

    async def _lock_exact_subject_graphs(
        self,
        session: AsyncSession,
        subjects: tuple[R7RecoverySubject, ...],
    ) -> None:
        for subject in subjects:
            await self._lock_exact_subject_graph(session, subject)

    @staticmethod
    def _selected_subjects(
        manifest: R7RecoveryManifest,
        *,
        action: str,
        prior_event_map: dict[UUID, UUID],
    ) -> tuple[R7RecoverySubject, ...]:
        if action == "execute":
            if prior_event_map:
                raise R7RecoveryError("resume_authorization_invalid")
            return manifest.subjects
        if not prior_event_map:
            raise R7RecoveryError("resume_authorization_invalid")
        subjects_by_registration = {
            subject.candidate_registration_id: subject for subject in manifest.subjects
        }
        if not set(prior_event_map).issubset(subjects_by_registration):
            raise R7RecoveryError("resume_authorization_invalid")
        return tuple(
            subject
            for subject in manifest.subjects
            if subject.candidate_registration_id in prior_event_map
        )

    async def authorize(
        self,
        value: object,
        *,
        owner_user_id: UUID,
        resumes_event_id: UUID | None = None,
        authorization_kind: str = "execute",
        owner_grant_id: UUID | None = None,
        nonce: UUID | None = None,
    ) -> tuple[R7AuthorizedEvent, ...]:
        """Consume an authenticated grant; a UUID and phrase alone are never authority."""

        manifest = parse_recovery_manifest(value)
        if owner_grant_id is None or nonce is None:
            raise R7RecoveryError("owner_authenticated_grant_required")
        if resumes_event_id is not None:
            # R7G.1 removed the unsafe batch-global prior.  Exact mappings come from the grant.
            raise R7RecoveryError("resume_authorization_invalid")
        if authorization_kind not in {"execute", "resume", "extended_attempt"}:
            raise R7RecoveryError("authorization_kind_invalid")
        manifest_digest = manifest_fingerprint(manifest)
        processor_digest = processor_compatibility_fingerprint()
        async with self._sessions.begin() as session:
            grant = await session.scalar(
                select(R7OwnerRecoveryGrant)
                .where(R7OwnerRecoveryGrant.id == owner_grant_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if grant is None:
                raise R7RecoveryError("owner_grant_invalid")
            owner = await self._current_grant_owner(session, grant)
            database_now = await self._database_now(session)
            if (
                owner.id != owner_user_id
                or owner.id != manifest.owner_user_id
                or grant.action != authorization_kind
                or grant.nonce_fingerprint != hashlib.sha256(str(nonce).encode()).digest()
                or grant.manifest_fingerprint != manifest_digest
                or grant.expires_at <= database_now
            ):
                raise R7RecoveryError("owner_grant_stale")
            if grant.state == "consumed":
                return await self._replay_consumed_grant(session, grant, manifest)
            prior_map = {UUID(key): UUID(value) for key, value in grant.prior_event_map.items()}
            selected_subjects = self._selected_subjects(
                manifest,
                action=authorization_kind,
                prior_event_map=prior_map,
            )
            selected_ids = {str(subject.candidate_registration_id) for subject in selected_subjects}
            if (
                selected_ids != set(grant.expected_event_map)
                or selected_ids != set(grant.target_manifest_map)
                or len(selected_subjects) != grant.subject_count
            ):
                raise R7RecoveryError("owner_grant_invalid")
            original_assessments = await self._validate_original_manifest(session, manifest)
            if authorization_kind == "execute":
                assessments = original_assessments
                prior_rows: dict[UUID, R7CleanupEvent | R7RollbackEvent] = {}
                offsets: dict[UUID, int] = {}
                limits: dict[UUID, int] = {}
            else:
                assessment_rows: list[_SubjectAssessment] = []
                prior_rows = {}
                offsets = {}
                limits = {}
                for subject in selected_subjects:
                    registration_id = subject.candidate_registration_id
                    if registration_id not in prior_map:
                        raise R7RecoveryError("resume_authorization_invalid")
                    assessment, prior, offset, limit = await self._prior_event_assessment(
                        session,
                        manifest=manifest,
                        subject=subject,
                        prior_event_id=prior_map[registration_id],
                        authorization_kind=authorization_kind,
                    )
                    assessment_rows.append(assessment)
                    prior_rows[registration_id] = prior
                    offsets[registration_id] = offset
                    limits[registration_id] = limit
                assessments = tuple(assessment_rows)
            blocked = next(
                (
                    assessment.evaluation.reason_code
                    for assessment in assessments
                    if assessment.evaluation.planned_stage == "would_block"
                ),
                None,
            )
            if blocked is not None:
                raise R7RecoveryError(blocked)

            current_graph_subjects: list[dict[str, object]] = []
            for assessment in assessments:
                current_subject = assessment.evaluation.subject
                current_registration_id = current_subject.candidate_registration_id
                current_event_id = UUID(grant.expected_event_map[str(current_registration_id)])
                current_targets = _rebind_targets(assessment.targets, event_id=current_event_id)
                current_graph_subjects.append(
                    {
                        "chain_attempt_limit": limits.get(
                            current_registration_id, R7G_ATTEMPT_CEILING
                        ),
                        "chain_attempt_offset": offsets.get(current_registration_id, 0),
                        "event_id": str(current_event_id),
                        "prior_event_id": (
                            str(prior_map[current_registration_id])
                            if current_registration_id in prior_map
                            else None
                        ),
                        "processor_fingerprint": processor_digest.hex(),
                        "subject_fingerprint": subject_facts_fingerprint(current_subject).hex(),
                        "target_manifest_fingerprint": _target_manifest_fingerprint(
                            current_targets
                        ).hex(),
                    }
                )
            current_graph_digest = canonical_sha256(
                {
                    "action": authorization_kind,
                    "subjects": current_graph_subjects,
                    "version": 1,
                }
            )
            if current_graph_digest != grant.graph_fingerprint:
                raise R7RecoveryError("owner_grant_stale")

            event_kinds = {_event_kind(assessment.evaluation.subject) for assessment in assessments}
            if len(event_kinds) != 1:
                raise R7RecoveryError("manifest_operation_mixed")
            actor = await session.get(R7OperationActor, grant.owner_actor_id)
            if actor is None or actor.user_id != owner.id:
                raise R7RecoveryError("owner_grant_invalid")
            queue_time = await session.scalar(select(func.clock_timestamp()))
            if not isinstance(queue_time, datetime):
                raise R7RecoveryError("recovery_queue_time_invalid")
            (
                current_result_identity_map,
                current_result_reference,
                current_result_fingerprint,
                background_payloads,
            ) = await _result_identity_contract(
                session,
                action=authorization_kind,
                grant_id=grant.id,
                manifest_fingerprint=manifest_digest,
                authorization_idempotency_key=manifest.idempotency_key,
                subjects=selected_subjects,
                expected_event_map=grant.expected_event_map,
                include_background=True,
            )
            if (
                current_result_identity_map != grant.result_identity_map
                or current_result_reference != grant.result_reference
            ):
                raise R7RecoveryError("owner_grant_stale")
            grant.state = "consumed"
            grant.consumed_at = queue_time
            grant.result_fingerprint = current_result_fingerprint
            await session.flush([grant])
            results: list[R7AuthorizedEvent] = []
            for assessment in assessments:
                subject = assessment.evaluation.subject
                registration_id = subject.candidate_registration_id
                expected_event_id = grant.expected_event_map.get(str(registration_id))
                if expected_event_id is None:
                    raise R7RecoveryError("owner_grant_invalid")
                event_id = UUID(expected_event_id)
                event_kind = _event_kind(subject)
                prior_event_id = prior_map.get(registration_id)
                effective_targets = _rebind_targets(assessment.targets, event_id=event_id)
                target_manifest = _target_manifest_fingerprint(effective_targets)
                if prior_event_id is not None:
                    successor_statement = (
                        select(R7CleanupEvent.id)
                        .where(R7CleanupEvent.resumes_cleanup_event_id == prior_event_id)
                        .with_for_update()
                        if event_kind == "cleanup"
                        else select(R7RollbackEvent.id)
                        .where(R7RollbackEvent.resumes_rollback_event_id == prior_event_id)
                        .with_for_update()
                    )
                    prior_successor_id = await session.scalar(successor_statement)
                    if prior_successor_id is not None and prior_successor_id != event_id:
                        raise R7RecoveryError("resume_authorization_conflict")
                if grant.target_manifest_map.get(str(registration_id)) != target_manifest.hex():
                    raise R7RecoveryError("owner_grant_stale")
                existing = await _compensation_event(
                    session,
                    event_id=event_id,
                    event_kind=event_kind,
                    by_idempotency=True,
                    lock=True,
                )
                if existing is not None:
                    existing_manifest = (
                        existing.target_manifest_fingerprint
                        if isinstance(existing, R7CleanupEvent)
                        else existing.compensation_manifest_fingerprint
                    )
                    if (
                        existing.request_fingerprint != manifest_digest
                        or existing_manifest != target_manifest
                    ):
                        raise R7RecoveryError("manifest_idempotency_conflict")
                    authorization = await session.scalar(
                        select(R7CompensationAuthorization).where(
                            (
                                R7CompensationAuthorization.cleanup_event_id == existing.id
                                if event_kind == "cleanup"
                                else R7CompensationAuthorization.rollback_event_id == existing.id
                            ),
                            R7CompensationAuthorization.owner_grant_id == grant.id,
                        )
                    )
                    background = await session.scalar(
                        select(BackgroundJob).where(
                            BackgroundJob.idempotency_key == f"r7g-{event_kind}:{existing.id}"
                        )
                    )
                    if (
                        authorization is None
                        or authorization.owner_user_id != owner.id
                        or background is None
                    ):
                        raise R7RecoveryError("recovery_replay_incomplete")
                    results.append(
                        R7AuthorizedEvent(
                            existing.id,
                            authorization.id,
                            background.id,
                            event_kind,
                            existing.state,
                            True,
                        )
                    )
                    continue

                job = await session.scalar(
                    select(R7MediaRecoveryJob)
                    .where(
                        R7MediaRecoveryJob.id == subject.job_id,
                        R7MediaRecoveryJob.authorized_owner_user_id == owner.id,
                    )
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
                if (
                    job is None
                    or job.authorization_reference != manifest.owner_authorization_reference
                ):
                    raise R7RecoveryError("owner_authority_denied")
                chain_id = (
                    event_id if prior_event_id is None else prior_rows[registration_id].chain_id
                )
                chain_attempt_offset = offsets.get(registration_id, 0)
                chain_attempt_limit = limits.get(registration_id, R7G_ATTEMPT_CEILING)
                subject_digest = subject_facts_fingerprint(subject)
                common = {
                    "id": event_id,
                    "job_id": job.id,
                    "candidate_registration_id": subject.candidate_registration_id,
                    "idempotency_key": event_id,
                    "request_fingerprint": manifest_digest,
                    "authorization_reference": job.authorization_reference,
                    "reason_code": (
                        "rejected_candidate_cleanup"
                        if event_kind == "cleanup"
                        else "registration_rollback"
                    ),
                    "created_by_actor_id": actor.id,
                    "audit_correlation_id": actor.audit_correlation_id,
                    "subject_facts_fingerprint": subject_digest,
                    "processor_compatibility_fingerprint": processor_digest,
                    "chain_id": chain_id,
                    "chain_attempt_offset": chain_attempt_offset,
                    "chain_attempt_limit": chain_attempt_limit,
                    "state": R7CompensationState.PLANNED,
                    "lock_version": 1,
                    "schema_version": 1,
                }
                event: R7CleanupEvent | R7RollbackEvent
                if event_kind == "cleanup":
                    event = R7CleanupEvent(
                        **common,
                        resumes_cleanup_event_id=prior_event_id,
                        target_manifest_fingerprint=target_manifest,
                        target_count=len(effective_targets),
                    )
                else:
                    event = R7RollbackEvent(
                        **common,
                        resumes_rollback_event_id=prior_event_id,
                        cleanup_event_id=None,
                        committed_boundary=subject.committed_boundary,
                        compensation_manifest_fingerprint=target_manifest,
                        target_count=len(effective_targets),
                    )
                session.add(event)
                await session.flush([event])
                authorization_id = _authorization_identity(
                    event.id, authorization_kind, manifest.idempotency_key
                )
                authorization = R7CompensationAuthorization(
                    id=authorization_id,
                    cleanup_event_id=event.id if event_kind == "cleanup" else None,
                    rollback_event_id=event.id if event_kind == "rollback" else None,
                    owner_user_id=owner.id,
                    authorization_kind=authorization_kind,
                    owner_grant_id=grant.id,
                    background_job_id=_background_identity(event.id),
                    background_job_kind=(
                        R7G_CLEANUP_JOB_KIND if event_kind == "cleanup" else R7G_ROLLBACK_JOB_KIND
                    ),
                    background_payload_fingerprint=bytes.fromhex(
                        str(
                            cast(
                                dict[str, object],
                                grant.result_identity_map[str(registration_id)],
                            )["background_payload_fingerprint"]
                        )
                    ),
                    prior_event_id=prior_event_id,
                    idempotency_key=authorization_id,
                    manifest_version=manifest.version,
                    manifest_fingerprint=manifest_digest,
                    facts_fingerprint=_authorization_fingerprint(
                        event_id=event.id,
                        authorization_kind=authorization_kind,
                        manifest_digest=manifest_digest,
                        target_manifest_digest=target_manifest,
                        processor_digest=processor_digest,
                        subject_digest=subject_digest,
                        owner_grant_id=grant.id,
                        prior_event_id=prior_event_id,
                        chain_id=chain_id,
                        chain_attempt_offset=chain_attempt_offset,
                        chain_attempt_limit=chain_attempt_limit,
                    ),
                    target_manifest_fingerprint=target_manifest,
                    processor_compatibility_fingerprint=processor_digest,
                    subject_facts_fingerprint=subject_digest,
                    chain_id=chain_id,
                    chain_attempt_offset=chain_attempt_offset,
                    chain_attempt_limit=chain_attempt_limit,
                    authorization_reference=job.authorization_reference,
                    created_by_actor_id=actor.id,
                    audit_correlation_id=actor.audit_correlation_id,
                )
                for target in effective_targets:
                    identity = target.identity
                    target_id = _stable_uuid(
                        f"target:{event.id}:{identity.ordinal}:{exact_target_fingerprint(identity).hex()}"
                    )
                    session.add(
                        R7CompensationTarget(
                            id=target_id,
                            cleanup_event_id=event.id if event_kind == "cleanup" else None,
                            rollback_event_id=event.id if event_kind == "rollback" else None,
                            job_id=job.id,
                            candidate_registration_id=identity.registration_id,
                            catalogue_media_id=identity.catalogue_media_id,
                            ordinal=identity.ordinal,
                            target_kind=identity.target_kind,
                            protected_object_reference=identity.protected_object_reference,
                            expected_checksum=identity.expected_checksum,
                            expected_byte_size=identity.expected_byte_size,
                            expected_media_type=identity.expected_media_type,
                            processor_compatibility_fingerprint=processor_digest,
                            ownership_fingerprint=target.ownership_fingerprint,
                            intended_action="delete",
                            target_fingerprint=exact_target_fingerprint(identity),
                            state="planned",
                            attempt_count=0,
                            created_by_actor_id=actor.id,
                            audit_correlation_id=actor.audit_correlation_id,
                        )
                    )
                await session.flush()
                session.add(authorization)
                await session.flush([authorization])
                background_id = _background_identity(event.id)
                payload = background_payloads[registration_id]
                session.add(
                    BackgroundJob(
                        id=background_id,
                        kind=(
                            R7G_CLEANUP_JOB_KIND
                            if event_kind == "cleanup"
                            else R7G_ROLLBACK_JOB_KIND
                        ),
                        payload_encrypted=None,
                        r7_authority_payload=payload,
                        idempotency_key=f"r7g-{event_kind}:{event.id}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=chain_attempt_limit - chain_attempt_offset,
                        # Claiming uses PostgreSQL's wall clock.  Scheduling against
                        # that same clock avoids a host/container skew window in which
                        # freshly authorized exact work is temporarily not runnable.
                        run_after=queue_time,
                    )
                )
                results.append(
                    R7AuthorizedEvent(
                        event.id,
                        authorization.id,
                        background_id,
                        event_kind,
                        event.state,
                        False,
                    )
                )
            result_by_event = {result.event_id: result for result in results}
            if len(result_by_event) != len(grant.result_identity_map) or any(
                (result := result_by_event.get(UUID(str(entry["event_id"])))) is None
                or str(result.authorization_id) != entry["authorization_id"]
                or str(result.background_job_id) != entry["background_job_id"]
                or result.event_kind != entry["event_kind"]
                for raw_entry in grant.result_identity_map.values()
                for entry in [cast(dict[str, object], raw_entry)]
            ):
                raise R7RecoveryError("owner_grant_result_mismatch")
            return tuple(results)

    async def _replay_consumed_grant(
        self,
        session: AsyncSession,
        grant: R7OwnerRecoveryGrant,
        manifest: R7RecoveryManifest,
    ) -> tuple[R7AuthorizedEvent, ...]:
        results: list[R7AuthorizedEvent] = []
        prior_map = {UUID(key): UUID(value) for key, value in grant.prior_event_map.items()}
        selected_subjects = self._selected_subjects(
            manifest,
            action=grant.action,
            prior_event_map=prior_map,
        )
        if len(selected_subjects) != grant.subject_count:
            raise R7RecoveryError("recovery_replay_incomplete")
        for subject in selected_subjects:
            result_entry = cast(
                dict[str, object],
                grant.result_identity_map.get(str(subject.candidate_registration_id)),
            )
            event_kind = _event_kind(subject)
            raw_event_id = grant.expected_event_map.get(str(subject.candidate_registration_id))
            if raw_event_id is None:
                raise R7RecoveryError("recovery_replay_incomplete")
            event = await _compensation_event(
                session,
                event_id=UUID(raw_event_id),
                event_kind=event_kind,
                lock=True,
            )
            if event is None:
                raise R7RecoveryError("recovery_replay_incomplete")
            authorization = await session.scalar(
                select(R7CompensationAuthorization).where(
                    R7CompensationAuthorization.owner_grant_id == grant.id,
                    (
                        R7CompensationAuthorization.cleanup_event_id == event.id
                        if event_kind == "cleanup"
                        else R7CompensationAuthorization.rollback_event_id == event.id
                    ),
                )
            )
            background = await session.scalar(
                select(BackgroundJob).where(
                    BackgroundJob.id == UUID(str(result_entry["background_job_id"]))
                )
            )
            if (
                authorization is None
                or background is None
                or authorization.id != UUID(str(result_entry["authorization_id"]))
                or authorization.background_job_id != background.id
                or background.kind != result_entry["background_job_kind"]
                or background.r7_authority_payload is None
                or (
                    await _database_background_payload_fingerprint(
                        session, background.r7_authority_payload
                    )
                ).hex()
                != result_entry["background_payload_fingerprint"]
            ):
                raise R7RecoveryError("recovery_replay_incomplete")
            results.append(
                R7AuthorizedEvent(
                    event.id,
                    authorization.id,
                    background.id,
                    event_kind,
                    event.state,
                    True,
                )
            )
        if grant.result_fingerprint != await _database_result_fingerprint(
            session,
            grant_id=grant.id,
            result_identity_map=grant.result_identity_map,
        ):
            raise R7RecoveryError("recovery_replay_incomplete")
        return tuple(results)

    async def request_cancellation(
        self,
        *,
        event_id: UUID,
        event_kind: str,
        owner_user_id: UUID,
        idempotency_key: UUID,
    ) -> UUID:
        del event_id, event_kind, owner_user_id, idempotency_key
        raise R7RecoveryError("owner_authenticated_grant_required")

    async def cancel_authenticated(
        self,
        *,
        event_id: UUID,
        event_kind: str,
        authenticated_owner: AuthenticatedContext,
        idempotency_key: UUID,
        nonce: UUID,
    ) -> UUID:
        if event_kind not in {"cleanup", "rollback"}:
            raise R7RecoveryError("event_kind_invalid")
        operation = (
            R7OperationKind.CLEANUP_TRANSITION
            if event_kind == "cleanup"
            else R7OperationKind.ROLLBACK_TRANSITION
        )
        async with self._sessions.begin() as session:
            owner = await self._authenticated_owner(session, authenticated_owner)
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            if event is None:
                raise R7RecoveryError("owner_authority_denied")
            job = await session.get(R7MediaRecoveryJob, event.job_id)
            if job is None or job.authorized_owner_user_id != owner.id:
                raise R7RecoveryError("owner_authority_denied")
            authorization_id = _authorization_identity(event.id, "cancel", idempotency_key)
            existing = await session.get(R7CompensationAuthorization, authorization_id)
            if existing is not None:
                existing_grant = await session.get(R7OwnerRecoveryGrant, existing.owner_grant_id)
                existing_event_id = (
                    existing.cleanup_event_id
                    if event_kind == "cleanup"
                    else existing.rollback_event_id
                )
                if (
                    existing.owner_user_id != owner.id
                    or existing.authorization_kind != "cancel"
                    or existing_event_id != event.id
                    or existing_grant is None
                    or existing_grant.action != "cancel"
                    or existing_grant.nonce_fingerprint
                    != hashlib.sha256(str(nonce).encode()).digest()
                ):
                    raise R7RecoveryError("cancellation_replay_conflict")
                return existing.id
            conflicting = await session.scalar(
                select(R7CompensationAuthorization.id).where(
                    (
                        R7CompensationAuthorization.cleanup_event_id == event.id
                        if event_kind == "cleanup"
                        else R7CompensationAuthorization.rollback_event_id == event.id
                    ),
                    R7CompensationAuthorization.authorization_kind == "cancel",
                )
            )
            if conflicting is not None:
                raise R7RecoveryError("cancellation_replay_conflict")
            if event.state not in {"planned", "executing"}:
                raise R7RecoveryError("cancellation_state_conflict")
            audit_correlation_id = uuid4()
            actor = R7OperationActor(
                actor_kind="user",
                authority_kind="owner",
                user_id=owner.id,
                non_user_identity=None,
                operation_kind=operation,
                audit_correlation_id=audit_correlation_id,
            )
            session.add(actor)
            await session.flush([actor])
            manifest_digest = event.request_fingerprint
            target_manifest = (
                event.target_manifest_fingerprint
                if isinstance(event, R7CleanupEvent)
                else event.compensation_manifest_fingerprint
            )
            processor_digest = event.processor_compatibility_fingerprint
            grant_id = _stable_uuid(f"cancel-grant:{event.id}:{idempotency_key}")
            nonce_digest = hashlib.sha256(str(nonce).encode()).digest()
            graph_digest = canonical_sha256(
                {
                    "event_id": str(event.id),
                    "event_kind": event_kind,
                    "event_state": event.state,
                    "subject_fingerprint": event.subject_facts_fingerprint.hex(),
                    "target_manifest_fingerprint": target_manifest.hex(),
                    "version": 1,
                }
            )
            prior_payload = {str(event.candidate_registration_id): str(event.id)}
            expected_payload = {str(event.candidate_registration_id): str(event.id)}
            target_payload = {str(event.candidate_registration_id): target_manifest.hex()}
            result_identity_map: dict[str, object] = {
                str(event.candidate_registration_id): {
                    "authorization_id": str(authorization_id),
                    "background_job_id": None,
                    "background_job_kind": None,
                    "background_payload_fingerprint": None,
                    "event_id": str(event.id),
                    "event_kind": event_kind,
                }
            }
            result_reference = await _database_result_reference(
                session,
                grant_id=grant_id,
                result_identity_map=result_identity_map,
            )
            result_fingerprint = await _database_result_fingerprint(
                session,
                grant_id=grant_id,
                result_identity_map=result_identity_map,
            )
            grant_digest = await _database_grant_fingerprint(
                session,
                owner_user_id=owner.id,
                action="cancel",
                manifest_digest=manifest_digest,
                graph_digest=graph_digest,
                nonce_digest=nonce_digest,
                authorization_reference=event.authorization_reference,
                prior_event_map=prior_payload,
                expected_event_map=expected_payload,
                target_manifest_map=target_payload,
                result_identity_map=result_identity_map,
                result_reference=result_reference,
                subject_count=1,
                extended_batch_authorized=False,
            )
            database_now = await self._database_now(session)
            stored_session = await session.get(Session, authenticated_owner.session.id)
            if stored_session is None:
                raise R7RecoveryError("owner_authenticated_grant_required")
            grant = R7OwnerRecoveryGrant(
                id=grant_id,
                owner_user_id=owner.id,
                issued_session_id=authenticated_owner.session.id,
                owner_actor_id=actor.id,
                action="cancel",
                idempotency_key=grant_id,
                manifest_version=R7G_MANIFEST_VERSION,
                manifest_fingerprint=manifest_digest,
                graph_fingerprint=graph_digest,
                nonce_fingerprint=nonce_digest,
                grant_fingerprint=grant_digest,
                authorization_reference=event.authorization_reference,
                manifest_payload={
                    "owner_user_id": str(owner.id),
                    "owner_authorization_reference": event.authorization_reference,
                    "version": "r7g-cancel-v1",
                },
                prior_event_map=prior_payload,
                expected_event_map=expected_payload,
                target_manifest_map=target_payload,
                result_identity_map=result_identity_map,
                result_reference=result_reference,
                subject_count=1,
                extended_batch_authorized=False,
                audit_correlation_id=audit_correlation_id,
                expires_at=min(
                    database_now + R7G_OWNER_GRANT_TTL,
                    stored_session.idle_expires_at,
                    stored_session.absolute_expires_at,
                ),
                state="issued",
            )
            session.add(grant)
            await session.flush([grant])
            facts_digest = _authorization_fingerprint(
                event_id=event.id,
                authorization_kind="cancel",
                manifest_digest=manifest_digest,
                target_manifest_digest=target_manifest,
                processor_digest=processor_digest,
                subject_digest=event.subject_facts_fingerprint,
                owner_grant_id=grant.id,
                prior_event_id=event.id,
                chain_id=event.chain_id,
                chain_attempt_offset=event.chain_attempt_offset,
                chain_attempt_limit=event.chain_attempt_limit,
            )
            grant.state = "consumed"
            grant.consumed_at = database_now
            grant.result_fingerprint = result_fingerprint
            await session.flush([grant])
            session.add(
                R7CompensationAuthorization(
                    id=authorization_id,
                    cleanup_event_id=event.id if event_kind == "cleanup" else None,
                    rollback_event_id=event.id if event_kind == "rollback" else None,
                    owner_user_id=owner.id,
                    authorization_kind="cancel",
                    owner_grant_id=grant.id,
                    prior_event_id=event.id,
                    idempotency_key=authorization_id,
                    manifest_version=R7G_MANIFEST_VERSION,
                    manifest_fingerprint=manifest_digest,
                    facts_fingerprint=facts_digest,
                    target_manifest_fingerprint=target_manifest,
                    processor_compatibility_fingerprint=processor_digest,
                    subject_facts_fingerprint=event.subject_facts_fingerprint,
                    chain_id=event.chain_id,
                    chain_attempt_offset=event.chain_attempt_offset,
                    chain_attempt_limit=event.chain_attempt_limit,
                    authorization_reference=event.authorization_reference,
                    created_by_actor_id=actor.id,
                    audit_correlation_id=actor.audit_correlation_id,
                )
            )
            return authorization_id

    async def mark_terminal_failure(
        self,
        *,
        event_id: UUID,
        event_kind: str,
        failure_code: str = "recovery_attempts_exhausted",
    ) -> None:
        """Make an exhausted background retry boundary visible in the durable FSM."""

        if event_kind not in {"cleanup", "rollback"} or not _REASON_CODE.fullmatch(failure_code):
            raise R7RecoveryError("recovery_failure_invalid")
        async with self._sessions.begin() as session:
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            if event is None:
                raise R7RecoveryError("recovery_scope_denied")
            if event.state in {"completed", "partial", "failed", "cancelled"}:
                return
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            targets = await self._targets(session, event.id, event_kind, lock=True)
            residual_count = sum(
                target.state not in {"deleted", "already_absent"} for target in targets
            )
            target_manifest = (
                event.target_manifest_fingerprint
                if isinstance(event, R7CleanupEvent)
                else event.compensation_manifest_fingerprint
            )
            outcome = R7CompensationOutcome(
                _result_fingerprint(
                    event_id=event.id,
                    event_kind=event_kind,
                    target_manifest_fingerprint=target_manifest,
                    targets=targets,
                    actor_id=actor.id,
                ),
                residual_count,
            )
            await self._transition_event(
                session,
                event=event,
                event_kind=event_kind,
                actor=actor,
                target_state=R7CompensationState.FAILED,
                outcome=outcome,
                failure_code=failure_code,
            )

    async def _lock_execution_authority(
        self,
        session: AsyncSession,
        *,
        event_id: UUID,
        event_kind: str,
        authorization_id: UUID | None = None,
    ) -> R7CompensationAuthorization:
        predicate = (
            R7CompensationAuthorization.cleanup_event_id == event_id
            if event_kind == "cleanup"
            else R7CompensationAuthorization.rollback_event_id == event_id
        )
        statement = select(R7CompensationAuthorization).where(
            predicate,
            R7CompensationAuthorization.authorization_kind.in_(
                ("execute", "resume", "extended_attempt")
            ),
        )
        if authorization_id is not None:
            statement = statement.where(R7CompensationAuthorization.id == authorization_id)
        authorization = await session.scalar(statement.with_for_update())
        if authorization is None:
            raise R7RecoveryError("recovery_scope_denied")
        grant = await session.scalar(
            select(R7OwnerRecoveryGrant)
            .where(R7OwnerRecoveryGrant.id == authorization.owner_grant_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if grant is None or grant.state != "consumed" or grant.result_fingerprint is None:
            raise R7RecoveryError("recovery_grant_not_consumed")
        try:
            manifest = parse_recovery_manifest(grant.manifest_payload)
            prior_map = {UUID(key): UUID(value) for key, value in grant.prior_event_map.items()}
        except (KeyError, TypeError, ValueError, R7RecoveryError) as exc:
            raise R7RecoveryError("recovery_grant_invalid") from exc
        if manifest_fingerprint(manifest) != grant.manifest_fingerprint:
            raise R7RecoveryError("recovery_grant_invalid")
        selected_subjects = self._selected_subjects(
            manifest,
            action=grant.action,
            prior_event_map=prior_map,
        )
        selected_ids = {str(subject.candidate_registration_id) for subject in selected_subjects}
        if (
            selected_ids != set(grant.expected_event_map)
            or len(selected_subjects) != grant.subject_count
        ):
            raise R7RecoveryError("recovery_grant_invalid")
        subject = next(
            (
                candidate
                for candidate in selected_subjects
                if grant.expected_event_map.get(str(candidate.candidate_registration_id))
                == str(event_id)
            ),
            None,
        )
        if subject is None:
            raise R7RecoveryError("recovery_scope_denied")

        authorizations = tuple(
            await session.scalars(
                select(R7CompensationAuthorization).where(
                    R7CompensationAuthorization.owner_grant_id == grant.id,
                    R7CompensationAuthorization.authorization_kind == grant.action,
                )
            )
        )
        authorizations_by_event = {
            row.cleanup_event_id or row.rollback_event_id: row for row in authorizations
        }
        expected_background_ids = {
            UUID(str(cast(dict[str, object], value)["background_job_id"]))
            for value in grant.result_identity_map.values()
        }
        background_rows = tuple(
            await session.scalars(
                select(BackgroundJob).where(BackgroundJob.id.in_(expected_background_ids))
            )
        )
        backgrounds_by_id = {row.id: row for row in background_rows}
        for selected in selected_subjects:
            result_entry = cast(
                dict[str, object],
                grant.result_identity_map[str(selected.candidate_registration_id)],
            )
            selected_event_id = UUID(
                grant.expected_event_map[str(selected.candidate_registration_id)]
            )
            row = authorizations_by_event.get(selected_event_id)
            background_id = UUID(str(result_entry["background_job_id"]))
            expected_authorization_id = UUID(str(result_entry["authorization_id"]))
            background = backgrounds_by_id.get(background_id)
            if (
                row is None
                or row.id != expected_authorization_id
                or row.owner_grant_id != grant.id
                or row.background_job_id != background_id
                or background is None
                or background.kind != result_entry["background_job_kind"]
                or background.r7_authority_payload is None
                or (
                    await _database_background_payload_fingerprint(
                        session, background.r7_authority_payload
                    )
                ).hex()
                != result_entry["background_payload_fingerprint"]
            ):
                raise R7RecoveryError("recovery_grant_result_mismatch")
        if len(authorizations) != grant.subject_count or grant.result_fingerprint != (
            await _database_result_fingerprint(
                session,
                grant_id=grant.id,
                result_identity_map=grant.result_identity_map,
            )
        ):
            raise R7RecoveryError("recovery_grant_result_mismatch")

        effect_time_blockers = frozenset(
            {
                "blocked_current",
                "cleanup_state_ineligible",
                "current_recovery_facts_stale",
                "derivative_already_absent",
                "media_original_already_absent",
                "rollback_state_ineligible",
                "rollback_target_already_absent",
            }
        )
        original_assessments = await self._validate_original_manifest(
            session,
            manifest,
            allowed_blockers=effect_time_blockers,
        )
        current = next(
            assessment
            for assessment in original_assessments
            if assessment.evaluation.subject.candidate_registration_id
            == subject.candidate_registration_id
        )
        # A prior target in this exact operation may already have been deleted, or an
        # object may have disappeared independently before the worker reaches it.  That
        # absence is an idempotent target outcome, not a change to the sealed subject
        # facts. All lineage/item/rights/QA checks above still run. Operational ownership,
        # replacement bytes and product effects are fenced again per exact target, where
        # they become truthful residuals instead of converting the whole job to a failure.
        if (
            current.evaluation.planned_stage == "would_block"
            and current.evaluation.reason_code not in effect_time_blockers
        ):
            raise R7RecoveryError(current.evaluation.reason_code)
        return authorization

    async def execute(
        self,
        *,
        background_job_id: UUID,
        event_id: UUID,
        event_kind: str,
        authorization_id: UUID,
        expected_manifest_fingerprint: bytes,
        worker_id: str,
        lease_token: UUID,
    ) -> R7ExecutionResult:
        """Execute only exact durable targets while the shared worker lease remains current."""

        if event_kind not in {"cleanup", "rollback"}:
            raise R7RecoveryError("event_kind_invalid")
        async with self._sessions.begin() as session:
            authorization = await self._lock_execution_authority(
                session,
                event_id=event_id,
                event_kind=event_kind,
                authorization_id=authorization_id,
            )
            background = await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            if (
                authorization is None
                or event is None
                or (
                    authorization.cleanup_event_id
                    if event_kind == "cleanup"
                    else authorization.rollback_event_id
                )
                != event.id
                or authorization.authorization_reference != event.authorization_reference
                or authorization.manifest_fingerprint != expected_manifest_fingerprint
                or event.request_fingerprint != expected_manifest_fingerprint
                or authorization.authorization_kind not in {"execute", "resume", "extended_attempt"}
                or authorization.background_job_id != background.id
                or authorization.background_job_kind != background.kind
                or background.r7_authority_payload is None
                or authorization.background_payload_fingerprint
                != await _database_background_payload_fingerprint(
                    session, background.r7_authority_payload
                )
                or background.kind
                != (R7G_CLEANUP_JOB_KIND if event_kind == "cleanup" else R7G_ROLLBACK_JOB_KIND)
            ):
                raise R7RecoveryError("recovery_scope_denied")
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            if await self._cancellation_requested(session, event.id, event_kind):
                await self._cancel_event_and_targets(session, event, event_kind, actor)
                return R7ExecutionResult(event.id, event_kind, "cancelled", 0, (), None)
            if event.state == "planned":
                await self._transition_event(
                    session,
                    event=event,
                    event_kind=event_kind,
                    actor=actor,
                    target_state=R7CompensationState.EXECUTING,
                )
            elif event.state in {"completed", "partial", "failed", "cancelled"}:
                targets = await self._targets(session, event.id, event_kind)
                return R7ExecutionResult(
                    event.id,
                    event_kind,
                    event.state,
                    int(event.residual_count or 0),
                    tuple(target.outcome_code or target.state for target in targets),
                    event.result_fingerprint,
                )
            elif event.state != "executing":
                raise R7RecoveryError("recovery_state_invalid")

        target_ids = await self._load_target_ids(event_id, event_kind)
        for target_id in target_ids:
            await self._execute_target(
                background_job_id=background_job_id,
                event_id=event_id,
                event_kind=event_kind,
                target_id=target_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )

        async with self._sessions.begin() as session:
            await self._lock_execution_authority(
                session,
                event_id=event_id,
                event_kind=event_kind,
            )
            await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            if event is None:
                raise R7RecoveryError("recovery_scope_denied")
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            if await self._cancellation_requested(session, event.id, event_kind):
                await self._cancel_event_and_targets(session, event, event_kind, actor)
                return R7ExecutionResult(event.id, event_kind, "cancelled", 0, (), None)
            target_rows = await self._targets(session, event.id, event_kind, lock=True)
            residual_count = sum(
                target.state in {"residual", "blocked_current"} for target in target_rows
            )
            if event_kind == "cleanup" and residual_count == 0:
                database_now = await self._database_now(session)
                media_ids = {target.catalogue_media_id for target in target_rows}
                for media_id in media_ids - {None}:
                    media = await session.scalar(
                        select(CatalogueMedia)
                        .where(CatalogueMedia.id == media_id)
                        .with_for_update()
                    )
                    if media is not None and media.processing_status == "rejected":
                        media.objects_deleted_at = database_now
            target_manifest = (
                event.target_manifest_fingerprint
                if isinstance(event, R7CleanupEvent)
                else event.compensation_manifest_fingerprint
            )
            result_digest = _result_fingerprint(
                event_id=event.id,
                event_kind=event_kind,
                target_manifest_fingerprint=target_manifest,
                targets=target_rows,
                actor_id=actor.id,
            )
            final_state = (
                R7CompensationState.PARTIAL if residual_count else R7CompensationState.COMPLETED
            )
            await self._transition_event(
                session,
                event=event,
                event_kind=event_kind,
                actor=actor,
                target_state=final_state,
                outcome=R7CompensationOutcome(result_digest, residual_count),
                failure_code="recovery_residuals_present" if residual_count else None,
            )
            return R7ExecutionResult(
                event.id,
                event_kind,
                final_state,
                residual_count,
                tuple(target.outcome_code or target.state for target in target_rows),
                result_digest,
            )

    async def _locked_background_job(
        self,
        session: AsyncSession,
        *,
        background_job_id: UUID,
        worker_id: str,
        lease_token: UUID,
    ) -> BackgroundJob:
        background = await session.scalar(
            select(BackgroundJob)
            .where(
                BackgroundJob.id == background_job_id,
                BackgroundJob.status == JobStatus.RUNNING,
                BackgroundJob.lease_owner == worker_id,
                BackgroundJob.lease_token == lease_token,
                BackgroundJob.lease_expires_at > func.clock_timestamp(),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if background is None:
            raise R7RecoveryError("recovery_lease_lost")
        return background

    async def _execution_actor(
        self,
        session: AsyncSession,
        *,
        event: R7CleanupEvent | R7RollbackEvent,
        event_kind: str,
    ) -> R7OperationActor:
        actor_id = _stable_uuid(f"execution-actor:{event_kind}:{event.id}")
        actor = await session.get(R7OperationActor, actor_id)
        if actor is not None:
            return actor
        actor = R7OperationActor(
            id=actor_id,
            actor_kind="worker" if event_kind == "cleanup" else "system_recovery",
            authority_kind="bounded_worker" if event_kind == "cleanup" else "system_recovery",
            user_id=None,
            non_user_identity="r7-ingress-worker" if event_kind == "cleanup" else "r7-recovery",
            operation_kind=(
                R7OperationKind.CLEANUP_TRANSITION
                if event_kind == "cleanup"
                else R7OperationKind.ROLLBACK_TRANSITION
            ),
            audit_correlation_id=_stable_uuid(f"execution-correlation:{event_kind}:{event.id}"),
        )
        session.add(actor)
        await session.flush([actor])
        return actor

    async def _cancellation_requested(
        self, session: AsyncSession, event_id: UUID, event_kind: str
    ) -> bool:
        predicate = (
            R7CompensationAuthorization.cleanup_event_id == event_id
            if event_kind == "cleanup"
            else R7CompensationAuthorization.rollback_event_id == event_id
        )
        return (
            await session.scalar(
                select(R7CompensationAuthorization.id)
                .where(
                    predicate,
                    R7CompensationAuthorization.authorization_kind == "cancel",
                )
                .limit(1)
            )
            is not None
        )

    async def _targets(
        self, session: AsyncSession, event_id: UUID, event_kind: str, *, lock: bool = False
    ) -> tuple[R7CompensationTarget, ...]:
        predicate = (
            R7CompensationTarget.cleanup_event_id == event_id
            if event_kind == "cleanup"
            else R7CompensationTarget.rollback_event_id == event_id
        )
        statement = (
            select(R7CompensationTarget).where(predicate).order_by(R7CompensationTarget.ordinal)
        )
        if lock:
            statement = statement.with_for_update()
        return tuple(await session.scalars(statement))

    async def _load_target_ids(self, event_id: UUID, event_kind: str) -> tuple[UUID, ...]:
        async with self._sessions() as session:
            predicate = (
                R7CompensationTarget.cleanup_event_id == event_id
                if event_kind == "cleanup"
                else R7CompensationTarget.rollback_event_id == event_id
            )
            return tuple(
                await session.scalars(
                    select(R7CompensationTarget.id)
                    .where(predicate)
                    .order_by(R7CompensationTarget.ordinal)
                )
            )

    async def _transition_event(
        self,
        session: AsyncSession,
        *,
        event: R7CleanupEvent | R7RollbackEvent,
        event_kind: str,
        actor: R7OperationActor,
        target_state: R7CompensationState,
        outcome: R7CompensationOutcome | None = None,
        failure_code: str | None = None,
    ) -> None:
        await self._repository.transition(
            session,
            actor=actor,
            request=R7OperationRequest(
                operation_kind=(
                    R7OperationKind.CLEANUP_TRANSITION
                    if event_kind == "cleanup"
                    else R7OperationKind.ROLLBACK_TRANSITION
                ),
                job_id=event.job_id,
                resource_kind=(
                    R7ResourceKind.CLEANUP if event_kind == "cleanup" else R7ResourceKind.ROLLBACK
                ),
                resource_id=event.id,
                expected_state=event.state,
                target_state=target_state,
                expected_version=event.lock_version,
                idempotency_key=_stable_uuid(
                    f"event-transition:{event.id}:{event.state}:{target_state}"
                ),
                request_fingerprint=event.request_fingerprint,
                authorization_reference=event.authorization_reference,
                audit_correlation_id=actor.audit_correlation_id,
                failure_code=failure_code,
                outcome=outcome,
            ),
        )
        await session.refresh(event)

    async def _cancel_event_and_targets(
        self,
        session: AsyncSession,
        event: R7CleanupEvent | R7RollbackEvent,
        event_kind: str,
        actor: R7OperationActor,
    ) -> None:
        targets = await self._targets(session, event.id, event_kind, lock=True)
        for target in targets:
            if target.state in {"planned", "deleting"}:
                await self._set_target_outcome(
                    session, target, actor, state="cancelled", code="cancelled"
                )
        if event.state in {"planned", "executing"}:
            await self._transition_event(
                session,
                event=event,
                event_kind=event_kind,
                actor=actor,
                target_state=R7CompensationState.CANCELLED,
            )

    async def _set_target_outcome(
        self,
        session: AsyncSession,
        target: R7CompensationTarget,
        actor: R7OperationActor,
        *,
        state: str,
        code: str | None,
        observed_fingerprint: bytes | None = None,
        mark_deleted: bool = False,
        increment_attempt: bool = False,
    ) -> None:
        database_now = await self._database_now(session)
        target.state = state
        target.outcome_code = code
        target.observed_fingerprint = observed_fingerprint
        if increment_attempt:
            target.attempt_count += 1
            target.last_attempt_at = database_now
        target.deleted_at = database_now if mark_deleted else None
        target.last_transition_actor_id = actor.id
        target.last_audit_correlation_id = actor.audit_correlation_id
        target.last_transition_at = database_now

    async def _validate_execution_seal(
        self,
        session: AsyncSession,
        *,
        event: R7CleanupEvent | R7RollbackEvent,
        event_kind: str,
        background: BackgroundJob,
    ) -> tuple[R7CompensationTarget, ...]:
        targets = await self._targets(session, event.id, event_kind, lock=True)
        if len(targets) != event.target_count or [target.ordinal for target in targets] != list(
            range(1, len(targets) + 1)
        ):
            raise R7RecoveryError("durable_target_manifest_invalid")
        planned = tuple(_planned_target_from_row(target, event_id=event.id) for target in targets)
        target_manifest = _target_manifest_fingerprint(planned)
        event_manifest = (
            event.target_manifest_fingerprint
            if isinstance(event, R7CleanupEvent)
            else event.compensation_manifest_fingerprint
        )
        sealed_processor_digest = event.processor_compatibility_fingerprint
        if target_manifest != event_manifest or any(
            target.processor_compatibility_fingerprint != sealed_processor_digest
            for target in targets
        ):
            raise R7RecoveryError("durable_target_manifest_invalid")
        authorization = await session.scalar(
            select(R7CompensationAuthorization).where(
                (
                    R7CompensationAuthorization.cleanup_event_id == event.id
                    if event_kind == "cleanup"
                    else R7CompensationAuthorization.rollback_event_id == event.id
                ),
                R7CompensationAuthorization.authorization_kind.in_(
                    ("execute", "resume", "extended_attempt")
                ),
            )
        )
        if authorization is None:
            raise R7RecoveryError("recovery_scope_denied")
        expected_facts = _authorization_fingerprint(
            event_id=event.id,
            authorization_kind=authorization.authorization_kind,
            manifest_digest=authorization.manifest_fingerprint,
            target_manifest_digest=target_manifest,
            processor_digest=sealed_processor_digest,
            subject_digest=event.subject_facts_fingerprint,
            owner_grant_id=authorization.owner_grant_id,
            prior_event_id=authorization.prior_event_id,
            chain_id=event.chain_id,
            chain_attempt_offset=event.chain_attempt_offset,
            chain_attempt_limit=event.chain_attempt_limit,
        )
        if (
            authorization.facts_fingerprint != expected_facts
            or authorization.target_manifest_fingerprint != target_manifest
            or authorization.processor_compatibility_fingerprint != sealed_processor_digest
            or authorization.subject_facts_fingerprint != event.subject_facts_fingerprint
            or authorization.chain_id != event.chain_id
            or authorization.chain_attempt_offset != event.chain_attempt_offset
            or authorization.chain_attempt_limit != event.chain_attempt_limit
            or event.chain_attempt_offset + background.attempts > event.chain_attempt_limit
            or background.max_attempts != event.chain_attempt_limit - event.chain_attempt_offset
        ):
            raise R7RecoveryError("recovery_authorization_facts_invalid")
        return targets

    async def _execute_target(
        self,
        *,
        background_job_id: UUID,
        event_id: UUID,
        event_kind: str,
        target_id: UUID,
        worker_id: str,
        lease_token: UUID,
    ) -> None:
        async with self._sessions.begin() as session:
            await self._lock_execution_authority(
                session,
                event_id=event_id,
                event_kind=event_kind,
            )
            background = await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            target = await session.scalar(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.id == target_id)
                .with_for_update()
            )
            if event is None or target is None:
                raise R7RecoveryError("recovery_scope_denied")
            await self._validate_execution_seal(
                session,
                event=event,
                event_kind=event_kind,
                background=background,
            )
            target_event_id = (
                target.cleanup_event_id if event_kind == "cleanup" else target.rollback_event_id
            )
            if target_event_id != event.id:
                raise R7RecoveryError("recovery_scope_denied")
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            if target.state in {
                "deleted",
                "already_absent",
                "residual",
                "blocked_current",
                "cancelled",
            }:
                return
            if await self._cancellation_requested(session, event.id, event_kind):
                await self._set_target_outcome(
                    session, target, actor, state="cancelled", code="cancelled"
                )
                return
            database_now = await self._database_now(session)
            if event.created_at + R7G_OPERATION_TIMEOUT <= database_now:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="operation_deadline_exceeded",
                    increment_attempt=True,
                )
                return
            if target.processor_compatibility_fingerprint != processor_compatibility_fingerprint():
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="processor_compatibility_mismatch",
                    increment_attempt=True,
                )
                return
            if not await self._target_ownership_current(session, target, event_kind):
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="ownership_mismatch",
                    increment_attempt=True,
                )
                return
            if target.catalogue_media_id is not None and await _media_has_product_effects(
                session, target.catalogue_media_id
            ):
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="blocked_current",
                    code="blocked_current",
                    increment_attempt=True,
                )
                return
            if target.state == "planned":
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="deleting",
                    code=None,
                    increment_attempt=True,
                )

        # The exact lease, event and target rows stay locked across the versioned object
        # read and conditional delete.  Cancellation and lease reclamation therefore
        # serialize on this explicit effect boundary rather than racing a committed DB check.
        async with self._sessions.begin() as session:
            await self._lock_execution_authority(
                session,
                event_id=event_id,
                event_kind=event_kind,
            )
            background = await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            target = await session.scalar(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.id == target_id)
                .with_for_update()
            )
            if event is None or target is None or target.state != "deleting":
                raise R7RecoveryError("recovery_scope_denied")
            await self._validate_execution_seal(
                session,
                event=event,
                event_kind=event_kind,
                background=background,
            )
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            if await self._cancellation_requested(session, event.id, event_kind):
                await self._set_target_outcome(
                    session, target, actor, state="cancelled", code="cancelled"
                )
                return
            database_now = await self._database_now(session)
            if event.created_at + R7G_OPERATION_TIMEOUT <= database_now:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="operation_deadline_exceeded",
                )
                return
            if not await self._target_ownership_current(session, target, event_kind):
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="ownership_mismatch",
                )
                return
            if target.catalogue_media_id is not None and await _media_has_product_effects(
                session, target.catalogue_media_id
            ):
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="blocked_current",
                    code="blocked_current",
                )
                return
            try:
                versioned = await self._storage.get_versioned(key=target.protected_object_reference)
            except StorageNotFound:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="already_absent",
                    code="already_absent",
                    observed_fingerprint=target.target_fingerprint,
                )
                return
            try:
                observed = inspect_raster_bytes(
                    versioned.body, claimed_media_type=target.expected_media_type
                )
            except R7EligibilityError:
                observed = None
            if (
                observed is None
                or observed.checksum != target.expected_checksum
                or observed.byte_size != target.expected_byte_size
                or observed.media_type != target.expected_media_type
            ):
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="checksum_or_ownership_mismatch",
                    observed_fingerprint=(
                        observed.checksum
                        if observed is not None
                        else canonical_sha256({"decode_failed": True, "version": 1})
                    ),
                )
                return
            # The row locks above are the delete linearization fence.  A slow object
            # read must not let an already-expired lease or operation cross the final
            # storage-effect boundary.
            now = await self._database_now(session)
            if background.lease_expires_at is None or background.lease_expires_at <= now:
                raise R7RecoveryError("recovery_lease_lost")
            if event.created_at + R7G_OPERATION_TIMEOUT <= now:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="operation_deadline_exceeded",
                    observed_fingerprint=observed.checksum,
                )
                return
            try:
                await self._storage.delete_if_version(
                    key=target.protected_object_reference,
                    etag=versioned.etag,
                    version_id=versioned.version_id,
                )
            except StorageVersionMismatch:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="object_version_changed",
                    observed_fingerprint=observed.checksum,
                )
                return
            except StorageAtomicDeleteUnsupported:
                await self._set_target_outcome(
                    session,
                    target,
                    actor,
                    state="residual",
                    code="atomic_delete_unavailable",
                    observed_fingerprint=observed.checksum,
                )
                return
            await self._set_target_outcome(
                session,
                target,
                actor,
                state="deleted",
                code="deleted",
                observed_fingerprint=observed.checksum,
                mark_deleted=True,
            )

    async def _target_ownership_current(
        self, session: AsyncSession, target: R7CompensationTarget, event_kind: str
    ) -> bool:
        registration = await session.scalar(
            select(R7CandidateRegistrationOperation)
            .where(R7CandidateRegistrationOperation.id == target.candidate_registration_id)
            .with_for_update()
        )
        if registration is None or registration.job_id != target.job_id:
            return False
        # Product-effect commands serialize on the CatalogueItem before the media.
        # Use the same ordering so a selection/publication cannot race the delete.
        item = await session.scalar(
            select(CatalogueItem)
            .where(CatalogueItem.id == registration.catalogue_item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if item is None or item.merged_into_id is not None:
            return False
        if target.target_kind == "temporary_result":
            return (
                registration.state in {"cancelled", "failed", "cleanup_required"}
                and registration.temporary_storage_key == target.protected_object_reference
            )
        if target.target_kind == "catalogue_quarantine":
            return (
                registration.state in {"cancelled", "failed", "cleanup_required"}
                and registration.catalogue_media_id is None
                and registration.intended_quarantine_storage_key
                == target.protected_object_reference
            )
        if event_kind != "cleanup" or target.catalogue_media_id is None:
            return False
        media = await session.scalar(
            select(CatalogueMedia)
            .where(CatalogueMedia.id == target.catalogue_media_id)
            .with_for_update()
        )
        if (
            media is None
            or registration.state != "registered"
            or registration.catalogue_media_id != media.id
            or media.processing_status != "rejected"
            or media.objects_deleted_at is not None
        ):
            return False
        if target.target_kind == "catalogue_original":
            return media.original_storage_key == target.protected_object_reference
        if target.target_kind == "catalogue_derivative":
            return (
                await session.scalar(
                    select(CatalogueMediaDerivative.id)
                    .where(
                        CatalogueMediaDerivative.catalogue_media_id == media.id,
                        CatalogueMediaDerivative.storage_key == target.protected_object_reference,
                    )
                    .with_for_update()
                )
                is not None
            )
        return False


async def r7_schema_rollback_preflight(session: AsyncSession) -> R7SchemaRollbackPreflight:
    """Read-only fail-closed preflight; it never performs schema or data rollback."""

    registration_v2 = int(
        await session.scalar(
            select(func.count())
            .select_from(R7CandidateRegistrationOperation)
            .where(R7CandidateRegistrationOperation.operation_version == "r7c-registration-v2")
        )
        or 0
    )
    attribution_v2 = int(
        await session.scalar(
            select(func.count())
            .select_from(R7CandidateRegistrationOperation)
            .where(
                R7CandidateRegistrationOperation.attribution_projection_version
                == "r7-public-attribution-v1"
            )
        )
        or 0
    )
    active_cleanup = int(
        await session.scalar(
            select(func.count())
            .select_from(R7CleanupEvent)
            .where(R7CleanupEvent.state.in_(["planned", "executing", "partial", "failed"]))
        )
        or 0
    )
    active_rollback = int(
        await session.scalar(
            select(func.count())
            .select_from(R7RollbackEvent)
            .where(R7RollbackEvent.state.in_(["planned", "executing", "partial", "failed"]))
        )
        or 0
    )
    retained = int(
        await session.scalar(
            select(func.count())
            .select_from(R7CandidateRegistrationOperation)
            .join(
                CatalogueMedia,
                CatalogueMedia.id == R7CandidateRegistrationOperation.catalogue_media_id,
            )
            .where(
                R7CandidateRegistrationOperation.operation_version == "r7c-registration-v2",
                CatalogueMedia.objects_deleted_at.is_(None),
            )
        )
        or 0
    )
    reasons: list[str] = []
    if registration_v2:
        reasons.append("registration_v2_rows_present")
    if attribution_v2:
        reasons.append("attribution_v2_evidence_present")
    if active_cleanup + active_rollback:
        reasons.append("compensation_events_active")
    if retained:
        reasons.append("retained_r7_objects_present")
    return R7SchemaRollbackPreflight(
        registration_v2,
        attribution_v2,
        active_cleanup + active_rollback,
        retained,
        not reasons,
        tuple(reasons),
    )
