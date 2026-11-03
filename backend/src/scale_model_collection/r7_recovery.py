"""Deterministic manifests and durable exact-target recovery for R7.

This module is an internal operator/worker boundary.  It deliberately exposes no participant HTTP
route, provider adapter, moderation command, selection, suitability, or publication operation.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from importlib.metadata import version as package_version
from typing import Final, cast
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
    User,
    UserStatus,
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
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RollbackEvent,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_rights_qa import R7EligibilityError, inspect_raster_bytes
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageNotFound

R7G_MANIFEST_VERSION: Final = "r7g-manifest-v1"
R7G_DRY_RUN_PLAN_VERSION: Final = "r7g-dry-run-plan-v1"
R7G_PROCESSOR_COMPATIBILITY_VERSION: Final = "r7g-media-processor-v1"
R7G_DEFAULT_SUBJECT_LIMIT: Final = 10
R7G_HARD_SUBJECT_LIMIT: Final = 25
R7G_ATTEMPT_CEILING: Final = 3
R7G_TIMEOUT_POLICY: Final = "bounded-15m-v1"
R7G_OPERATION_TIMEOUT: Final = timedelta(minutes=15)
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
    return canonical_sha256(
        {
            "catalogue_media_id": (
                str(target.catalogue_media_id) if target.catalogue_media_id else None
            ),
            "expected_byte_size": target.expected_byte_size,
            "expected_checksum": target.expected_checksum.hex(),
            "expected_media_type": target.expected_media_type,
            "operation_id": str(target.operation_id),
            "ordinal": target.ordinal,
            "protected_object_reference": reference,
            "registration_id": str(target.registration_id),
            "target_kind": target.target_kind,
            "version": 1,
        }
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
    return canonical_sha256(
        {
            "targets": [
                {
                    "ordinal": target.identity.ordinal,
                    "ownership_fingerprint": target.ownership_fingerprint.hex(),
                    "target_fingerprint": exact_target_fingerprint(target.identity).hex(),
                }
                for target in targets
            ],
            "version": 1,
        }
    )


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
    ownership = canonical_sha256(
        {
            "catalogue_media_id": str(catalogue_media_id) if catalogue_media_id else None,
            "key_fingerprint": hashlib.sha256(key.encode("utf-8")).hexdigest(),
            "registration_id": str(registration_id),
            "target_kind": target_kind,
            "version": 1,
        }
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
        result = await session.scalar(
            select(R7ExternalResultReceipt).where(
                R7ExternalResultReceipt.job_id == job.id,
                R7ExternalResultReceipt.output_checksum == registration.expected_output_checksum,
            )
        )
        lineage_valid = (
            job.authorized_owner_user_id == manifest.owner_user_id
            and job.authorization_reference == manifest.owner_authorization_reference
            and job.catalogue_item_id == subject.catalogue_item_id
            and identity.job_id == job.id
            and identity.catalogue_item_id == subject.catalogue_item_id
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
            and packet.packet_checksum == subject.expected_packet_fingerprint
            and result is not None
            and result.output_checksum == subject.expected_result_fingerprint
        )
        item = await session.get(CatalogueItem, subject.catalogue_item_id)
        if not lineage_valid or item is None:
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

    async def dry_run(self, value: object) -> R7DryRunPlan:
        """Return a deterministic plan from a server-enforced read-only transaction."""

        manifest = parse_recovery_manifest(value)
        async with self._sessions() as session, session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            assessments = await self._assess_manifest(session, manifest)
        return build_dry_run_plan(
            manifest, tuple(assessment.evaluation for assessment in assessments)
        )

    async def authorize(
        self,
        value: object,
        *,
        owner_user_id: UUID,
        resumes_event_id: UUID | None = None,
        authorization_kind: str = "execute",
    ) -> tuple[R7AuthorizedEvent, ...]:
        """Create exact durable events/targets only after a fresh current-Owner check."""

        manifest = parse_recovery_manifest(value)
        if owner_user_id != manifest.owner_user_id:
            raise R7RecoveryError("owner_authority_denied")
        if authorization_kind not in {"execute", "resume", "extended_attempt"}:
            raise R7RecoveryError("authorization_kind_invalid")
        if (resumes_event_id is None) != (authorization_kind == "execute"):
            raise R7RecoveryError("resume_authorization_invalid")
        manifest_digest = manifest_fingerprint(manifest)
        processor_digest = processor_compatibility_fingerprint()
        async with self._sessions.begin() as session:
            owner = await session.scalar(
                select(User)
                .where(User.id == owner_user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if (
                owner is None
                or owner.status != UserStatus.ACTIVE
                or owner.deleted_at is not None
                or not owner.is_owner_admin
            ):
                raise R7RecoveryError("owner_authority_denied")
            assessments = await self._assess_manifest(session, manifest)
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

            event_kinds = {_event_kind(assessment.evaluation.subject) for assessment in assessments}
            operation_kind = (
                R7OperationKind.CLEANUP_TRANSITION
                if event_kinds == {"cleanup"}
                else R7OperationKind.ROLLBACK_TRANSITION
            )
            if len(event_kinds) != 1:
                raise R7RecoveryError("manifest_operation_mixed")
            actor: R7OperationActor | None = None
            results: list[R7AuthorizedEvent] = []
            for assessment in assessments:
                subject = assessment.evaluation.subject
                base_event_id = _event_identity(manifest, subject)
                event_id = (
                    base_event_id
                    if resumes_event_id is None
                    else _stable_uuid(
                        f"resume:{base_event_id}:{resumes_event_id}:{authorization_kind}"
                    )
                )
                event_kind = _event_kind(subject)
                effective_targets = _rebind_targets(assessment.targets, event_id=event_id)
                target_manifest = _target_manifest_fingerprint(effective_targets)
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
                            R7CompensationAuthorization.authorization_kind == authorization_kind,
                        )
                    )
                    background = await session.scalar(
                        select(BackgroundJob).where(
                            BackgroundJob.idempotency_key == f"r7g-{event_kind}:{existing.id}"
                        )
                    )
                    if (
                        authorization is None
                        or authorization.owner_user_id != owner_user_id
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

                if actor is None:
                    actor = R7OperationActor(
                        actor_kind="user",
                        authority_kind="owner",
                        user_id=owner_user_id,
                        non_user_identity=None,
                        operation_kind=operation_kind,
                        audit_correlation_id=uuid4(),
                    )
                    session.add(actor)
                    await session.flush([actor])
                job = await session.scalar(
                    select(R7MediaRecoveryJob)
                    .where(
                        R7MediaRecoveryJob.id == subject.job_id,
                        R7MediaRecoveryJob.authorized_owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
                if (
                    job is None
                    or job.authorization_reference != manifest.owner_authorization_reference
                ):
                    raise R7RecoveryError("owner_authority_denied")
                if resumes_event_id is not None:
                    prior = await _compensation_event(
                        session,
                        event_id=resumes_event_id,
                        event_kind=event_kind,
                    )
                    if (
                        prior is None
                        or prior.job_id != job.id
                        or prior.state not in {"cancelled", "partial", "failed"}
                    ):
                        raise R7RecoveryError("resume_authorization_invalid")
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
                    "state": R7CompensationState.PLANNED,
                    "lock_version": 1,
                    "schema_version": 1,
                }
                event: R7CleanupEvent | R7RollbackEvent
                if event_kind == "cleanup":
                    event = R7CleanupEvent(
                        **common,
                        resumes_cleanup_event_id=resumes_event_id,
                        target_manifest_fingerprint=target_manifest,
                        target_count=len(effective_targets),
                    )
                else:
                    event = R7RollbackEvent(
                        **common,
                        resumes_rollback_event_id=resumes_event_id,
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
                    owner_user_id=owner_user_id,
                    authorization_kind=authorization_kind,
                    idempotency_key=authorization_id,
                    manifest_version=manifest.version,
                    manifest_fingerprint=manifest_digest,
                    facts_fingerprint=canonical_sha256(
                        {
                            "processor_compatibility_fingerprint": processor_digest.hex(),
                            "target_manifest_fingerprint": target_manifest.hex(),
                            "version": 1,
                        }
                    ),
                    authorization_reference=job.authorization_reference,
                    created_by_actor_id=actor.id,
                    audit_correlation_id=actor.audit_correlation_id,
                )
                session.add(authorization)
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
                background_id = _background_identity(event.id)
                payload = {
                    "authorization_id": str(authorization.id),
                    "event_id": str(event.id),
                    "event_kind": event_kind,
                    "manifest_fingerprint": manifest_digest.hex(),
                }
                session.add(
                    BackgroundJob(
                        id=background_id,
                        kind=(
                            R7G_CLEANUP_JOB_KIND
                            if event_kind == "cleanup"
                            else R7G_ROLLBACK_JOB_KIND
                        ),
                        payload_encrypted=encrypt_job_payload(
                            payload, job_id=str(background_id), settings=self._settings
                        ),
                        idempotency_key=f"r7g-{event_kind}:{event.id}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=R7G_ATTEMPT_CEILING,
                        run_after=utcnow(),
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
            return tuple(results)

    async def request_cancellation(
        self,
        *,
        event_id: UUID,
        event_kind: str,
        owner_user_id: UUID,
        idempotency_key: UUID,
    ) -> UUID:
        if event_kind not in {"cleanup", "rollback"}:
            raise R7RecoveryError("event_kind_invalid")
        operation = (
            R7OperationKind.CLEANUP_TRANSITION
            if event_kind == "cleanup"
            else R7OperationKind.ROLLBACK_TRANSITION
        )
        async with self._sessions.begin() as session:
            owner = await session.scalar(
                select(User)
                .where(User.id == owner_user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
                lock=True,
            )
            if (
                owner is None
                or owner.status != UserStatus.ACTIVE
                or owner.deleted_at is not None
                or not owner.is_owner_admin
                or event is None
                or event.state not in {"planned", "executing"}
            ):
                raise R7RecoveryError("owner_authority_denied")
            job = await session.get(R7MediaRecoveryJob, event.job_id)
            if job is None or job.authorized_owner_user_id != owner_user_id:
                raise R7RecoveryError("owner_authority_denied")
            actor = R7OperationActor(
                actor_kind="user",
                authority_kind="owner",
                user_id=owner_user_id,
                non_user_identity=None,
                operation_kind=operation,
                audit_correlation_id=uuid4(),
            )
            session.add(actor)
            await session.flush([actor])
            authorization_id = _authorization_identity(event.id, "cancel", idempotency_key)
            existing = await session.get(R7CompensationAuthorization, authorization_id)
            if existing is not None:
                return existing.id
            manifest_digest = event.request_fingerprint
            session.add(
                R7CompensationAuthorization(
                    id=authorization_id,
                    cleanup_event_id=event.id if event_kind == "cleanup" else None,
                    rollback_event_id=event.id if event_kind == "rollback" else None,
                    owner_user_id=owner_user_id,
                    authorization_kind="cancel",
                    idempotency_key=authorization_id,
                    manifest_version=R7G_MANIFEST_VERSION,
                    manifest_fingerprint=manifest_digest,
                    facts_fingerprint=canonical_sha256(
                        {"event_id": str(event.id), "state": event.state, "version": 1}
                    ),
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
            outcome: R7CompensationOutcome | None = None
            if event.state == R7CompensationState.EXECUTING:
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
            background = await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            authorization = await session.get(R7CompensationAuthorization, authorization_id)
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
                media_ids = {target.catalogue_media_id for target in target_rows}
                for media_id in media_ids - {None}:
                    media = await session.scalar(
                        select(CatalogueMedia)
                        .where(CatalogueMedia.id == media_id)
                        .with_for_update()
                    )
                    if media is not None and media.processing_status == "rejected":
                        media.objects_deleted_at = utcnow()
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
                self._set_target_outcome(target, actor, state="cancelled", code="cancelled")
        if event.state in {"planned", "executing"}:
            await self._transition_event(
                session,
                event=event,
                event_kind=event_kind,
                actor=actor,
                target_state=R7CompensationState.CANCELLED,
            )

    def _set_target_outcome(
        self,
        target: R7CompensationTarget,
        actor: R7OperationActor,
        *,
        state: str,
        code: str | None,
        observed_fingerprint: bytes | None = None,
        deleted_at: datetime | None = None,
        increment_attempt: bool = False,
    ) -> None:
        target.state = state
        target.outcome_code = code
        target.observed_fingerprint = observed_fingerprint
        if increment_attempt:
            target.attempt_count += 1
            target.last_attempt_at = utcnow()
        target.deleted_at = deleted_at
        target.last_transition_actor_id = actor.id
        target.last_audit_correlation_id = actor.audit_correlation_id
        target.last_transition_at = utcnow()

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
            target = await session.scalar(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.id == target_id)
                .with_for_update()
            )
            if event is None or target is None:
                raise R7RecoveryError("recovery_scope_denied")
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
                self._set_target_outcome(target, actor, state="cancelled", code="cancelled")
                return
            if event.created_at + R7G_OPERATION_TIMEOUT <= utcnow():
                self._set_target_outcome(
                    target,
                    actor,
                    state="residual",
                    code="operation_deadline_exceeded",
                    increment_attempt=True,
                )
                return
            if target.processor_compatibility_fingerprint != processor_compatibility_fingerprint():
                self._set_target_outcome(
                    target,
                    actor,
                    state="residual",
                    code="processor_compatibility_mismatch",
                    increment_attempt=True,
                )
                return
            if not await self._target_ownership_current(session, target, event_kind):
                self._set_target_outcome(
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
                self._set_target_outcome(
                    target,
                    actor,
                    state="blocked_current",
                    code="blocked_current",
                    increment_attempt=True,
                )
                return
            if target.state == "planned":
                self._set_target_outcome(
                    target,
                    actor,
                    state="deleting",
                    code=None,
                    increment_attempt=True,
                )

        try:
            body = await self._storage.get(key=target.protected_object_reference)
        except StorageNotFound:
            async with self._sessions.begin() as session:
                await self._locked_background_job(
                    session,
                    background_job_id=background_job_id,
                    worker_id=worker_id,
                    lease_token=lease_token,
                )
                target = await session.scalar(
                    select(R7CompensationTarget)
                    .where(R7CompensationTarget.id == target_id)
                    .with_for_update()
                )
                if target is None or target.state != "deleting":
                    return
                event = await _compensation_event(
                    session,
                    event_id=event_id,
                    event_kind=event_kind,
                )
                if event is None:
                    raise R7RecoveryError("recovery_scope_denied") from None
                actor = await self._execution_actor(session, event=event, event_kind=event_kind)
                self._set_target_outcome(
                    target,
                    actor,
                    state="already_absent",
                    code="already_absent",
                    observed_fingerprint=target.target_fingerprint,
                )
            return

        try:
            observed = inspect_raster_bytes(body, claimed_media_type=target.expected_media_type)
        except R7EligibilityError:
            observed = None
        if (
            observed is None
            or observed.checksum != target.expected_checksum
            or observed.byte_size != target.expected_byte_size
            or observed.media_type != target.expected_media_type
        ):
            async with self._sessions.begin() as session:
                await self._locked_background_job(
                    session,
                    background_job_id=background_job_id,
                    worker_id=worker_id,
                    lease_token=lease_token,
                )
                target = await session.scalar(
                    select(R7CompensationTarget)
                    .where(R7CompensationTarget.id == target_id)
                    .with_for_update()
                )
                if target is None or target.state != "deleting":
                    return
                event = await _compensation_event(
                    session,
                    event_id=event_id,
                    event_kind=event_kind,
                )
                if event is None:
                    raise R7RecoveryError("recovery_scope_denied")
                actor = await self._execution_actor(session, event=event, event_kind=event_kind)
                self._set_target_outcome(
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

        async with self._sessions.begin() as session:
            await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            target = await session.scalar(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.id == target_id)
                .with_for_update()
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
            )
            if event is None or target is None or target.state != "deleting":
                raise R7RecoveryError("recovery_scope_denied")
            if await self._cancellation_requested(session, event.id, event_kind):
                actor = await self._execution_actor(session, event=event, event_kind=event_kind)
                self._set_target_outcome(target, actor, state="cancelled", code="cancelled")
                return

        await self._storage.delete(key=target.protected_object_reference)

        async with self._sessions.begin() as session:
            await self._locked_background_job(
                session,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            target = await session.scalar(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.id == target_id)
                .with_for_update()
            )
            event = await _compensation_event(
                session,
                event_id=event_id,
                event_kind=event_kind,
            )
            if event is None or target is None:
                raise R7RecoveryError("recovery_scope_denied")
            if target.state != "deleting":
                return
            actor = await self._execution_actor(session, event=event, event_kind=event_kind)
            self._set_target_outcome(
                target,
                actor,
                state="deleted",
                code="deleted",
                observed_fingerprint=observed.checksum,
                deleted_at=utcnow(),
            )

    async def _target_ownership_current(
        self, session: AsyncSession, target: R7CompensationTarget, event_kind: str
    ) -> bool:
        registration = await session.get(
            R7CandidateRegistrationOperation, target.candidate_registration_id
        )
        if registration is None or registration.job_id != target.job_id:
            return False
        if target.target_kind == "temporary_result":
            return registration.temporary_storage_key == target.protected_object_reference
        if target.target_kind == "catalogue_quarantine":
            return (
                registration.catalogue_media_id is None
                and registration.intended_quarantine_storage_key
                == target.protected_object_reference
            )
        if event_kind != "cleanup" or target.catalogue_media_id is None:
            return False
        media = await session.get(CatalogueMedia, target.catalogue_media_id)
        if (
            media is None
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
                    select(CatalogueMediaDerivative.id).where(
                        CatalogueMediaDerivative.catalogue_media_id == media.id,
                        CatalogueMediaDerivative.storage_key == target.protected_object_reference,
                    )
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
