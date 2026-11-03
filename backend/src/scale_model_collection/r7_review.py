"""Canonical R7 human-review context and append-only Reviewer recommendations.

R7F deliberately converges on the ordinary ``CatalogueMedia`` moderation boundary.  This module
adds advisory evidence only; it never approves, rejects, selects, decides suitability, publishes,
or mutates storage.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import exists, func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media import catalogue_media_keys, review_fingerprint
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    User,
    UserStatus,
)
from scale_model_collection.r7_candidate_registration import (
    R7C_REGISTRATION_VERSION,
    r7_qa_set_fingerprint,
    r7_rights_set_fingerprint,
)
from scale_model_collection.r7_media_recovery import canonical_sha256
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7ReviewerRecommendation,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7EligibilityError,
    R7PacketEligibility,
    validate_r7_packet_eligibility,
)
from scale_model_collection.storage import ObjectStorage, StorageError

R7_REVIEW_CONTEXT_VERSION = "r7-review-context-v1"
R7_ACTIONABLE_REGISTRATION_VERSION = R7C_REGISTRATION_VERSION
R7_RECOMMENDATION_OUTCOMES = frozenset(
    {"recommend_approve", "recommend_reject", "needs_owner_review"}
)
_ACTIONABLE_MEDIA_STATES = frozenset({CatalogueMediaStatus.PENDING_REVIEW})
_VISIBLE_MEDIA_STATES = frozenset(
    {
        CatalogueMediaStatus.PENDING_REVIEW,
        CatalogueMediaStatus.APPROVED,
        CatalogueMediaStatus.REJECTED,
    }
)


class R7ReviewError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class R7ReviewContext:
    registration: R7CandidateRegistrationOperation
    job: R7MediaRecoveryJob
    item: CatalogueItem
    subject: R7SubjectIdentityVersion
    packet: R7GenerationPacket
    attempt: R7RenderAttempt
    result: R7ExternalResultReceipt
    technical_qa: R7TechnicalQaResult
    factual_qa: R7FactualVisualQaResult
    media: CatalogueMedia
    derivatives: tuple[CatalogueMediaDerivative, ...]
    eligibility: R7PacketEligibility
    fingerprint: bytes

    @property
    def actionable(self) -> bool:
        return self.media.processing_status in _ACTIONABLE_MEDIA_STATES


@dataclass(frozen=True, slots=True)
class R7HistoricalReviewContext:
    """Sanitized recorded context for a terminal human decision.

    This projection intentionally does not prove current actionability.  It reads only the exact
    registration links and retained moderation facts, so later parent-job state or preview cleanup
    cannot rewrite or hide an already recorded decision.
    """

    registration: R7CandidateRegistrationOperation
    job: R7MediaRecoveryJob
    item: CatalogueItem
    technical_qa: R7TechnicalQaResult
    factual_qa: R7FactualVisualQaResult
    media: CatalogueMedia
    derivatives: tuple[CatalogueMediaDerivative, ...]
    reference_count: int


@dataclass(frozen=True, slots=True)
class R7RecommendationResult:
    recommendation: R7ReviewerRecommendation
    replayed: bool


def normalize_recommendation_reason(value: str) -> str:
    """Return compact display text while rejecting hidden control data."""

    if not isinstance(value, str):
        raise R7ReviewError("recommendation_reason_invalid")
    for character in value:
        category = unicodedata.category(character)
        if category in {"Cf", "Cs"} or (category == "Cc" and character not in {"\r", "\n", "\t"}):
            raise R7ReviewError("recommendation_reason_invalid")
    normalized = re.sub(r"\s+", " ", value).strip()
    if not normalized or len(normalized) > 1000:
        raise R7ReviewError("recommendation_reason_invalid")
    return normalized


def validate_recommendation_outcome(value: str) -> str:
    if value not in R7_RECOMMENDATION_OUTCOMES:
        raise R7ReviewError("recommendation_outcome_invalid")
    return value


def _review_error(exc: R7EligibilityError) -> R7ReviewError:
    mapping = {
        "parent_job_phase_denied": "review_parent_state_invalid",
        "resource_scope_denied": "review_scope_invalid",
        "qa_not_current": "review_qa_stale",
    }
    return R7ReviewError(mapping.get(exc.code, f"review_{exc.code}"))


async def _row(
    session: AsyncSession,
    model: type[Any],
    identity: UUID,
    *,
    lock: bool,
) -> Any | None:
    statement = select(model).where(model.id == identity)
    if lock:
        statement = statement.with_for_update()
    return await session.scalar(statement.execution_options(populate_existing=True))


async def assert_fresh_r7_user_authority(
    session: AsyncSession,
    *,
    user_id: UUID,
    authority: Literal["reviewer", "owner"],
) -> User:
    """Refresh and lock the mutation actor before any target or replay lookup."""

    user = await session.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    allowed = (
        user is not None
        and user.status == UserStatus.ACTIVE
        and user.deleted_at is None
        and (
            (authority == "reviewer" and user.is_catalogue_reviewer)
            or (authority == "owner" and user.is_owner_admin)
        )
    )
    if not allowed:
        raise R7ReviewError(f"{authority}_authority_denied")
    return cast(User, user)


async def build_r7_review_context(
    session: AsyncSession,
    *,
    registration_id: UUID,
    lock: bool = False,
    require_actionable: bool = False,
) -> R7ReviewContext:
    """Re-prove the exact R7E/R7C graph and recorded CatalogueMedia metadata.

    The parent registration is the serialization boundary.  Mutation callers request a row lock;
    shared R7E eligibility then locks the parent job, Owner, Item, packet and evidence graph.
    """

    registration = await _row(session, R7CandidateRegistrationOperation, registration_id, lock=lock)
    if not isinstance(registration, R7CandidateRegistrationOperation):
        raise R7ReviewError("review_not_found")
    if registration.operation_version != R7_ACTIONABLE_REGISTRATION_VERSION:
        raise R7ReviewError("review_registration_version_denied")
    if (
        registration.state != "registered"
        or registration.catalogue_media_id is None
        or registration.subject_identity_version_id is None
        or registration.generation_packet_id is None
        or registration.render_attempt_id is None
        or registration.attribution_projection_fingerprint is None
        or registration.attribution_projection_version is None
        or registration.attribution_required is None
    ):
        raise R7ReviewError("review_registration_incomplete")

    job = await _row(session, R7MediaRecoveryJob, registration.job_id, lock=lock)
    item = await _row(session, CatalogueItem, registration.catalogue_item_id, lock=lock)
    subject = await _row(
        session,
        R7SubjectIdentityVersion,
        registration.subject_identity_version_id,
        lock=lock,
    )
    packet = await _row(session, R7GenerationPacket, registration.generation_packet_id, lock=lock)
    attempt = await _row(session, R7RenderAttempt, registration.render_attempt_id, lock=lock)
    result = await _row(
        session, R7ExternalResultReceipt, registration.external_result_id, lock=lock
    )
    technical = await _row(
        session, R7TechnicalQaResult, registration.technical_qa_result_id, lock=lock
    )
    factual = await _row(
        session, R7FactualVisualQaResult, registration.factual_visual_qa_result_id, lock=lock
    )
    media = await _row(session, CatalogueMedia, registration.catalogue_media_id, lock=lock)
    if not all(
        (
            isinstance(job, R7MediaRecoveryJob),
            isinstance(item, CatalogueItem),
            isinstance(subject, R7SubjectIdentityVersion),
            isinstance(packet, R7GenerationPacket),
            isinstance(attempt, R7RenderAttempt),
            isinstance(result, R7ExternalResultReceipt),
            isinstance(technical, R7TechnicalQaResult),
            isinstance(factual, R7FactualVisualQaResult),
            isinstance(media, CatalogueMedia),
        )
    ):
        raise R7ReviewError("review_scope_invalid")
    job = cast(R7MediaRecoveryJob, job)
    item = cast(CatalogueItem, item)
    subject = cast(R7SubjectIdentityVersion, subject)
    packet = cast(R7GenerationPacket, packet)
    attempt = cast(R7RenderAttempt, attempt)
    result = cast(R7ExternalResultReceipt, result)
    technical = cast(R7TechnicalQaResult, technical)
    factual = cast(R7FactualVisualQaResult, factual)
    media = cast(CatalogueMedia, media)

    if (
        registration.job_id != job.id
        or registration.catalogue_item_id != item.id
        or registration.catalogue_media_id != media.id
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
        raise R7ReviewError("review_scope_invalid")

    try:
        eligibility = await validate_r7_packet_eligibility(
            session,
            job_id=job.id,
            packet_id=packet.id,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            external_result_id=result.id,
            lock=lock,
        )
    except R7EligibilityError as exc:
        raise _review_error(exc) from exc

    current_rights = r7_rights_set_fingerprint(
        [
            (
                ordinal,
                source.id,
                source.reference_record_checksum,
                rights.id,
                rights.disposition_fingerprint,
            )
            for ordinal, source, rights in eligibility.reference_rows
        ]
    )
    current_qa = r7_qa_set_fingerprint(
        technical_qa_result_id=technical.id,
        technical_outcome=technical.outcome,
        technical_evidence_checksum=technical.evidence_checksum,
        factual_visual_qa_result_id=factual.id,
        factual_outcome=factual.outcome,
        factual_evidence_checksum=factual.evidence_checksum,
    )
    current_item_facts = item_facts_fingerprint(item)
    if (
        current_rights != registration.rights_set_fingerprint
        or current_rights != packet.reference_set_fingerprint
        or current_rights != eligibility.public_attribution.rights_set_fingerprint
        or current_qa != registration.qa_set_fingerprint
        or current_item_facts != registration.expected_item_facts_fingerprint
        or current_item_facts != job.expected_item_facts_fingerprint
        or current_item_facts != subject.facts_fingerprint
        or result.output_checksum != registration.expected_output_checksum
        or result.byte_size != registration.expected_byte_size
        or result.media_type.lower() != (registration.expected_media_type or "").lower()
        or technical.result_checksum != registration.expected_output_checksum
        or factual.result_checksum != registration.expected_output_checksum
        or eligibility.public_attribution.projection_version
        != registration.attribution_projection_version
        or eligibility.public_attribution.projection_fingerprint
        != registration.attribution_projection_fingerprint
        or eligibility.public_attribution.attribution_required != registration.attribution_required
        or eligibility.public_attribution.public_attribution != registration.public_attribution
    ):
        raise R7ReviewError("review_evidence_stale")

    expected_media_fingerprint = review_fingerprint(media)
    if (
        media.catalogue_item_id != item.id
        or media.original_target_catalogue_item_id != item.id
        or media.content_sha256 != registration.expected_output_checksum
        or media.byte_size != registration.expected_byte_size
        or media.detected_media_type != registration.expected_media_type
        or media.content_kind != registration.content_kind
        or media.prototype_granularity != registration.prototype_granularity
        or media.review_fingerprint != expected_media_fingerprint
        or media.attribution_required != registration.attribution_required
        or media.public_attribution != registration.public_attribution
        or media.processing_status not in _VISIBLE_MEDIA_STATES
    ):
        raise R7ReviewError("review_media_stale")
    if require_actionable and media.processing_status not in _ACTIONABLE_MEDIA_STATES:
        raise R7ReviewError("review_not_pending")

    derivative_statement = (
        select(CatalogueMediaDerivative)
        .where(CatalogueMediaDerivative.catalogue_media_id == media.id)
        .order_by(CatalogueMediaDerivative.kind, CatalogueMediaDerivative.id)
    )
    if lock:
        derivative_statement = derivative_statement.with_for_update()
    derivatives = tuple(await session.scalars(derivative_statement))
    if {value.kind for value in derivatives} != {"thumbnail", "gallery", "detail"}:
        raise R7ReviewError("review_derivatives_incomplete")

    context_fingerprint = canonical_sha256(
        {
            "attempt": {
                "id": str(attempt.id),
                "packet_checksum": attempt.packet_checksum.hex(),
                "state": attempt.state,
            },
            "derivatives": [
                {
                    "byte_size": value.byte_size,
                    "height": value.height,
                    "id": str(value.id),
                    "kind": value.kind,
                    "media_type": value.media_type,
                    "storage_key_sha256": canonical_sha256(value.storage_key).hex(),
                    "width": value.width,
                }
                for value in derivatives
            ],
            "factual_qa": {
                "evidence_checksum": factual.evidence_checksum.hex(),
                "id": str(factual.id),
                "outcome": factual.outcome,
            },
            "item": {
                "facts_fingerprint": current_item_facts.hex(),
                "id": str(item.id),
            },
            "job": str(job.id),
            "media": {
                "content_sha256": media.content_sha256.hex() if media.content_sha256 else None,
                "id": str(media.id),
                "review_fingerprint": expected_media_fingerprint.hex(),
            },
            "packet": {
                "checksum": packet.packet_checksum.hex(),
                "id": str(packet.id),
                "reference_set_fingerprint": current_rights.hex(),
            },
            "public_attribution": {
                "fingerprint": eligibility.public_attribution.projection_fingerprint.hex(),
                "required": eligibility.public_attribution.attribution_required,
                "text": eligibility.public_attribution.public_attribution,
                "version": eligibility.public_attribution.projection_version,
            },
            "registration": {
                "id": str(registration.id),
                "request_fingerprint": registration.request_fingerprint.hex(),
                "version": registration.operation_version,
            },
            "result": {
                "byte_size": result.byte_size,
                "checksum": result.output_checksum.hex(),
                "id": str(result.id),
                "media_type": result.media_type,
                "state": result.state,
            },
            "subject": {
                "fingerprint": subject.identity_fingerprint.hex(),
                "id": str(subject.id),
            },
            "technical_qa": {
                "evidence_checksum": technical.evidence_checksum.hex(),
                "id": str(technical.id),
                "outcome": technical.outcome,
            },
            "version": R7_REVIEW_CONTEXT_VERSION,
        }
    )
    return R7ReviewContext(
        registration=registration,
        job=job,
        item=item,
        subject=subject,
        packet=packet,
        attempt=attempt,
        result=result,
        technical_qa=technical,
        factual_qa=factual,
        media=media,
        derivatives=derivatives,
        eligibility=eligibility,
        fingerprint=context_fingerprint,
    )


async def verify_r7_candidate_objects(
    context: R7ReviewContext,
    *,
    storage: ObjectStorage,
    settings: Settings,
) -> None:
    """Verify exact recorded objects against the ordinary deterministic media processor.

    The caller already holds the registration/graph locks.  Only the four exact recorded keys are
    read; no bucket or prefix enumeration is permitted.  Any unavailable, malformed or changed
    object is collapsed to one non-disclosing stale code.
    """

    media = context.media
    if media.original_storage_key is None:
        raise R7ReviewError("review_object_integrity_stale")
    _quarantine, expected_original, expected_derivatives = catalogue_media_keys(
        media.id, context.registration.created_by_actor_id
    )
    derivative_by_kind = {row.kind: row for row in context.derivatives}
    if (
        media.original_storage_key != expected_original
        or set(derivative_by_kind) != set(expected_derivatives)
        or any(
            derivative_by_kind[kind].storage_key != key
            for kind, key in expected_derivatives.items()
        )
    ):
        raise R7ReviewError("review_object_integrity_stale")

    try:
        original_head, original = await asyncio.gather(
            storage.head(key=media.original_storage_key),
            storage.get(key=media.original_storage_key),
        )
        processed = await asyncio.to_thread(
            process_image,
            original,
            media.declared_media_type,
            settings,
        )
        if (
            hashlib.sha256(original).digest() != media.content_sha256
            or hashlib.sha256(original).digest() != context.registration.expected_output_checksum
            or hashlib.sha256(original).digest() != context.result.output_checksum
            or len(original) != media.byte_size
            or len(original) != context.registration.expected_byte_size
            or len(original) != context.result.byte_size
            or original_head.byte_size != len(original)
            or (
                original_head.content_type is not None
                and original_head.content_type.lower() != processed.detected_media_type
            )
            or processed.detected_media_type != media.detected_media_type
            or processed.detected_media_type != context.registration.expected_media_type
            or processed.detected_media_type != context.result.media_type.lower()
            or processed.width != media.width
            or processed.height != media.height
        ):
            raise R7ReviewError("review_object_integrity_stale")

        generated_by_kind = {row.kind: row for row in processed.derivatives}
        for kind in ("thumbnail", "gallery", "detail"):
            stored = derivative_by_kind[kind]
            generated = generated_by_kind[kind]
            head, actual = await asyncio.gather(
                storage.head(key=stored.storage_key),
                storage.get(key=stored.storage_key),
            )
            if (
                actual != generated.body
                or len(actual) != stored.byte_size
                or head.byte_size != len(actual)
                or stored.media_type != generated.media_type
                or (
                    head.content_type is not None
                    and head.content_type.lower() != generated.media_type
                )
                or stored.width != generated.width
                or stored.height != generated.height
            ):
                raise R7ReviewError("review_object_integrity_stale")
    except (ImageRejected, StorageError) as exc:
        raise R7ReviewError("review_object_integrity_stale") from exc


async def build_r7_historical_review_context(
    session: AsyncSession,
    *,
    registration_id: UUID,
) -> R7HistoricalReviewContext:
    """Return immutable recorded facts for an approved/rejected candidate only."""

    registration = await _row(
        session, R7CandidateRegistrationOperation, registration_id, lock=False
    )
    if not isinstance(registration, R7CandidateRegistrationOperation):
        raise R7ReviewError("review_not_found")
    if (
        registration.operation_version != R7_ACTIONABLE_REGISTRATION_VERSION
        or registration.state != "registered"
        or registration.catalogue_media_id is None
    ):
        raise R7ReviewError("review_registration_incomplete")

    job = await _row(session, R7MediaRecoveryJob, registration.job_id, lock=False)
    item = await _row(session, CatalogueItem, registration.catalogue_item_id, lock=False)
    media = await _row(session, CatalogueMedia, registration.catalogue_media_id, lock=False)
    technical = await _row(
        session, R7TechnicalQaResult, registration.technical_qa_result_id, lock=False
    )
    factual = await _row(
        session, R7FactualVisualQaResult, registration.factual_visual_qa_result_id, lock=False
    )
    if not all(
        (
            isinstance(job, R7MediaRecoveryJob),
            isinstance(item, CatalogueItem),
            isinstance(media, CatalogueMedia),
            isinstance(technical, R7TechnicalQaResult),
            isinstance(factual, R7FactualVisualQaResult),
        )
    ):
        raise R7ReviewError("review_scope_invalid")
    job = cast(R7MediaRecoveryJob, job)
    item = cast(CatalogueItem, item)
    media = cast(CatalogueMedia, media)
    technical = cast(R7TechnicalQaResult, technical)
    factual = cast(R7FactualVisualQaResult, factual)
    if (
        registration.job_id != job.id
        or registration.catalogue_item_id != item.id
        or registration.catalogue_media_id != media.id
        or technical.job_id != job.id
        or factual.job_id != job.id
        or media.processing_status
        not in {CatalogueMediaStatus.APPROVED, CatalogueMediaStatus.REJECTED}
    ):
        raise R7ReviewError("review_scope_invalid")

    derivatives = tuple(
        await session.scalars(
            select(CatalogueMediaDerivative)
            .where(CatalogueMediaDerivative.catalogue_media_id == media.id)
            .order_by(CatalogueMediaDerivative.kind, CatalogueMediaDerivative.id)
        )
    )
    reference_count = int(
        await session.scalar(
            select(func.count(R7GenerationPacketReference.packet_id)).where(
                R7GenerationPacketReference.packet_id == registration.generation_packet_id
            )
        )
        or 0
    )
    return R7HistoricalReviewContext(
        registration=registration,
        job=job,
        item=item,
        technical_qa=technical,
        factual_qa=factual,
        media=media,
        derivatives=derivatives,
        reference_count=reference_count,
    )


async def recommendation_history(
    session: AsyncSession, registration_id: UUID
) -> tuple[R7ReviewerRecommendation, ...]:
    return tuple(
        await session.scalars(
            select(R7ReviewerRecommendation)
            .where(R7ReviewerRecommendation.candidate_registration_id == registration_id)
            .order_by(
                R7ReviewerRecommendation.created_at.desc(),
                R7ReviewerRecommendation.id.desc(),
            )
        )
    )


async def current_recommendation(
    session: AsyncSession,
    registration_id: UUID,
    *,
    lock: bool = False,
) -> R7ReviewerRecommendation | None:
    successor = R7ReviewerRecommendation.__table__.alias("r7_recommendation_successor")
    statement = (
        select(R7ReviewerRecommendation)
        .where(
            R7ReviewerRecommendation.candidate_registration_id == registration_id,
            ~exists(select(1).where(successor.c.supersedes_id == R7ReviewerRecommendation.id)),
        )
        .order_by(
            R7ReviewerRecommendation.created_at.desc(),
            R7ReviewerRecommendation.id.desc(),
        )
        .limit(1)
    )
    if lock:
        statement = statement.with_for_update()
    return cast(R7ReviewerRecommendation | None, await session.scalar(statement))


async def record_reviewer_recommendation(
    session: AsyncSession,
    *,
    storage: ObjectStorage,
    settings: Settings,
    registration_id: UUID,
    reviewer_user_id: UUID,
    expected_review_fingerprint: bytes,
    outcome: str,
    reason: str,
) -> R7RecommendationResult:
    """Append or replay one advisory recommendation under the registration lock."""

    if len(expected_review_fingerprint) != 32:
        raise R7ReviewError("review_fingerprint_invalid")
    normalized_outcome = validate_recommendation_outcome(outcome)
    normalized_reason = normalize_recommendation_reason(reason)
    await assert_fresh_r7_user_authority(
        session,
        user_id=reviewer_user_id,
        authority="reviewer",
    )

    context = await build_r7_review_context(
        session,
        registration_id=registration_id,
        lock=True,
        require_actionable=True,
    )
    if context.fingerprint != expected_review_fingerprint:
        raise R7ReviewError("review_context_stale")
    await verify_r7_candidate_objects(context, storage=storage, settings=settings)

    history = await recommendation_history(session, registration_id)
    for existing in history:
        actor = await session.get(R7OperationActor, existing.created_by_actor_id)
        if actor is None or actor.user_id != reviewer_user_id:
            continue
        if existing.review_fingerprint == context.fingerprint:
            if existing.outcome == normalized_outcome and existing.reason == normalized_reason:
                return R7RecommendationResult(existing, replayed=True)
            raise R7ReviewError("recommendation_replay_conflict")

    previous = await current_recommendation(session, registration_id, lock=True)
    actor = R7OperationActor(
        actor_kind="user",
        authority_kind="reviewer",
        user_id=reviewer_user_id,
        non_user_identity=None,
        operation_kind="reviewer_recommendation_record",
        audit_correlation_id=uuid4(),
    )
    session.add(actor)
    await session.flush([actor])
    recommendation = R7ReviewerRecommendation(
        job_id=context.job.id,
        candidate_registration_id=context.registration.id,
        catalogue_media_id=context.media.id,
        supersedes_id=previous.id if previous is not None else None,
        review_fingerprint=context.fingerprint,
        outcome=normalized_outcome,
        reason=normalized_reason,
        created_by_actor_id=actor.id,
        audit_correlation_id=actor.audit_correlation_id,
    )
    session.add(recommendation)
    try:
        await session.flush([recommendation])
    except (DBAPIError, IntegrityError) as exc:
        raise R7ReviewError("recommendation_conflict") from exc
    return R7RecommendationResult(recommendation, replayed=False)


async def assert_r7_owner_action_current(
    session: AsyncSession,
    *,
    storage: ObjectStorage,
    settings: Settings,
    media_id: UUID,
    owner_user_id: UUID,
    expected_review_fingerprint: bytes,
) -> R7ReviewContext | None:
    """Revalidate an R7 candidate inside the existing Owner moderation transaction.

    Manual media has no R7 registration and remains governed by the pre-existing media fingerprint.
    Any R7 registration, including historical v1, must pass the exact R7F boundary.
    """

    await assert_fresh_r7_user_authority(
        session,
        user_id=owner_user_id,
        authority="owner",
    )
    registration = await session.scalar(
        select(R7CandidateRegistrationOperation)
        .where(R7CandidateRegistrationOperation.catalogue_media_id == media_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if registration is None:
        return None
    if registration.operation_version != R7_ACTIONABLE_REGISTRATION_VERSION:
        raise R7ReviewError("review_registration_version_denied")
    context = await build_r7_review_context(
        session,
        registration_id=registration.id,
        lock=True,
        require_actionable=False,
    )
    if context.job.authorized_owner_user_id != owner_user_id:
        raise R7ReviewError("owner_scope_denied")
    if context.fingerprint != expected_review_fingerprint:
        raise R7ReviewError("review_context_stale")
    await verify_r7_candidate_objects(context, storage=storage, settings=settings)
    return context


async def r7_context_fingerprint_for_media(session: AsyncSession, media_id: UUID) -> str | None:
    registration_id = await session.scalar(
        select(R7CandidateRegistrationOperation.id).where(
            R7CandidateRegistrationOperation.catalogue_media_id == media_id,
            R7CandidateRegistrationOperation.operation_version
            == R7_ACTIONABLE_REGISTRATION_VERSION,
        )
    )
    if registration_id is None:
        return None
    context = await build_r7_review_context(session, registration_id=registration_id)
    return context.fingerprint.hex()


async def product_effect_counts(session: AsyncSession, item_id: UUID) -> dict[str, int]:
    """Small test/report helper proving recommendations do not create product effects."""

    from scale_model_collection.models import (  # local import keeps review core narrow
        CatalogueItemMediaDecision,
        CatalogueItemMediaSelection,
        CatalogueMediaItemPublication,
    )

    result: dict[str, int] = {}
    for key, model in (
        ("selections", CatalogueItemMediaSelection),
        ("suitability", CatalogueItemMediaDecision),
        ("publications", CatalogueMediaItemPublication),
    ):
        result[key] = len(
            tuple(await session.scalars(select(model.id).where(model.catalogue_item_id == item_id)))
        )
    return result
