"""Prepare one exact operator-assisted R7 order without provider or product effects.

This host-only command closes the operational gap between an Owner-authorized Catalogue item and
the existing ``smc-r7-handoff export`` command.  It deliberately stops at a prepared handoff: it
does not contact a provider, accept raster bytes, approve media, select a candidate, record
suitability, or publish anything.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_illustration_visual_standard import (
    BACKGROUND_HEX,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    VISUAL_STANDARD_CHECKSUM,
    VISUAL_STANDARD_VERSION,
    apply_generation_instruction_block,
)
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueItem, Session, User, UserStatus
from scale_model_collection.r7_handoff import R7ProviderExportInput, build_provider_bundle
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7CreateJobCommand,
    R7FoundationError,
    R7FoundationRepository,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_factual_dossier_fingerprint,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7GenerationPacket,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7SubjectIdentityVersion,
)

CONFIRMATION = "PREPARE EXACT R7 ORDER"
_NAMESPACE = UUID("57eeb678-c907-5cd5-b8ef-52fb57599ec5")


class R7OrderRequest(BaseModel):
    """Strict, serializable Owner intent for one text-only interactive order."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1]
    request_id: UUID
    catalogue_item_id: UUID
    authorized_owner_user_id: UUID
    owner_session_id: UUID
    normalized_identity: str = Field(min_length=1, max_length=500)
    subject_facts: dict[str, str | int]
    instruction: str = Field(min_length=1, max_length=12_000)
    negative_constraints: list[str] = Field(default_factory=list, max_length=50)
    model: str = Field(min_length=1, max_length=160)
    model_version: str = Field(min_length=1, max_length=100)
    deadline_minutes: int = Field(default=120, ge=15, le=1440)

    @model_validator(mode="after")
    def validate_subject_facts(self) -> R7OrderRequest:
        allowed = {
            "canonical_name",
            "manufacturer",
            "series",
            "model_number",
            "scale",
            "colour",
            "modification",
            "production_year",
            "vehicle_type",
        }
        required = {"canonical_name", "colour", "manufacturer", "model_number", "scale"}
        if not required.issubset(self.subject_facts) or not set(self.subject_facts).issubset(
            allowed
        ):
            raise ValueError("subject_facts must use the bounded R7 subject schema")
        return self


class R7OrderError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _derived(request_id: UUID, label: str) -> UUID:
    return uuid5(_NAMESPACE, f"{request_id}:{label}")


def _audit(request: R7OrderRequest, label: str) -> UUID:
    return _derived(request.request_id, f"audit:{label}")


async def _actor(
    session: AsyncSession,
    request: R7OrderRequest,
    *,
    operation: R7OperationKind,
    actor_kind: R7ActorKind,
    authority_kind: R7AuthorityKind,
    user_id: UUID | None = None,
    identity: str | None = None,
) -> R7OperationActor:
    actor_label = f"actor:{actor_kind}:{authority_kind}:{identity or user_id}:{operation}"
    actor_id = _derived(request.request_id, actor_label)
    actor = await session.get(R7OperationActor, actor_id)
    expected = (
        actor_kind,
        authority_kind,
        user_id,
        identity,
        operation,
        _audit(request, actor_label),
    )
    if actor is not None:
        actual = (
            actor.actor_kind,
            actor.authority_kind,
            actor.user_id,
            actor.non_user_identity,
            actor.operation_kind,
            actor.audit_correlation_id,
        )
        if actual != expected:
            raise R7OrderError("actor_replay_conflict")
        return actor
    actor = R7OperationActor(
        id=actor_id,
        actor_kind=actor_kind,
        authority_kind=authority_kind,
        user_id=user_id,
        non_user_identity=identity,
        operation_kind=operation,
        audit_correlation_id=expected[-1],
    )
    session.add(actor)
    await session.flush([actor])
    return actor


def _transition(
    request: R7OrderRequest,
    *,
    label: str,
    operation: R7OperationKind,
    resource: R7ResourceKind,
    job_id: UUID,
    resource_id: UUID,
    current: str,
    target: str,
    version: int,
    authorization_reference: str,
) -> R7OperationRequest:
    return R7OperationRequest(
        operation_kind=operation,
        job_id=job_id,
        resource_kind=resource,
        resource_id=resource_id,
        expected_state=current,
        target_state=target,
        expected_version=version,
        idempotency_key=_derived(request.request_id, f"transition:{label}"),
        request_fingerprint=canonical_sha256(
            {"request_id": str(request.request_id), "label": label}
        ),
        authorization_reference=authorization_reference,
        audit_correlation_id=_audit(request, f"transition:{label}"),
    )


