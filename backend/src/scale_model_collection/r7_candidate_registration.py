"""Provider-neutral R7 candidate registration into the normal CatalogueMedia pipeline.

This module deliberately has no participant HTTP surface.  One bounded service identity validates
an already recorded R7 result, promotes only its receipt-bound temporary object, and creates the
ordinary quarantined CatalogueMedia plus the ordinary processing job.  It has no moderation,
selection, suitability, or publication capability.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import TypeVar, cast
from uuid import UUID, uuid5

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.catalogue_media import (
    RIGHTS_DECLARATION_VERSION,
    catalogue_media_keys,
    enqueue_catalogue_media_processing,
)
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaStatus,
    User,
    UserStatus,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7CandidateRegistrationOutcome,
    R7FoundationError,
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7RegistrationState,
    R7ResourceKind,
    canonical_packet_reference_set_fingerprint,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CandidateRegistrationStageEvent,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7EligibilityError,
    R7PublicAttributionProjection,
    validate_r7_packet_eligibility,
)
from scale_model_collection.security import decrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

R7C_REGISTRATION_VERSION = "r7c-registration-v2"
R7C_SERVICE_IDENTITY = "r7-orchestrator"
R7C_STAGE_TYPES = frozenset(
    {
        "prepared",
        "copy_verified",
        "media_committed",
        "registered",
        "source_deleted",
        "cleanup_required",
    }
)
_R7C_NAMESPACE = UUID("6d227590-87b8-5175-a3a0-35c266d52ad7")
_R7C_FORBIDDEN_PACKET_KEYS = frozenset(
    {
        "access_token",
        "collection_item_id",
        "credential",
        "email",
        "password",
        "private_media",
        "private_storage",
        "secret",
        "session_token",
        "storage_key",
        "user_id",
    }
)
_R7C_PRECOMMIT_INVALIDATION_CODES = frozenset(
    {
        "item_facts_stale",
        "output_already_registered",
        "output_checksum_mismatch",
        "packet_not_eligible",
        "attribution_projection_invalid",
        "attribution_projection_mismatch",
        "attribution_projection_too_long",
        "qa_not_eligible",
        "qa_set_fingerprint_mismatch",
        "registration_child_state_invalid",
        "registration_parent_state_invalid",
        "registration_scope_denied",
        "rights_not_eligible",
        "rights_set_fingerprint_mismatch",
    }
)


class R7CandidateRegistrationError(RuntimeError):
    """Sanitized fail-closed R7C outcome."""

    def __init__(self, code: str) -> None:
        if not code.replace("_", "").isalnum() or not code.islower() or len(code) > 80:
            raise ValueError("R7C error code is not sanitized")
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class R7CandidateRegistrationCommand:
    """Caller-supplied immutable facts; authority and object keys are intentionally absent."""

    idempotency_key: UUID
    operation_version: str
    job_id: UUID
    subject_identity_version_id: UUID
    generation_packet_id: UUID
    render_attempt_id: UUID
    external_result_id: UUID
    catalogue_item_id: UUID
    expected_item_facts_fingerprint: bytes
    output_checksum: bytes
    output_byte_size: int
    output_media_type: str
    rights_set_fingerprint: bytes
    technical_qa_result_id: UUID
    factual_visual_qa_result_id: UUID
    qa_set_fingerprint: bytes
    content_kind: str
    prototype_granularity: str | None
    temporary_object_receipt_token: str


@dataclass(frozen=True)
class R7CandidateRegistrationResult:
    registration_id: UUID
    catalogue_media_id: UUID
    processing_job_id: UUID
    registration_state: str
    processing_state: str


@dataclass(frozen=True)
class _RegistrationPlan:
    registration_id: UUID
    actor_id: UUID
    job_id: UUID
    owner_id: UUID
    catalogue_media_id: UUID
    processing_job_id: UUID
    temporary_storage_key: str
    quarantine_storage_key: str
    receipt_fingerprint: bytes
    request_fingerprint: bytes
    authorization_reference: str


@dataclass(frozen=True)
class _ValidatedRegistration:
    command: R7CandidateRegistrationCommand
    plan: _RegistrationPlan
    result_width: int
    result_height: int
    public_attribution: R7PublicAttributionProjection
    historical_replay: bool


_T = TypeVar("_T")
_Checkpoint = Callable[[str], Awaitable[None]]


def _stable_uuid(label: str) -> UUID:
    return uuid5(_R7C_NAMESPACE, label)


def r7_temporary_result_key(job_id: UUID, external_result_id: UUID) -> str:
    """Return the sole server-derived temporary key accepted by R7C."""

    return f"r7-results/{job_id}/{external_result_id}/output"


def r7_temporary_receipt_fingerprint(
    *,
    job_id: UUID,
    external_result_id: UUID,
    output_checksum: bytes,
    byte_size: int,
    media_type: str,
    receipt_token: str,
) -> bytes:
    """Bind an ephemeral ownership token to one exact deterministic object and byte claim."""

    return canonical_sha256(
        {
            "byte_size": byte_size,
            "external_result_id": str(external_result_id),
            "job_id": str(job_id),
            "media_type": media_type.lower(),
            "output_checksum": output_checksum.hex(),
            "receipt_token_sha256": hashlib.sha256(receipt_token.encode("utf-8")).hexdigest(),
            "temporary_storage_key": r7_temporary_result_key(job_id, external_result_id),
            "version": 1,
        }
    )


def r7_rights_set_fingerprint(
    rows: Sequence[tuple[int, UUID, bytes, UUID, bytes]],
) -> bytes:
    """Use the accepted packet-membership canonicalization as the R7C rights binding."""

    return canonical_packet_reference_set_fingerprint(list(rows))


def r7_qa_set_fingerprint(
    *,
    technical_qa_result_id: UUID,
    technical_outcome: str,
    technical_evidence_checksum: bytes,
    factual_visual_qa_result_id: UUID,
    factual_outcome: str,
    factual_evidence_checksum: bytes,
) -> bytes:
    return canonical_sha256(
        {
            "factual_evidence_checksum": factual_evidence_checksum.hex(),
            "factual_outcome": factual_outcome,
            "factual_visual_qa_result_id": str(factual_visual_qa_result_id),
            "technical_evidence_checksum": technical_evidence_checksum.hex(),
            "technical_outcome": technical_outcome,
            "technical_qa_result_id": str(technical_qa_result_id),
            "version": 1,
        }
    )


def _command_fingerprint(
    command: R7CandidateRegistrationCommand,
    *,
    receipt_fingerprint: bytes,
    public_attribution: R7PublicAttributionProjection,
) -> bytes:
    return canonical_sha256(
        {
            "catalogue_item_id": str(command.catalogue_item_id),
            "content_kind": command.content_kind,
            "expected_item_facts_fingerprint": command.expected_item_facts_fingerprint.hex(),
            "external_result_id": str(command.external_result_id),
            "factual_visual_qa_result_id": str(command.factual_visual_qa_result_id),
            "generation_packet_id": str(command.generation_packet_id),
            "idempotency_key": str(command.idempotency_key),
            "job_id": str(command.job_id),
            "operation_version": command.operation_version,
            "output_byte_size": command.output_byte_size,
            "output_checksum": command.output_checksum.hex(),
            "output_media_type": command.output_media_type.lower(),
            "prototype_granularity": command.prototype_granularity,
            "attribution_projection_fingerprint": public_attribution.projection_fingerprint.hex(),
            "attribution_projection_version": public_attribution.projection_version,
            "attribution_required": public_attribution.attribution_required,
            "public_attribution": public_attribution.public_attribution,
            "qa_set_fingerprint": command.qa_set_fingerprint.hex(),
            "receipt_fingerprint": receipt_fingerprint.hex(),
            "render_attempt_id": str(command.render_attempt_id),
            "rights_set_fingerprint": command.rights_set_fingerprint.hex(),
            "subject_identity_version_id": str(command.subject_identity_version_id),
            "technical_qa_result_id": str(command.technical_qa_result_id),
            "version": 1,
        }
    )


def _contains_private_packet_key(value: object) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = str(key).strip().casefold()
            if normalized in _R7C_FORBIDDEN_PACKET_KEYS or _contains_private_packet_key(item):
                return True
    elif isinstance(value, list):
        return any(_contains_private_packet_key(item) for item in value)
    return False


def _sqlstate(error: DBAPIError) -> str | None:
    return cast(str | None, getattr(error.orig, "sqlstate", None))


class R7CandidateRegistrationService:
    """Restart-safe exact-object convergence under the fixed bounded service identity."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        storage: ObjectStorage,
        settings: Settings,
        *,
        checkpoint: _Checkpoint | None = None,
    ) -> None:
        self._sessions = sessions
        self._storage = storage
        self._settings = settings
        self._checkpoint = checkpoint
        self._repository = R7FoundationRepository()

    async def register(
        self, command: R7CandidateRegistrationCommand
    ) -> R7CandidateRegistrationResult:
        validated = await self._validate(command)
        existing = await self._registered_result(validated.plan)
        if existing is not None:
            await self._checkpoint_at("after_registered_before_cleanup")
            await self._delete_temporary_source(validated.plan)
            return await self._result(validated.plan)

        await self._validate_temporary_or_resumable_object(validated)
        await self._checkpoint_at("before_durable_intent")
        await self._prepare(validated)
        await self._checkpoint_at("after_durable_intent")
        await self._transition_to_registering(validated)
        await self._checkpoint_at("before_storage_copy")
        await self._copy_and_verify(validated)
        await self._checkpoint_at("after_storage_copy")
        await self._record_stage(
            validated.plan,
            event_type="copy_verified",
            outcome_code="quarantine_copy_verified",
        )
        await self._checkpoint_at("before_media_commit")
        try:
            await self._commit_media_and_job(validated)
        except R7CandidateRegistrationError as exc:
            if exc.code in _R7C_PRECOMMIT_INVALIDATION_CODES:
                await self._compensate_invalidated_registration(validated.plan, exc.code)
            raise
        await self._checkpoint_at("after_registered_before_cleanup")
        await self._delete_temporary_source(validated.plan)
        return await self._result(validated.plan)

    async def _checkpoint_at(self, name: str) -> None:
        if self._checkpoint is not None:
            await self._checkpoint(name)

    async def _run_db(self, operation: Callable[[AsyncSession], Awaitable[_T]]) -> _T:
        for attempt in range(3):
            try:
                async with self._sessions.begin() as session:
                    return await operation(session)
            except DBAPIError as exc:
                if _sqlstate(exc) != "40P01" or attempt == 2:
                    raise
                await asyncio.sleep(0)
        raise AssertionError("unreachable")

    @staticmethod
    def _validate_command_shape(command: R7CandidateRegistrationCommand) -> None:
        identities = (
            command.idempotency_key,
            command.job_id,
            command.subject_identity_version_id,
            command.generation_packet_id,
            command.render_attempt_id,
            command.external_result_id,
            command.catalogue_item_id,
            command.technical_qa_result_id,
            command.factual_visual_qa_result_id,
        )
        if any(identity.int == 0 for identity in identities):
            raise R7CandidateRegistrationError("registration_identity_invalid")
        if command.operation_version != R7C_REGISTRATION_VERSION:
            raise R7CandidateRegistrationError("registration_version_invalid")
        if any(
            len(value) != 32
            for value in (
                command.expected_item_facts_fingerprint,
                command.output_checksum,
                command.rights_set_fingerprint,
                command.qa_set_fingerprint,
            )
        ):
            raise R7CandidateRegistrationError("registration_fingerprint_invalid")
        if command.output_byte_size <= 0:
            raise R7CandidateRegistrationError("output_size_mismatch")
        if command.output_media_type.lower() not in {
            "image/jpeg",
            "image/png",
            "image/webp",
            "image/heic",
            "image/heif",
        }:
            raise R7CandidateRegistrationError("output_media_type_mismatch")
        if (
            command.content_kind != "prototype_illustration"
            or command.prototype_granularity
            not in {
                "exact_modification",
                "base_vehicle",
                "vehicle_family",
            }
        ):
            raise R7CandidateRegistrationError("candidate_content_kind_unsupported")
        if not command.temporary_object_receipt_token.strip():
            raise R7CandidateRegistrationError("temporary_object_receipt_invalid")

    async def _validate(self, command: R7CandidateRegistrationCommand) -> _ValidatedRegistration:
        self._validate_command_shape(command)
        receipt_fingerprint = r7_temporary_receipt_fingerprint(
            job_id=command.job_id,
            external_result_id=command.external_result_id,
            output_checksum=command.output_checksum,
            byte_size=command.output_byte_size,
            media_type=command.output_media_type,
            receipt_token=command.temporary_object_receipt_token,
        )
        async with self._sessions() as session:
            job = await session.get(R7MediaRecoveryJob, command.job_id)
            if job is None or job.catalogue_item_id != command.catalogue_item_id:
                raise R7CandidateRegistrationError("registration_scope_denied")
            owner = await session.get(User, job.authorized_owner_user_id)
            if owner is None or owner.status != UserStatus.ACTIVE or not owner.is_owner_admin:
                raise R7CandidateRegistrationError("registration_scope_denied")

            registration_id = _stable_uuid(f"registration:{command.idempotency_key}")
            existing = await session.scalar(
                select(R7CandidateRegistrationOperation).where(
                    R7CandidateRegistrationOperation.idempotency_key == command.idempotency_key
                )
            )
            if existing is not None and (
                existing.id != registration_id
                or existing.operation_version != R7C_REGISTRATION_VERSION
            ):
                # V1 operations remain historical evidence and are deliberately non-actionable.
                raise R7CandidateRegistrationError("idempotency_conflict")
            historical_replay = existing is not None and existing.state == "registered"
            if job.state != R7JobState.RUNNING and not (
                historical_replay
                and job.state
                in {
                    R7JobState.PAUSED,
                    R7JobState.CANCEL_REQUESTED,
                    R7JobState.CANCELLED,
                    R7JobState.COMPLETED,
                    R7JobState.FAILED,
                }
            ):
                raise R7CandidateRegistrationError("registration_parent_state_invalid")
            item = await session.get(CatalogueItem, command.catalogue_item_id)
            if (
                item is None
                or item.merged_into_id is not None
                or (item.editorial_state == "deleted" and not historical_replay)
            ):
                raise R7CandidateRegistrationError("registration_scope_denied")
            if (
                item_facts_fingerprint(item) != command.expected_item_facts_fingerprint
                or job.expected_item_facts_fingerprint != command.expected_item_facts_fingerprint
            ):
                raise R7CandidateRegistrationError("item_facts_stale")
            subject = await session.get(
                R7SubjectIdentityVersion, command.subject_identity_version_id
            )
            packet = await session.get(R7GenerationPacket, command.generation_packet_id)
            attempt = await session.get(R7RenderAttempt, command.render_attempt_id)
            result = await session.get(R7ExternalResultReceipt, command.external_result_id)
            technical = await session.get(R7TechnicalQaResult, command.technical_qa_result_id)
            factual = await session.get(
                R7FactualVisualQaResult, command.factual_visual_qa_result_id
            )
            if (
                subject is None
                or packet is None
                or attempt is None
                or result is None
                or technical is None
                or factual is None
                or subject.job_id != job.id
                or subject.catalogue_item_id != item.id
                or packet.job_id != job.id
                or packet.subject_identity_version_id != subject.id
                or attempt.job_id != job.id
                or attempt.generation_packet_id != packet.id
                or result.job_id != job.id
                or result.attempt_id != attempt.id
                or technical.job_id != job.id
                or technical.external_result_id != result.id
                or factual.job_id != job.id
                or factual.subject_identity_version_id != subject.id
                or factual.generation_packet_id != packet.id
                or factual.external_result_id != result.id
            ):
                raise R7CandidateRegistrationError("registration_scope_denied")
            try:
                eligibility = await validate_r7_packet_eligibility(
                    session,
                    job_id=job.id,
                    packet_id=command.generation_packet_id,
                    require_current_job=not historical_replay,
                    technical_qa_result_id=command.technical_qa_result_id,
                    factual_visual_qa_result_id=command.factual_visual_qa_result_id,
                    external_result_id=command.external_result_id,
                )
            except R7EligibilityError as exc:
                code = "qa_not_eligible" if exc.code == "qa_not_current" else exc.code
                raise R7CandidateRegistrationError(code) from exc
            public_attribution = eligibility.public_attribution
            computed_rights = eligibility.packet.reference_set_fingerprint
            if computed_rights is None:  # guarded by the shared eligibility boundary
                raise R7CandidateRegistrationError("rights_set_fingerprint_mismatch")
            if (
                computed_rights != eligibility.packet.reference_set_fingerprint
                or computed_rights != command.rights_set_fingerprint
                or public_attribution.rights_set_fingerprint != computed_rights
            ):
                raise R7CandidateRegistrationError("rights_set_fingerprint_mismatch")
            request_fingerprint = _command_fingerprint(
                command,
                receipt_fingerprint=receipt_fingerprint,
                public_attribution=public_attribution,
            )
            media_id = _stable_uuid(f"media:{registration_id}")
            processing_job_id = _stable_uuid(f"processing-job:{registration_id}")
            actor_id = _stable_uuid("actor:r7-orchestrator:candidate-registration")
            temporary_key = r7_temporary_result_key(command.job_id, command.external_result_id)
            quarantine_key, _original, _derivatives = catalogue_media_keys(media_id, actor_id)
            plan = _RegistrationPlan(
                registration_id=registration_id,
                actor_id=actor_id,
                job_id=command.job_id,
                owner_id=owner.id,
                catalogue_media_id=media_id,
                processing_job_id=processing_job_id,
                temporary_storage_key=temporary_key,
                quarantine_storage_key=quarantine_key,
                receipt_fingerprint=receipt_fingerprint,
                request_fingerprint=request_fingerprint,
                authorization_reference=job.authorization_reference,
            )
            if existing is not None and (
                existing.request_fingerprint != request_fingerprint
                or existing.attribution_projection_version != public_attribution.projection_version
                or existing.attribution_projection_fingerprint
                != public_attribution.projection_fingerprint
                or existing.attribution_required != public_attribution.attribution_required
                or existing.public_attribution != public_attribution.public_attribution
            ):
                raise R7CandidateRegistrationError("idempotency_conflict")
            if existing is None and await session.scalar(
                select(R7CandidateRegistrationOperation.id).where(
                    R7CandidateRegistrationOperation.catalogue_item_id == command.catalogue_item_id,
                    R7CandidateRegistrationOperation.expected_output_checksum
                    == command.output_checksum,
                    R7CandidateRegistrationOperation.operation_version.in_(
                        ("r7c-registration-v1", R7C_REGISTRATION_VERSION)
                    ),
                )
            ):
                raise R7CandidateRegistrationError("output_already_registered")
            if existing is None and await session.scalar(
                select(CatalogueMedia.id)
                .where(
                    CatalogueMedia.catalogue_item_id == command.catalogue_item_id,
                    CatalogueMedia.content_sha256 == command.output_checksum,
                )
                .limit(1)
            ):
                raise R7CandidateRegistrationError("output_already_registered")
            item = await session.get(CatalogueItem, command.catalogue_item_id)
            if item is None or item.merged_into_id is not None or item.editorial_state == "deleted":
                raise R7CandidateRegistrationError("registration_scope_denied")
            current_facts = item_facts_fingerprint(item)
            if (
                current_facts != command.expected_item_facts_fingerprint
                or job.expected_item_facts_fingerprint != command.expected_item_facts_fingerprint
            ):
                raise R7CandidateRegistrationError("item_facts_stale")

            subject = await session.get(
                R7SubjectIdentityVersion, command.subject_identity_version_id
            )
            packet = await session.get(R7GenerationPacket, command.generation_packet_id)
            attempt = await session.get(R7RenderAttempt, command.render_attempt_id)
            result = await session.get(R7ExternalResultReceipt, command.external_result_id)
            technical = await session.get(R7TechnicalQaResult, command.technical_qa_result_id)
            factual = await session.get(
                R7FactualVisualQaResult, command.factual_visual_qa_result_id
            )
            if (
                subject is None
                or packet is None
                or attempt is None
                or result is None
                or technical is None
                or factual is None
                or subject.job_id != job.id
                or subject.catalogue_item_id != item.id
                or subject.facts_fingerprint != command.expected_item_facts_fingerprint
                or subject.granularity != command.prototype_granularity
                or packet.job_id != job.id
                or packet.subject_identity_version_id != subject.id
                or attempt.job_id != job.id
                or attempt.generation_packet_id != packet.id
                or result.job_id != job.id
                or result.attempt_id != attempt.id
                or technical.job_id != job.id
                or technical.external_result_id != result.id
                or factual.job_id != job.id
                or factual.subject_identity_version_id != subject.id
                or factual.generation_packet_id != packet.id
                or factual.external_result_id != result.id
            ):
                raise R7CandidateRegistrationError("registration_scope_denied")

            handoff = await session.get(R7RenderHandoff, result.handoff_id)
            if (
                handoff is None
                or handoff.job_id != job.id
                or handoff.attempt_id != attempt.id
                or handoff.generation_packet_id != packet.id
                or handoff.state != "result_received"
            ):
                raise R7CandidateRegistrationError("registration_scope_denied")
            if (
                packet.assembly_state != "sealed"
                or not packet.sanitized_for_provider
                or packet.reference_set_fingerprint is None
                or _contains_private_packet_key(packet.packet_json)
            ):
                raise R7CandidateRegistrationError("packet_not_eligible")
            if (
                attempt.state != "completed"
                or attempt.ordinal > attempt.attempt_ceiling
                or attempt.attempt_ceiling > job.attempt_ceiling
                or attempt.packet_checksum != packet.packet_checksum
                or result.state != "accepted_for_qa"
            ):
                raise R7CandidateRegistrationError("registration_child_state_invalid")
            if (
                result.output_checksum != command.output_checksum
                or technical.result_checksum != command.output_checksum
                or factual.result_checksum != command.output_checksum
            ):
                raise R7CandidateRegistrationError("output_checksum_mismatch")
            if result.byte_size != command.output_byte_size:
                raise R7CandidateRegistrationError("output_size_mismatch")
            if result.media_type.lower() != command.output_media_type.lower():
                raise R7CandidateRegistrationError("output_media_type_mismatch")
            if result.quarantine_locator_fingerprint != receipt_fingerprint:
                raise R7CandidateRegistrationError("temporary_object_receipt_invalid")
            if (
                technical.outcome != "pass"
                or factual.outcome != "pass"
                or factual.subject_fingerprint != subject.identity_fingerprint
                or factual.packet_checksum != packet.packet_checksum
            ):
                raise R7CandidateRegistrationError("qa_not_eligible")
            computed_qa = r7_qa_set_fingerprint(
                technical_qa_result_id=technical.id,
                technical_outcome=technical.outcome,
                technical_evidence_checksum=technical.evidence_checksum,
                factual_visual_qa_result_id=factual.id,
                factual_outcome=factual.outcome,
                factual_evidence_checksum=factual.evidence_checksum,
            )
            if computed_qa != command.qa_set_fingerprint:
                raise R7CandidateRegistrationError("qa_set_fingerprint_mismatch")

            return _ValidatedRegistration(
                command=command,
                plan=plan,
                result_width=result.width,
                result_height=result.height,
                public_attribution=public_attribution,
                historical_replay=historical_replay,
            )

    @staticmethod
    async def _lock_parent_job(session: AsyncSession, job_id: UUID) -> R7MediaRecoveryJob:
        # Always lock job before operation, including standalone stage inserts whose
        # foreign keys would otherwise lock the operation first. Cleanup may replay
        # after a terminal job, so only fresh mutations require RUNNING.
        job = await session.get(R7MediaRecoveryJob, job_id, with_for_update=True)
        if job is None:
            raise R7CandidateRegistrationError("registration_parent_state_invalid")
        return job

    async def _lock_fresh_mutation_boundary(
        self,
        session: AsyncSession,
        validated: _ValidatedRegistration,
    ) -> None:
        """Lock parent first and re-prove every mutable eligibility fact before a write.

        The initial validation intentionally performs no mutation.  Storage cannot participate in
        the database transaction, so the decisive media/job/registered commit repeats the mutable
        checks while holding the parent, Owner, item, child and evidence rows until commit.
        """

        command, plan = validated.command, validated.plan
        job = await self._lock_parent_job(session, command.job_id)
        if (
            job.catalogue_item_id != command.catalogue_item_id
            or job.authorized_owner_user_id != plan.owner_id
            or job.authorization_reference != plan.authorization_reference
            or job.expected_item_facts_fingerprint != command.expected_item_facts_fingerprint
            or job.state != R7JobState.RUNNING
        ):
            raise R7CandidateRegistrationError("registration_parent_state_invalid")

        owner = await session.get(User, plan.owner_id, with_for_update=True)
        item = await session.get(CatalogueItem, command.catalogue_item_id, with_for_update=True)
        if owner is None or owner.status != UserStatus.ACTIVE or not owner.is_owner_admin:
            raise R7CandidateRegistrationError("registration_scope_denied")
        if item is None or item.merged_into_id is not None or item.editorial_state == "deleted":
            raise R7CandidateRegistrationError("registration_scope_denied")
        if item_facts_fingerprint(item) != command.expected_item_facts_fingerprint:
            raise R7CandidateRegistrationError("item_facts_stale")
        if await session.scalar(
            select(CatalogueMedia.id)
            .where(
                CatalogueMedia.catalogue_item_id == command.catalogue_item_id,
                CatalogueMedia.content_sha256 == command.output_checksum,
            )
            .limit(1)
        ):
            raise R7CandidateRegistrationError("output_already_registered")

        subject = await session.get(
            R7SubjectIdentityVersion,
            command.subject_identity_version_id,
            with_for_update=True,
        )
        packet = await session.get(
            R7GenerationPacket,
            command.generation_packet_id,
            with_for_update=True,
        )
        attempt = await session.get(
            R7RenderAttempt,
            command.render_attempt_id,
            with_for_update=True,
        )
        result = await session.get(
            R7ExternalResultReceipt,
            command.external_result_id,
            with_for_update=True,
        )
        technical = await session.get(
            R7TechnicalQaResult,
            command.technical_qa_result_id,
            with_for_update=True,
        )
        factual = await session.get(
            R7FactualVisualQaResult,
            command.factual_visual_qa_result_id,
            with_for_update=True,
        )
        if (
            subject is None
            or packet is None
            or attempt is None
            or result is None
            or technical is None
            or factual is None
            or subject.job_id != job.id
            or subject.catalogue_item_id != item.id
            or subject.facts_fingerprint != command.expected_item_facts_fingerprint
            or subject.granularity != command.prototype_granularity
            or packet.job_id != job.id
            or packet.subject_identity_version_id != subject.id
            or attempt.job_id != job.id
            or attempt.generation_packet_id != packet.id
            or result.job_id != job.id
            or result.attempt_id != attempt.id
            or technical.job_id != job.id
            or technical.external_result_id != result.id
            or factual.job_id != job.id
            or factual.subject_identity_version_id != subject.id
            or factual.generation_packet_id != packet.id
            or factual.external_result_id != result.id
        ):
            raise R7CandidateRegistrationError("registration_scope_denied")

        handoff = await session.get(R7RenderHandoff, result.handoff_id, with_for_update=True)
        if (
            handoff is None
            or handoff.job_id != job.id
            or handoff.attempt_id != attempt.id
            or handoff.generation_packet_id != packet.id
            or handoff.state != "result_received"
            or packet.assembly_state != "sealed"
            or not packet.sanitized_for_provider
            or packet.reference_set_fingerprint is None
            or _contains_private_packet_key(packet.packet_json)
            or attempt.state != "completed"
            or attempt.ordinal > attempt.attempt_ceiling
            or attempt.attempt_ceiling > job.attempt_ceiling
            or attempt.packet_checksum != packet.packet_checksum
            or result.state != "accepted_for_qa"
        ):
            raise R7CandidateRegistrationError("registration_child_state_invalid")
        if (
            result.output_checksum != command.output_checksum
            or technical.result_checksum != command.output_checksum
            or factual.result_checksum != command.output_checksum
        ):
            raise R7CandidateRegistrationError("output_checksum_mismatch")
        if (
            technical.outcome != "pass"
            or factual.outcome != "pass"
            or factual.subject_fingerprint != subject.identity_fingerprint
            or factual.packet_checksum != packet.packet_checksum
        ):
            raise R7CandidateRegistrationError("qa_not_eligible")
        if (
            r7_qa_set_fingerprint(
                technical_qa_result_id=technical.id,
                technical_outcome=technical.outcome,
                technical_evidence_checksum=technical.evidence_checksum,
                factual_visual_qa_result_id=factual.id,
                factual_outcome=factual.outcome,
                factual_evidence_checksum=factual.evidence_checksum,
            )
            != command.qa_set_fingerprint
        ):
            raise R7CandidateRegistrationError("qa_set_fingerprint_mismatch")
        try:
            eligibility = await validate_r7_packet_eligibility(
                session,
                job_id=job.id,
                packet_id=packet.id,
                technical_qa_result_id=technical.id,
                factual_visual_qa_result_id=factual.id,
                external_result_id=result.id,
                lock=True,
            )
        except R7EligibilityError as exc:
            code = "qa_not_eligible" if exc.code == "qa_not_current" else exc.code
            raise R7CandidateRegistrationError(code) from exc
        current_rights = eligibility.packet.reference_set_fingerprint
        if current_rights is None:  # guarded by the shared eligibility boundary
            raise R7CandidateRegistrationError("rights_set_fingerprint_mismatch")
        if (
            current_rights != packet.reference_set_fingerprint
            or current_rights != command.rights_set_fingerprint
        ):
            raise R7CandidateRegistrationError("rights_set_fingerprint_mismatch")
        if (
            eligibility.public_attribution.projection_version
            != validated.public_attribution.projection_version
            or eligibility.public_attribution.projection_fingerprint
            != validated.public_attribution.projection_fingerprint
            or eligibility.public_attribution.attribution_required
            != validated.public_attribution.attribution_required
            or eligibility.public_attribution.public_attribution
            != validated.public_attribution.public_attribution
        ):
            raise R7CandidateRegistrationError("attribution_projection_mismatch")

    async def _validate_object(self, *, key: str, validated: _ValidatedRegistration) -> None:
        command = validated.command
        try:
            metadata = await self._storage.head(key=key)
            body = await self._storage.get(key=key)
        except StorageNotFound as exc:
            raise R7CandidateRegistrationError("temporary_object_unavailable") from exc
        except StorageError as exc:
            raise R7CandidateRegistrationError("temporary_object_unavailable") from exc
        if hashlib.sha256(body).digest() != command.output_checksum:
            raise R7CandidateRegistrationError("output_checksum_mismatch")
        if metadata.byte_size != command.output_byte_size or len(body) != command.output_byte_size:
            raise R7CandidateRegistrationError("output_size_mismatch")
        try:
            processed = await asyncio.to_thread(
                process_image, body, command.output_media_type, self._settings
            )
        except ImageRejected as exc:
            code = (
                "output_media_type_mismatch"
                if exc.code in {"MEDIA_TYPE_MISMATCH", "MEDIA_UNSUPPORTED_FORMAT"}
                else "output_media_invalid"
            )
            raise R7CandidateRegistrationError(code) from exc
        if processed.detected_media_type != command.output_media_type.lower():
            raise R7CandidateRegistrationError("output_media_type_mismatch")
        if processed.width != validated.result_width or processed.height != validated.result_height:
            raise R7CandidateRegistrationError("output_dimensions_mismatch")

    async def _validate_temporary_or_resumable_object(
        self, validated: _ValidatedRegistration
    ) -> None:
        try:
            await self._validate_object(
                key=validated.plan.temporary_storage_key, validated=validated
            )
            return
        except R7CandidateRegistrationError as exc:
            if exc.code != "temporary_object_unavailable":
                raise
        operation = await self._operation(validated.plan.registration_id)
        if operation is None:
            raise R7CandidateRegistrationError("temporary_object_unavailable")
        await self._validate_object(key=validated.plan.quarantine_storage_key, validated=validated)

    async def _ensure_actor(self, session: AsyncSession, plan: _RegistrationPlan) -> None:
        actor_audit = _stable_uuid("audit:r7-orchestrator:candidate-registration")
        await session.execute(
            insert(R7OperationActor)
            .values(
                id=plan.actor_id,
                schema_version=1,
                actor_kind=R7ActorKind.SERVICE,
                authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
                user_id=None,
                non_user_identity=R7C_SERVICE_IDENTITY,
                operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                audit_correlation_id=actor_audit,
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
        actor = await session.get(R7OperationActor, plan.actor_id)
        if (
            actor is None
            or actor.actor_kind != R7ActorKind.SERVICE
            or actor.authority_kind != R7AuthorityKind.BOUNDED_SERVICE
            or actor.user_id is not None
            or actor.non_user_identity != R7C_SERVICE_IDENTITY
            or actor.operation_kind != R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION
            or actor.audit_correlation_id != actor_audit
        ):
            raise R7CandidateRegistrationError("registration_service_identity_invalid")

    async def _prepare(self, validated: _ValidatedRegistration) -> None:
        command, plan = validated.command, validated.plan

        async def operation(session: AsyncSession) -> None:
            await self._lock_fresh_mutation_boundary(session, validated)
            await self._ensure_actor(session, plan)
            values = {
                "id": plan.registration_id,
                "schema_version": 1,
                "job_id": command.job_id,
                "catalogue_item_id": command.catalogue_item_id,
                "external_result_id": command.external_result_id,
                "technical_qa_result_id": command.technical_qa_result_id,
                "factual_visual_qa_result_id": command.factual_visual_qa_result_id,
                "operation_version": command.operation_version,
                "subject_identity_version_id": command.subject_identity_version_id,
                "generation_packet_id": command.generation_packet_id,
                "render_attempt_id": command.render_attempt_id,
                "idempotency_key": command.idempotency_key,
                "expected_item_facts_fingerprint": command.expected_item_facts_fingerprint,
                "expected_output_checksum": command.output_checksum,
                "rights_set_fingerprint": command.rights_set_fingerprint,
                "qa_set_fingerprint": command.qa_set_fingerprint,
                "attribution_projection_version": validated.public_attribution.projection_version,
                "attribution_projection_fingerprint": (
                    validated.public_attribution.projection_fingerprint
                ),
                "attribution_required": validated.public_attribution.attribution_required,
                "public_attribution": validated.public_attribution.public_attribution,
                "expected_byte_size": command.output_byte_size,
                "expected_media_type": command.output_media_type.lower(),
                "content_kind": command.content_kind,
                "prototype_granularity": command.prototype_granularity,
                "temporary_receipt_fingerprint": plan.receipt_fingerprint,
                "temporary_storage_key": plan.temporary_storage_key,
                "intended_quarantine_storage_key": plan.quarantine_storage_key,
                "intended_catalogue_media_id": plan.catalogue_media_id,
                "intended_processing_job_id": plan.processing_job_id,
                "state": R7RegistrationState.PREPARED,
                "lock_version": 1,
                "request_fingerprint": plan.request_fingerprint,
                "authorization_reference": plan.authorization_reference,
                "created_by_actor_id": plan.actor_id,
                "audit_correlation_id": _stable_uuid(
                    f"audit:registration:{plan.registration_id}:prepared"
                ),
            }
            created = (
                await session.execute(
                    insert(R7CandidateRegistrationOperation)
                    .values(**values)
                    .on_conflict_do_nothing()
                    .returning(R7CandidateRegistrationOperation.id)
                )
            ).scalar_one_or_none()
            row = await session.scalar(
                select(R7CandidateRegistrationOperation)
                .where(R7CandidateRegistrationOperation.idempotency_key == command.idempotency_key)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None:
                duplicate = await session.scalar(
                    select(R7CandidateRegistrationOperation.id).where(
                        R7CandidateRegistrationOperation.catalogue_item_id
                        == command.catalogue_item_id,
                        R7CandidateRegistrationOperation.expected_output_checksum
                        == command.output_checksum,
                        R7CandidateRegistrationOperation.operation_version.in_(
                            ("r7c-registration-v1", R7C_REGISTRATION_VERSION)
                        ),
                    )
                )
                if duplicate is not None:
                    raise R7CandidateRegistrationError("output_already_registered")
                raise R7CandidateRegistrationError("registration_create_conflict")
            if created is None and not self._operation_is_exact(row, validated):
                raise R7CandidateRegistrationError("idempotency_conflict")
            await self._record_stage_in_session(
                session,
                plan,
                event_type="prepared",
                outcome_code="registration_prepared",
            )

        await self._run_db(operation)

    @staticmethod
    def _operation_is_exact(
        row: R7CandidateRegistrationOperation, validated: _ValidatedRegistration
    ) -> bool:
        command, plan = validated.command, validated.plan
        return (
            row.id == plan.registration_id
            and row.job_id == command.job_id
            and row.catalogue_item_id == command.catalogue_item_id
            and row.external_result_id == command.external_result_id
            and row.technical_qa_result_id == command.technical_qa_result_id
            and row.factual_visual_qa_result_id == command.factual_visual_qa_result_id
            and row.operation_version == command.operation_version
            and row.subject_identity_version_id == command.subject_identity_version_id
            and row.generation_packet_id == command.generation_packet_id
            and row.render_attempt_id == command.render_attempt_id
            and row.expected_item_facts_fingerprint == command.expected_item_facts_fingerprint
            and row.expected_output_checksum == command.output_checksum
            and row.rights_set_fingerprint == command.rights_set_fingerprint
            and row.qa_set_fingerprint == command.qa_set_fingerprint
            and row.attribution_projection_version
            == validated.public_attribution.projection_version
            and row.attribution_projection_fingerprint
            == validated.public_attribution.projection_fingerprint
            and row.attribution_required == validated.public_attribution.attribution_required
            and row.public_attribution == validated.public_attribution.public_attribution
            and row.expected_byte_size == command.output_byte_size
            and row.expected_media_type == command.output_media_type.lower()
            and row.content_kind == command.content_kind
            and row.prototype_granularity == command.prototype_granularity
            and row.temporary_receipt_fingerprint == plan.receipt_fingerprint
            and row.temporary_storage_key == plan.temporary_storage_key
            and row.intended_quarantine_storage_key == plan.quarantine_storage_key
            and row.intended_catalogue_media_id == plan.catalogue_media_id
            and row.intended_processing_job_id == plan.processing_job_id
            and row.request_fingerprint == plan.request_fingerprint
            and row.authorization_reference == plan.authorization_reference
            and row.created_by_actor_id == plan.actor_id
        )

    async def _transition_to_registering(self, validated: _ValidatedRegistration) -> None:
        plan = validated.plan

        async def operation(session: AsyncSession) -> None:
            await self._lock_fresh_mutation_boundary(session, validated)
            row = await session.scalar(
                select(R7CandidateRegistrationOperation)
                .where(R7CandidateRegistrationOperation.id == plan.registration_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None:
                raise R7CandidateRegistrationError("registration_missing")
            if row.state in {R7RegistrationState.REGISTERING, R7RegistrationState.REGISTERED}:
                return
            if row.state != R7RegistrationState.PREPARED or row.lock_version != 1:
                raise R7CandidateRegistrationError("registration_state_conflict")
            actor = await session.get(R7OperationActor, plan.actor_id)
            if actor is None:
                raise R7CandidateRegistrationError("registration_service_identity_invalid")
            await self._repository.transition(
                session,
                actor=actor,
                request=R7OperationRequest(
                    operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                    job_id=row.job_id,
                    resource_kind=R7ResourceKind.CANDIDATE_REGISTRATION,
                    resource_id=row.id,
                    expected_state=R7RegistrationState.PREPARED,
                    target_state=R7RegistrationState.REGISTERING,
                    expected_version=1,
                    idempotency_key=_stable_uuid(f"transition:{row.id}:registering"),
                    request_fingerprint=canonical_sha256(
                        {"registration_id": str(row.id), "target": "registering"}
                    ),
                    authorization_reference=plan.authorization_reference,
                    audit_correlation_id=_stable_uuid(f"audit:registration:{row.id}:registering"),
                ),
            )

        await self._run_db(operation)

    async def _copy_and_verify(self, validated: _ValidatedRegistration) -> None:
        plan = validated.plan
        try:
            await self._validate_object(key=plan.quarantine_storage_key, validated=validated)
            return
        except R7CandidateRegistrationError as exc:
            if exc.code != "temporary_object_unavailable":
                raise R7CandidateRegistrationError("quarantine_object_mismatch") from exc
        await self._validate_object(key=plan.temporary_storage_key, validated=validated)
        try:
            await self._storage.copy(
                source_key=plan.temporary_storage_key,
                destination_key=plan.quarantine_storage_key,
            )
        except StorageError as exc:
            raise R7CandidateRegistrationError("quarantine_copy_failed") from exc
        try:
            await self._validate_object(key=plan.quarantine_storage_key, validated=validated)
        except R7CandidateRegistrationError as exc:
            raise R7CandidateRegistrationError("quarantine_copy_failed") from exc

    async def _commit_media_and_job(self, validated: _ValidatedRegistration) -> None:
        command, plan = validated.command, validated.plan

        async def operation(session: AsyncSession) -> None:
            await self._lock_fresh_mutation_boundary(session, validated)
            registration = await session.scalar(
                select(R7CandidateRegistrationOperation)
                .where(R7CandidateRegistrationOperation.id == plan.registration_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if registration is None or registration.state not in {
                R7RegistrationState.REGISTERING,
                R7RegistrationState.REGISTERED,
            }:
                raise R7CandidateRegistrationError("registration_state_conflict")
            media = await session.get(CatalogueMedia, plan.catalogue_media_id)
            job = await session.get(BackgroundJob, plan.processing_job_id)
            if (media is None) != (job is None):
                raise R7CandidateRegistrationError("registration_commit_incomplete")
            if media is None and job is None:
                now = utcnow()
                max_sort = await session.scalar(
                    select(func.max(CatalogueMedia.sort_order)).where(
                        CatalogueMedia.catalogue_item_id == command.catalogue_item_id
                    )
                )
                suffix = {
                    "image/jpeg": "jpg",
                    "image/png": "png",
                    "image/webp": "webp",
                    "image/heic": "heic",
                    "image/heif": "heif",
                }[command.output_media_type.lower()]
                media = CatalogueMedia(
                    id=plan.catalogue_media_id,
                    catalogue_item_id=command.catalogue_item_id,
                    original_target_catalogue_item_id=command.catalogue_item_id,
                    # This is a bounded-service action, never an Owner impersonation. Exact
                    # human authorization remains protected in the R7 evidence graph.
                    submitter_user_id=None,
                    quarantine_storage_key=plan.quarantine_storage_key,
                    original_filename=f"r7-{command.external_result_id}.{suffix}",
                    declared_media_type=command.output_media_type.lower(),
                    byte_size=command.output_byte_size,
                    processing_status=CatalogueMediaStatus.QUARANTINED,
                    media_type=None,
                    content_kind=command.content_kind,
                    prototype_granularity=command.prototype_granularity,
                    rights_basis="generated",
                    rights_declaration_version=RIGHTS_DECLARATION_VERSION,
                    rights_declared_at=now,
                    rights_confirmed=True,
                    evidence_note=(
                        f"R7 registration {plan.registration_id}; protected provenance retained "
                        "in the R7 evidence graph."
                    ),
                    attribution_required=validated.public_attribution.attribution_required,
                    public_attribution=validated.public_attribution.public_attribution,
                    sort_order=int(max_sort if max_sort is not None else -1) + 1,
                    is_primary=False,
                    upload_expires_at=now
                    + timedelta(hours=self._settings.media_upload_expiry_hours),
                )
                job = enqueue_catalogue_media_processing(
                    session,
                    media_id=plan.catalogue_media_id,
                    settings=self._settings,
                    submitter_user_id=None,
                    storage_namespace_id=plan.actor_id,
                    job_id=plan.processing_job_id,
                    run_after=now,
                )
                session.add(media)
                await session.flush([media, job])
            if media is None or job is None:  # pragma: no cover - guarded by paired shape above
                raise R7CandidateRegistrationError("registration_commit_incomplete")
            self._verify_committed_resources(
                media,
                job,
                plan,
                command,
                validated.public_attribution,
            )
            await self._record_stage_in_session(
                session,
                plan,
                event_type="media_committed",
                outcome_code="media_and_processing_job_committed",
                catalogue_media_id=media.id,
                processing_job_id=job.id,
            )
            await self._checkpoint_at("after_media_commit_before_registered")
            if registration.state == R7RegistrationState.REGISTERED:
                if registration.catalogue_media_id != plan.catalogue_media_id:
                    raise R7CandidateRegistrationError("registration_state_conflict")
            else:
                if (
                    registration.state != R7RegistrationState.REGISTERING
                    or registration.lock_version != 2
                ):
                    raise R7CandidateRegistrationError("registration_state_conflict")
                actor = await session.get(R7OperationActor, plan.actor_id)
                if actor is None:
                    raise R7CandidateRegistrationError("registration_service_identity_invalid")
                await self._repository.transition(
                    session,
                    actor=actor,
                    request=R7OperationRequest(
                        operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                        job_id=registration.job_id,
                        resource_kind=R7ResourceKind.CANDIDATE_REGISTRATION,
                        resource_id=registration.id,
                        expected_state=R7RegistrationState.REGISTERING,
                        target_state=R7RegistrationState.REGISTERED,
                        expected_version=2,
                        idempotency_key=_stable_uuid(f"transition:{registration.id}:registered"),
                        request_fingerprint=canonical_sha256(
                            {
                                "registration_id": str(registration.id),
                                "target": "registered",
                            }
                        ),
                        authorization_reference=plan.authorization_reference,
                        audit_correlation_id=_stable_uuid(
                            f"audit:registration:{registration.id}:registered"
                        ),
                        outcome=R7CandidateRegistrationOutcome(
                            catalogue_media_id=plan.catalogue_media_id
                        ),
                    ),
                )
            await self._record_stage_in_session(
                session,
                plan,
                event_type="registered",
                outcome_code="registration_registered",
                catalogue_media_id=plan.catalogue_media_id,
                processing_job_id=plan.processing_job_id,
            )

        await self._run_db(operation)

    def _verify_committed_resources(
        self,
        media: CatalogueMedia,
        job: BackgroundJob,
        plan: _RegistrationPlan,
        command: R7CandidateRegistrationCommand,
        public_attribution: R7PublicAttributionProjection,
    ) -> None:
        if (
            media.id != plan.catalogue_media_id
            or media.catalogue_item_id != command.catalogue_item_id
            or media.original_target_catalogue_item_id != command.catalogue_item_id
            or media.submitter_user_id is not None
            or media.quarantine_storage_key != plan.quarantine_storage_key
            or media.declared_media_type != command.output_media_type.lower()
            or media.content_kind != command.content_kind
            or media.prototype_granularity != command.prototype_granularity
            or media.rights_basis != "generated"
            or not media.rights_confirmed
            or media.attribution_required != public_attribution.attribution_required
            or media.public_attribution != public_attribution.public_attribution
            or media.is_primary
            or job.id != plan.processing_job_id
            or job.kind != "process_catalogue_media"
            or job.idempotency_key != f"catalogue-media-process:{plan.catalogue_media_id}"
            or job.payload_encrypted is None
        ):
            raise R7CandidateRegistrationError("registration_commit_conflict")
        try:
            payload = decrypt_job_payload(
                job.payload_encrypted, job_id=str(job.id), settings=self._settings
            )
        except ValueError as exc:
            raise R7CandidateRegistrationError("registration_commit_conflict") from exc
        if payload != {
            "catalogue_media_id": str(plan.catalogue_media_id),
            "storage_namespace_id": str(plan.actor_id),
            "submitter_user_id": None,
        }:
            raise R7CandidateRegistrationError("registration_commit_conflict")

    async def _delete_temporary_source(self, plan: _RegistrationPlan) -> None:
        try:
            await self._storage.delete(key=plan.temporary_storage_key)
        except StorageError as exc:
            await self._record_stage(
                plan,
                event_type="cleanup_required",
                outcome_code="temporary_source_delete_failed",
                catalogue_media_id=plan.catalogue_media_id,
                processing_job_id=plan.processing_job_id,
            )
            raise R7CandidateRegistrationError("temporary_cleanup_required") from exc
        await self._record_stage(
            plan,
            event_type="source_deleted",
            outcome_code="temporary_source_deleted",
            catalogue_media_id=plan.catalogue_media_id,
            processing_job_id=plan.processing_job_id,
        )

    async def _compensate_invalidated_registration(
        self,
        plan: _RegistrationPlan,
        failure_code: str,
    ) -> None:
        """Delete only this operation's exact uncommitted objects and close its FSM state."""

        async with self._sessions() as session:
            operation = await session.get(R7CandidateRegistrationOperation, plan.registration_id)
            media = await session.get(CatalogueMedia, plan.catalogue_media_id)
            job = await session.get(BackgroundJob, plan.processing_job_id)
        if operation is None or media is not None or job is not None:
            return

        cleanup_failed = False
        for key in (plan.quarantine_storage_key, plan.temporary_storage_key):
            try:
                await self._storage.delete(key=key)
            except StorageError:
                cleanup_failed = True

        target = (
            R7RegistrationState.CLEANUP_REQUIRED if cleanup_failed else R7RegistrationState.FAILED
        )

        async def transition(session: AsyncSession) -> None:
            await self._lock_parent_job(session, plan.job_id)
            row = await session.scalar(
                select(R7CandidateRegistrationOperation)
                .where(R7CandidateRegistrationOperation.id == plan.registration_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None or row.state in {
                R7RegistrationState.FAILED,
                R7RegistrationState.CLEANUP_REQUIRED,
            }:
                return
            if row.state != R7RegistrationState.REGISTERING or row.lock_version != 2:
                raise R7CandidateRegistrationError("registration_state_conflict")
            actor = await session.get(R7OperationActor, plan.actor_id)
            if actor is None:
                raise R7CandidateRegistrationError("registration_service_identity_invalid")
            await self._repository.transition(
                session,
                actor=actor,
                request=R7OperationRequest(
                    operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                    job_id=row.job_id,
                    resource_kind=R7ResourceKind.CANDIDATE_REGISTRATION,
                    resource_id=row.id,
                    expected_state=R7RegistrationState.REGISTERING,
                    target_state=target,
                    expected_version=2,
                    idempotency_key=_stable_uuid(f"transition:{row.id}:{target}:{failure_code}"),
                    request_fingerprint=canonical_sha256(
                        {
                            "failure_code": failure_code,
                            "registration_id": str(row.id),
                            "target": target,
                        }
                    ),
                    authorization_reference=plan.authorization_reference,
                    audit_correlation_id=_stable_uuid(
                        f"audit:registration:{row.id}:{target}:{failure_code}"
                    ),
                    failure_code=failure_code,
                ),
            )
            if target == R7RegistrationState.CLEANUP_REQUIRED:
                await self._record_stage_in_session(
                    session,
                    plan,
                    event_type="cleanup_required",
                    outcome_code="precommit_exact_cleanup_failed",
                )

        try:
            await self._run_db(transition)
        except DBAPIError, R7CandidateRegistrationError, R7FoundationError:
            if cleanup_failed:
                await self._record_stage(
                    plan,
                    event_type="cleanup_required",
                    outcome_code="precommit_exact_cleanup_failed",
                )

    async def _record_stage(
        self,
        plan: _RegistrationPlan,
        *,
        event_type: str,
        outcome_code: str,
        catalogue_media_id: UUID | None = None,
        processing_job_id: UUID | None = None,
    ) -> None:
        async def operation(session: AsyncSession) -> None:
            await self._lock_parent_job(session, plan.job_id)
            await self._record_stage_in_session(
                session,
                plan,
                event_type=event_type,
                outcome_code=outcome_code,
                catalogue_media_id=catalogue_media_id,
                processing_job_id=processing_job_id,
            )

        await self._run_db(operation)

    async def _record_stage_in_session(
        self,
        session: AsyncSession,
        plan: _RegistrationPlan,
        *,
        event_type: str,
        outcome_code: str,
        catalogue_media_id: UUID | None = None,
        processing_job_id: UUID | None = None,
    ) -> None:
        if event_type not in R7C_STAGE_TYPES:
            raise R7CandidateRegistrationError("registration_stage_invalid")
        event_id = _stable_uuid(f"stage:{plan.registration_id}:{event_type}")
        correlation_id = _stable_uuid(f"audit:stage:{plan.registration_id}:{event_type}")
        fingerprint = canonical_sha256(
            {
                "catalogue_media_id": (
                    str(catalogue_media_id) if catalogue_media_id is not None else None
                ),
                "event_type": event_type,
                "outcome_code": outcome_code,
                "processing_job_id": (
                    str(processing_job_id) if processing_job_id is not None else None
                ),
                "registration_id": str(plan.registration_id),
                "version": 1,
            }
        )
        await session.execute(
            insert(R7CandidateRegistrationStageEvent)
            .values(
                id=event_id,
                schema_version=1,
                candidate_registration_id=plan.registration_id,
                job_id=plan.job_id,
                event_type=event_type,
                event_fingerprint=fingerprint,
                outcome_code=outcome_code,
                catalogue_media_id=catalogue_media_id,
                processing_job_id=processing_job_id,
                created_by_actor_id=plan.actor_id,
                audit_correlation_id=correlation_id,
            )
            # Concurrent replays can conflict on either the deterministic primary
            # key or the registration/stage pair. Only an exact replay succeeds.
            .on_conflict_do_nothing()
        )
        row = await session.get(R7CandidateRegistrationStageEvent, event_id)
        if (
            row is None
            or row.schema_version != 1
            or row.candidate_registration_id != plan.registration_id
            or row.job_id != plan.job_id
            or row.event_type != event_type
            or row.event_fingerprint != fingerprint
            or row.outcome_code != outcome_code
            or row.catalogue_media_id != catalogue_media_id
            or row.processing_job_id != processing_job_id
            or row.created_by_actor_id != plan.actor_id
            or row.audit_correlation_id != correlation_id
        ):
            raise R7CandidateRegistrationError("registration_stage_conflict")

    async def _operation(self, registration_id: UUID) -> R7CandidateRegistrationOperation | None:
        async with self._sessions() as session:
            return await session.get(R7CandidateRegistrationOperation, registration_id)

    async def _registered_result(
        self, plan: _RegistrationPlan
    ) -> R7CandidateRegistrationResult | None:
        operation = await self._operation(plan.registration_id)
        if operation is None or operation.state != R7RegistrationState.REGISTERED:
            return None
        if operation.catalogue_media_id != plan.catalogue_media_id:
            raise R7CandidateRegistrationError("registration_state_conflict")
        return await self._result(plan)

    async def _result(self, plan: _RegistrationPlan) -> R7CandidateRegistrationResult:
        async with self._sessions() as session:
            operation = await session.get(R7CandidateRegistrationOperation, plan.registration_id)
            media = await session.get(CatalogueMedia, plan.catalogue_media_id)
            job = await session.get(BackgroundJob, plan.processing_job_id)
            if (
                operation is None
                or operation.state != R7RegistrationState.REGISTERED
                or operation.catalogue_media_id != plan.catalogue_media_id
                or media is None
                or job is None
                or operation.attribution_projection_version is None
                or operation.attribution_projection_fingerprint is None
                or operation.attribution_required is None
                or media.attribution_required != operation.attribution_required
                or media.public_attribution != operation.public_attribution
            ):
                raise R7CandidateRegistrationError("registration_result_incomplete")
            return R7CandidateRegistrationResult(
                registration_id=operation.id,
                catalogue_media_id=media.id,
                processing_job_id=job.id,
                registration_state=operation.state,
                processing_state=media.processing_status,
            )
