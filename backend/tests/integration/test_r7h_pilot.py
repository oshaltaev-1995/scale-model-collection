"""R7H controlled-pilot probes that must not change application behavior."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from tests.integration.test_r7_foundation import _actor, _owner_and_item, _transition

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.database import Database
from scale_model_collection.models import BackgroundJob, CatalogueItem, CatalogueMedia
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7Conflict,
    R7CreateJobCommand,
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7ExternalResultReceipt,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderHandoff,
    R7RightsDisposition,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

SUBJECT_KEY = "P2-research-grounded-text-only"


@dataclass(frozen=True)
class TextOnlyGraph:
    item_id: UUID
    job_id: UUID
    owner_id: UUID
    packet_actor_id: UUID
    packet_checksum: bytes
    packet_id: UUID
    subject_id: UUID


async def _count(session: AsyncSession, model: type[Any]) -> int:
    return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def _text_only_packet(database: Database) -> TextOnlyGraph:
    owner_id, item_id = await _owner_and_item(database)
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        item_fingerprint = item_facts_fingerprint(item)

    create_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    owner_transition_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    service_transition_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )
    subject_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SUBJECT_RECORD,
        user_id=owner_id,
    )
    packet_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.PACKET_RECORD,
        user_id=owner_id,
    )

    packet_json: dict[str, object] = {
        "content_kind": "prototype_illustration",
        "prototype_granularity": "exact_modification",
        "evidence_mode": "research_grounded_text_only",
        "reference_pixels_supplied": False,
        "rendering_instructions": {
            "instruction": "Render the explicitly recorded synthetic vehicle facts.",
            "negative_constraints": ["no text", "no people", "no supplied reference pixels"],
            "view": "front_three_quarter",
            "background": "transparent",
        },
        "output_constraints": {
            "allowed_media_types": ["image/png", "image/jpeg", "image/webp"],
            "max_bytes": 20_000_000,
            "max_width": 8192,
            "max_height": 8192,
        },
    }
    packet_checksum = canonical_sha256(packet_json)
    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        create = await session.get(R7OperationActor, create_actor.id)
        owner_transition = await session.get(R7OperationActor, owner_transition_actor.id)
        service_transition = await session.get(R7OperationActor, service_transition_actor.id)
        assert (
            create is not None and owner_transition is not None and service_transition is not None
        )
        job = (
            await repository.create_job(
                session,
                actor=create,
                command=R7CreateJobCommand(
                    catalogue_item_id=item_id,
                    authorized_owner_user_id=owner_id,
                    idempotency_key=uuid4(),
                    manifest_version="r7h-pilot-v1",
                    manifest_fingerprint=canonical_sha256(
                        {"subject_key": SUBJECT_KEY, "subject_count": 1}
                    ),
                    authorization_reference=f"owner-r7h-pilot:{owner_id}",
                    authorization_fingerprint=canonical_sha256(
                        {"owner_id": str(owner_id), "subject_key": SUBJECT_KEY}
                    ),
                    expected_item_facts_fingerprint=item_fingerprint,
                    attempt_ceiling=3,
                    request_fingerprint=canonical_sha256(
                        {"item_id": str(item_id), "subject_key": SUBJECT_KEY}
                    ),
                    audit_correlation_id=uuid4(),
                ),
            )
        ).resource
        await repository.transition(
            session,
            actor=owner_transition,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.DRAFT,
                target=R7JobState.READY,
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=service_transition,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.READY,
                target=R7JobState.RUNNING,
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        subject = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="R7H synthetic text-only subject",
            granularity="exact_modification",
            facts_fingerprint=item_fingerprint,
            identity_fingerprint=canonical_sha256(
                {"item_id": str(item_id), "subject_key": SUBJECT_KEY, "version": 1}
            ),
            identity_json={
                "canonical_name": "R7H synthetic text-only subject",
                "manufacturer": "OMA synthetic fixture",
                "model_number": "R7H-P2",
                "scale": "1:43",
                "research_dossier_complete": True,
            },
            created_by_actor_id=subject_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        packet = R7GenerationPacket(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=packet_checksum,
            instruction_checksum=canonical_sha256(packet_json["rendering_instructions"]),
            transformation_description=(
                "Research-grounded text-only pilot packet; no reference pixels supplied."
            ),
            sanitized_for_provider=True,
            packet_json=packet_json,
            created_by_actor_id=packet_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])

    return TextOnlyGraph(
        item_id=item_id,
        job_id=job.id,
        owner_id=owner_id,
        packet_actor_id=packet_actor.id,
        packet_checksum=packet_checksum,
        packet_id=packet.id,
        subject_id=subject.id,
    )


async def _seal_text_only(database: Database, graph: TextOnlyGraph) -> None:
    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph.packet_actor_id)
        assert actor is not None
        await repository.seal_generation_packet(
            session,
            actor=actor,
            job_id=graph.job_id,
            packet_id=graph.packet_id,
            audit_correlation_id=uuid4(),
        )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "R7H blocker: authoritative text-only packets cannot seal because migration 0072 "
        "requires at least one generation-input reference"
    ),
)  # type: ignore[untyped-decorator]
async def test_p2_research_grounded_text_only_packet_can_reach_handoff(
    r7_database: Database,
) -> None:
    """Required R7H P2 success currently fails at the normal packet-seal service boundary."""

    graph = await _text_only_packet(r7_database)
    print(
        "R7H_P2_REQUIRED_SUCCESS "
        + json.dumps(
            {
                "catalogue_item_id": str(graph.item_id),
                "generation_packet_id": str(graph.packet_id),
                "job_id": str(graph.job_id),
                "subject_identity_version_id": str(graph.subject_id),
                "subject_key": SUBJECT_KEY,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    await _seal_text_only(r7_database, graph)


async def test_p2_blocker_is_fail_closed_before_handoff_storage_or_product_effect(
    r7_database: Database,
) -> None:
    """The blocker is safe, deterministic and leaves no downstream effect to misreport."""

    graph = await _text_only_packet(r7_database)
    with pytest.raises(R7Conflict, match="packet_reference_ordinals_invalid"):
        await _seal_text_only(r7_database, graph)

    # Direct SQL is used only as the explicitly allowed negative constraint probe. It proves that
    # bypassing the application service cannot turn the same zero-reference packet into a sealed
    # packet under the current 0072→0076 schema.
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="packet sealing requires reference membership"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets SET assembly_state = 'sealed', "
                        "reference_set_fingerprint = :fingerprint, sealed_at = clock_timestamp(), "
                        "sealed_by_actor_id = :actor_id, seal_audit_correlation_id = :audit_id "
                        "WHERE id = :packet_id"
                    ),
                    {
                        "actor_id": graph.packet_actor_id,
                        "audit_id": uuid4(),
                        "fingerprint": hashlib.sha256(b"").digest(),
                        "packet_id": graph.packet_id,
                    },
                )

    async with r7_database.sessions() as session:
        packet = await session.get(R7GenerationPacket, graph.packet_id)
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert packet is not None and packet.assembly_state == "assembling"
        assert packet.reference_set_fingerprint is None
        assert job is not None and job.state == R7JobState.RUNNING
        inventory = {
            "background_jobs": await _count(session, BackgroundJob),
            "candidate_registrations": await _count(session, R7CandidateRegistrationOperation),
            "catalogue_media": await _count(session, CatalogueMedia),
            "external_results": await _count(session, R7ExternalResultReceipt),
            "handoffs": await _count(session, R7RenderHandoff),
            "packet_references": await _count(session, R7GenerationPacketReference),
            "rights_dispositions": await _count(session, R7RightsDisposition),
            "source_references": await _count(session, R7SourceReferenceVersion),
        }
    assert inventory == {
        "background_jobs": 0,
        "candidate_registrations": 0,
        "catalogue_media": 0,
        "external_results": 0,
        "handoffs": 0,
        "packet_references": 0,
        "rights_dispositions": 0,
        "source_references": 0,
    }
    print(
        "R7H_P2_FAIL_CLOSED "
        + json.dumps(
            {
                "catalogue_item_id": str(graph.item_id),
                "database_blocker": "R7 packet sealing requires reference membership",
                "failure": "r7_packet_sealing_requires_reference_membership",
                "final_disposition": "blocked_before_handoff",
                "generation_packet_id": str(graph.packet_id),
                "inventory": inventory,
                "job_id": str(graph.job_id),
                "packet_checksum": graph.packet_checksum.hex(),
                "provider_calls": 0,
                "publication_operations": 0,
                "service_blocker": "packet_reference_ordinals_invalid",
                "storage_mutations": 0,
                "subject_identity_version_id": str(graph.subject_id),
                "subject_key": SUBJECT_KEY,
                "verified_at": datetime.now(UTC).isoformat(),
            },
            sort_keys=True,
        ),
        flush=True,
    )