def _same_subject(row: R7SubjectIdentityVersion, *, request: R7OrderRequest, facts: bytes) -> bool:
    return (
        row.catalogue_item_id == request.catalogue_item_id
        and row.version_number == 1
        and row.normalized_identity == request.normalized_identity
        and row.granularity == "exact_modification"
        and row.facts_fingerprint == facts
        and row.identity_fingerprint == canonical_sha256(request.subject_facts)
        and row.identity_json == request.subject_facts
    )


async def prepare_exact_order(database: Database, request: R7OrderRequest) -> dict[str, object]:
    """Atomically prepare one exact handoff after fresh Owner-session validation."""

    if any(
        value.int == 0
        for value in (
            request.request_id,
            request.catalogue_item_id,
            request.authorized_owner_user_id,
            request.owner_session_id,
        )
    ):
        raise R7OrderError("order_identity_invalid")

    repository = R7FoundationRepository()
    replayed = False
    async with database.sessions.begin() as session:
        # Lock order is exact session -> Owner -> Catalogue item.  Session/role changes therefore
        # serialize with this host-side authorization boundary instead of being copied into a
        # universal service credential.
        stored_session = await session.scalar(
            select(Session).where(Session.id == request.owner_session_id).with_for_update()
        )
        owner = await session.scalar(
            select(User)
            .where(User.id == request.authorized_owner_user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        now = await session.scalar(select(func.clock_timestamp()))
        if (
            stored_session is None
            or owner is None
            or now is None
            or stored_session.user_id != request.authorized_owner_user_id
            or stored_session.revoked_at is not None
            or stored_session.idle_expires_at <= now
            or stored_session.absolute_expires_at <= now
            or owner.status != UserStatus.ACTIVE
            or owner.deleted_at is not None
            or not owner.is_owner_admin
        ):
            raise R7AuthorityDenied("fresh_owner_session_required")
        item = await session.scalar(
            select(CatalogueItem)
            .where(CatalogueItem.id == request.catalogue_item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if item is None or item.merged_into_id is not None or item.editorial_state == "deleted":
            raise R7AuthorityDenied("catalogue_item_unavailable")
        facts = item_facts_fingerprint(item)

        owner_operations = (
            R7OperationKind.JOB_CREATE,
            R7OperationKind.JOB_TRANSITION,
            R7OperationKind.SUBJECT_RECORD,
            R7OperationKind.PACKET_RECORD,
        )
        actors = {
            operation: await _actor(
                session,
                request,
                operation=operation,
                actor_kind=R7ActorKind.USER,
                authority_kind=R7AuthorityKind.OWNER,
                user_id=owner.id,
            )
            for operation in owner_operations
        }
        service_job_actor = await _actor(
            session,
            request,
            operation=R7OperationKind.JOB_TRANSITION,
            actor_kind=R7ActorKind.SERVICE,
            authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
            identity="r7-orchestrator",
        )
        attempt_actor = await _actor(
            session,
            request,
            operation=R7OperationKind.ATTEMPT_TRANSITION,
            actor_kind=R7ActorKind.SERVICE,
            authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
            identity="r7-orchestrator",
        )
        handoff_actor = await _actor(
            session,
            request,
            operation=R7OperationKind.HANDOFF_TRANSITION,
            actor_kind=R7ActorKind.SERVICE,
            authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
            identity="r7-orchestrator",
        )

        manifest = {
            "catalogue_item_id": str(item.id),
            "request_id": str(request.request_id),
            "subject_facts": request.subject_facts,
            "visual_standard_checksum": VISUAL_STANDARD_CHECKSUM,
            "visual_standard_version": VISUAL_STANDARD_VERSION,
        }
        authorization_reference = (
            f"owner-session-r7-order:{request.authorized_owner_user_id}:"
            f"{request.owner_session_id}:{request.request_id}"
        )
        job_result = await repository.create_job(
            session,
            actor=actors[R7OperationKind.JOB_CREATE],
            command=R7CreateJobCommand(
                catalogue_item_id=item.id,
                authorized_owner_user_id=owner.id,
                idempotency_key=_derived(request.request_id, "job"),
                manifest_version="r7-operator-order-v1",
                manifest_fingerprint=canonical_sha256(manifest),
                authorization_reference=authorization_reference,
                authorization_fingerprint=canonical_sha256(
                    {
                        "owner_session_id": str(stored_session.id),
                        "owner_user_id": str(owner.id),
                        "request_id": str(request.request_id),
                    }
                ),
                expected_item_facts_fingerprint=facts,
                attempt_ceiling=2,
                request_fingerprint=canonical_sha256(request.model_dump(mode="json")),
                audit_correlation_id=_audit(request, "job-create"),
            ),
        )
        job = job_result.resource
        replayed = job_result.replayed
        await repository.transition(
            session,
            actor=actors[R7OperationKind.JOB_TRANSITION],
            request=_transition(
                request,
                label="job-ready",
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.DRAFT,
                target=R7JobState.READY,
                version=1,
                authorization_reference=authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=service_job_actor,
            request=_transition(
                request,
                label="job-running",
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.READY,
                target=R7JobState.RUNNING,
                version=2,
                authorization_reference=authorization_reference,
            ),
        )

        subject_id = _derived(request.request_id, "subject-v1")
        subject = await session.get(R7SubjectIdentityVersion, subject_id)
        if subject is None:
            subject = R7SubjectIdentityVersion(
                id=subject_id,
                job_id=job.id,
                catalogue_item_id=item.id,
                version_number=1,
                normalized_identity=request.normalized_identity,
                granularity="exact_modification",
                facts_fingerprint=facts,
                identity_fingerprint=canonical_sha256(request.subject_facts),
                identity_json=request.subject_facts,
                created_by_actor_id=actors[R7OperationKind.SUBJECT_RECORD].id,
                audit_correlation_id=_audit(request, "subject-v1"),
            )
            session.add(subject)
            await session.flush([subject])
        elif subject.job_id != job.id or not _same_subject(subject, request=request, facts=facts):
            raise R7Conflict("subject_replay_conflict")

        instruction = apply_generation_instruction_block(request.instruction)
        packet_json: dict[str, object] = {
            "content_kind": "prototype_illustration",
            "prototype_granularity": "exact_modification",
            "rendering_instructions": {
                "instruction": instruction,
                "negative_constraints": request.negative_constraints,
                "view": "front_three_quarter",
                "background": BACKGROUND_HEX,
            },
            "output_constraints": {
                "allowed_media_types": ["image/png", "image/webp"],
                "max_bytes": 20_000_000,
                "max_width": CANVAS_WIDTH,
                "max_height": CANVAS_HEIGHT,
            },
        }
        packet_checksum = canonical_sha256(packet_json)
        packet_id = _derived(request.request_id, "packet-v1")
        dossier_json: dict[str, object] = {
            "catalogue_item_facts_fingerprint": facts.hex(),
            "declaration": "no_third_party_reference_pixels_supplied",
            "packet_checksum": packet_checksum.hex(),
            "packet_id": str(packet_id),
            "required_facts": {
                key: request.subject_facts[key]
                for key in ("canonical_name", "colour", "manufacturer", "model_number", "scale")
            },
            "schema_version": 1,
            "subject_identity_fingerprint": subject.identity_fingerprint.hex(),
            "subject_identity_version_id": str(subject.id),
            "target_granularity": "exact_modification",
            "target_view": "front_three_quarter",
        }
        dossier_fingerprint = canonical_factual_dossier_fingerprint(dossier_json)
        packet = await session.get(R7GenerationPacket, packet_id)
        if packet is None:
            packet = R7GenerationPacket(
                id=packet_id,
                job_id=job.id,
                subject_identity_version_id=subject.id,
                packet_version=1,
                packet_checksum=packet_checksum,
                instruction_checksum=canonical_sha256(packet_json["rendering_instructions"]),
                evidence_mode=R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY,
                evidence_mode_version=1,
                platform_reference_pixels_supplied=False,
                owner_external_reference_use_declared=False,
                factual_dossier_schema_version=1,
                factual_dossier_fingerprint=dossier_fingerprint,
                factual_dossier_json=dossier_json,
                transformation_description=(
                    "Owner-authorized provider-neutral text-only museum catalogue rendering."
                ),
                sanitized_for_provider=True,
                packet_json=packet_json,
                created_by_actor_id=actors[R7OperationKind.PACKET_RECORD].id,
                audit_correlation_id=_audit(request, "packet-v1"),
            )
            session.add(packet)
            await session.flush([packet])
        elif (
            packet.job_id != job.id
            or packet.subject_identity_version_id != subject.id
            or packet.packet_checksum != packet_checksum
            or packet.factual_dossier_fingerprint != dossier_fingerprint
            or packet.packet_json != packet_json
        ):
            raise R7Conflict("packet_replay_conflict")
        await repository.seal_generation_packet(
            session,
            actor=actors[R7OperationKind.PACKET_RECORD],
            job_id=job.id,
            packet_id=packet.id,
            audit_correlation_id=_audit(request, "packet-seal"),
        )

        attempt_id = _derived(request.request_id, "attempt-1")
        attempt = await session.get(R7RenderAttempt, attempt_id)
        attempt_fingerprint = canonical_sha256(
            {"attempt": 1, "packet_checksum": packet.packet_checksum.hex()}
        )
        if attempt is None:
            attempt = R7RenderAttempt(
                id=attempt_id,
                job_id=job.id,
                generation_packet_id=packet.id,
                idempotency_key=_derived(request.request_id, "attempt-1-idempotency"),
                ordinal=1,
                attempt_ceiling=2,
                packet_checksum=packet.packet_checksum,
                state=R7AttemptState.PREPARED,
                request_fingerprint=attempt_fingerprint,
                authorization_reference=authorization_reference,
                created_by_actor_id=attempt_actor.id,
                audit_correlation_id=_audit(request, "attempt-1"),
            )
            session.add(attempt)
            await session.flush([attempt])
        elif (
            attempt.job_id != job.id
            or attempt.generation_packet_id != packet.id
            or attempt.ordinal != 1
            or attempt.packet_checksum != packet.packet_checksum
            or attempt.request_fingerprint != attempt_fingerprint
        ):
            raise R7Conflict("attempt_replay_conflict")

        handoff_id = _derived(request.request_id, "handoff-1")
        handoff_key = _derived(request.request_id, "handoff-1-idempotency")
        # Derive a stable deadline from the request identity's persisted job creation time, not the
        # replay clock.  This keeps the exported provider bundle byte-identical across retries.
        deadline = job.created_at.astimezone(UTC) + timedelta(minutes=request.deadline_minutes)
        export_input = R7ProviderExportInput(
            handoff_id=handoff_id,
            attempt_id=attempt.id,
            request_idempotency_key=handoff_key,
            subject_facts=subject.identity_json,
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rendering_instructions=packet_json["rendering_instructions"],  # type: ignore[arg-type]
            packet_checksum=packet.packet_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            instruction_checksum=packet.instruction_checksum,
            provider="interactive_file_v1",
            model=request.model,
            model_version=request.model_version,
            output_constraints=packet_json["output_constraints"],  # type: ignore[arg-type]
            deadline_at=deadline,
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
        )
        bundle = build_provider_bundle(export_input)
        handoff = await session.get(R7RenderHandoff, handoff_id)
        if handoff is None:
            handoff = R7RenderHandoff(
                id=handoff_id,
                job_id=job.id,
                attempt_id=attempt.id,
                generation_packet_id=packet.id,
                idempotency_key=handoff_key,
                provider="interactive_file_v1",
                model=request.model,
                model_version=request.model_version,
                handoff_mode="interactive",
                expected_packet_checksum=packet.packet_checksum,
                deadline_at=deadline,
                state=R7HandoffState.PREPARED,
                request_fingerprint=bundle.checksum,
                authorization_reference=authorization_reference,
                created_by_actor_id=handoff_actor.id,
                audit_correlation_id=_audit(request, "handoff-1"),
            )
            session.add(handoff)
            await session.flush([handoff])
        elif (
            handoff.job_id != job.id
            or handoff.attempt_id != attempt.id
            or handoff.generation_packet_id != packet.id
            or handoff.provider != "interactive_file_v1"
            or handoff.model != request.model
            or handoff.model_version != request.model_version
            or handoff.expected_packet_checksum != packet.packet_checksum
            or handoff.request_fingerprint != bundle.checksum
        ):
            raise R7Conflict("handoff_replay_conflict")

        return {
            "attempt_id": str(attempt.id),
            "handoff_id": str(handoff.id),
            "job_id": str(job.id),
            "ok": True,
            "packet_checksum": packet.packet_checksum.hex(),
            "packet_id": str(packet.id),
            "provider": handoff.provider,
            "replayed": replayed,
            "request_id": str(request.request_id),
            "subject_id": str(subject.id),
            "visual_standard_checksum": VISUAL_STANDARD_CHECKSUM,
            "visual_standard_version": VISUAL_STANDARD_VERSION,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-r7-order")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    return parser


async def _run(args: argparse.Namespace) -> int:
    if not args.apply or args.confirm != CONFIRMATION:
        raise SystemExit(f"operation requires --apply --confirm '{CONFIRMATION}'")
    try:
        request = R7OrderRequest.model_validate_json(args.request.read_bytes())
    except OSError, ValidationError:
        print(json.dumps({"code": "order_request_invalid", "ok": False}, sort_keys=True))
        return 2
    database = Database(get_settings().database_url.get_secret_value())
    try:
        print(json.dumps(await prepare_exact_order(database, request), sort_keys=True))
        return 0
    except (R7FoundationError, R7OrderError) as exc:
        code = getattr(exc, "code", str(exc))
        print(json.dumps({"code": code, "ok": False}, sort_keys=True))
        return 2
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
