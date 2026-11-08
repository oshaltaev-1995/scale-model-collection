"""PostgreSQL and object-storage contract for bounded R7D handoff execution."""

from __future__ import annotations

import hashlib
import importlib
import os
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from types import ModuleType, SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _actor, _owner_and_item, _transition

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.jobs import Worker, claim_job
from scale_model_collection.models import BackgroundJob, CatalogueItem, CatalogueMedia
from scale_model_collection.r7_candidate_registration import (
    R7C_REGISTRATION_VERSION,
    R7CandidateRegistrationCommand,
    R7CandidateRegistrationService,
    r7_qa_set_fingerprint,
    r7_rights_set_fingerprint,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityKind,
    R7CreateJobCommand,
    R7FoundationRepository,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_factual_dossier_fingerprint,
    canonical_owner_reference_attestation_fingerprint,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7RightsDisposition,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7_OWNER_POLICY_CAPABILITY,
    R7_RIGHTS_POLICY_VERSION,
    R7_TEST_STUB_MODEL_VERSION,
    R7CompleteAttemptCommand,
    R7FactualQaCommand,
    R7QaService,
    R7TechnicalQaCommand,
    canonical_r7e_disposition_fingerprint,
    canonical_r7e_reference_checksum,
)
from scale_model_collection.storage import S3ObjectStorage, StorageNotFound

pytest_plugins = ("tests.integration.test_r7_foundation",)


@pytest.fixture
def r7d_api() -> ModuleType:
    try:
        return importlib.import_module("scale_model_collection.r7_handoff")
    except ModuleNotFoundError:
        pytest.fail("R7D bounded handoff and ingress service is missing on the accepted base")


@pytest.fixture
def r7c_settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7d-test-worker",
        worker_lease_seconds=10,
    )


def _png(colour: str = "#a65a44") -> bytes:
    image = Image.new("RGB", (120, 80), colour)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


async def _graph(
    database,
    api: ModuleType,
    *,
    deadline_hours: int = 1,
    legacy_rights: bool = False,
    packet_max_bytes: int = 20_000_000,
    evidence_mode: str = R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING,
):  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(database)
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        facts = item_facts_fingerprint(item)

    actor_specs = {
        R7OperationKind.JOB_CREATE: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.JOB_TRANSITION: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.SUBJECT_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.SOURCE_REFERENCE_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.RIGHTS_DISPOSITION_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.PACKET_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.HANDOFF_TRANSITION: (
            R7ActorKind.SERVICE,
            R7AuthorityKind.BOUNDED_SERVICE,
            None,
            "r7-orchestrator",
        ),
        R7OperationKind.ATTEMPT_TRANSITION: (
            R7ActorKind.SERVICE,
            R7AuthorityKind.BOUNDED_SERVICE,
            None,
            "r7-orchestrator",
        ),
    }
    actors: dict[R7OperationKind, R7OperationActor] = {}
    for operation, (kind, authority, user_id, identity) in actor_specs.items():
        actors[operation] = await _actor(
            database,
            actor_kind=kind,
            authority_kind=authority,
            operation_kind=operation,
            user_id=user_id,
            identity=identity,
        )
    service_job_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )

    packet_json = {
        "content_kind": "prototype_illustration",
        "prototype_granularity": "exact_modification",
        "rendering_instructions": {
            "instruction": "Render a neutral three-quarter reference illustration.",
            "negative_constraints": ["no text", "no people"],
            "view": "front_three_quarter",
            "background": "transparent",
        },
        "output_constraints": {
            "allowed_media_types": ["image/png", "image/jpeg", "image/webp"],
            "max_bytes": packet_max_bytes,
            "max_width": 8192,
            "max_height": 8192,
        },
    }
    packet_checksum = canonical_sha256(packet_json)
    instruction_checksum = canonical_sha256(packet_json["rendering_instructions"])
    handoff_id, handoff_key, attempt_id, attempt_key = uuid4(), uuid4(), uuid4(), uuid4()
    deadline = datetime.now(UTC) + timedelta(hours=deadline_hours)

    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        job_create = await session.get(R7OperationActor, actors[R7OperationKind.JOB_CREATE].id)
        owner_transition = await session.get(
            R7OperationActor, actors[R7OperationKind.JOB_TRANSITION].id
        )
        service_transition = await session.get(R7OperationActor, service_job_actor.id)
        assert job_create is not None
        assert owner_transition is not None
        assert service_transition is not None
        job = (
            await repository.create_job(
                session,
                actor=job_create,
                command=R7CreateJobCommand(
                    catalogue_item_id=item_id,
                    authorized_owner_user_id=owner_id,
                    idempotency_key=uuid4(),
                    manifest_version="r7d-test-v1",
                    manifest_fingerprint=b"m" * 32,
                    authorization_reference=f"owner-r7d-intent:{owner_id}",
                    authorization_fingerprint=b"a" * 32,
                    expected_item_facts_fingerprint=facts,
                    attempt_ceiling=3,
                    request_fingerprint=b"j" * 32,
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
            normalized_identity="Synthetic R7D model",
            granularity="exact_modification",
            facts_fingerprint=facts,
            identity_fingerprint=b"i" * 32,
            identity_json={
                "canonical_name": "Synthetic R7D model",
                "colour": "terracotta",
                "manufacturer": "OMA fixtures",
                "model_number": "A20",
                "scale": "1:43",
            },
            created_by_actor_id=actors[R7OperationKind.SUBJECT_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        source_checksum = (
            b"s" * 32
            if legacy_rights
            else canonical_r7e_reference_checksum(
                job_id=job.id,
                subject_identity_version_id=subject.id,
                reference_key="r7d-reference",
                source_identifier="https://example.test/r7d-reference",
                canonical_source_identifier="https://example.test/r7d-reference",
                source_type="url",
                source_role="generation_input",
                author_publisher="Synthetic fixture",
                accessed_on=date(2026, 11, 2),
                rights_metadata={"licence": "public-domain"},
                restrictions=[],
                version=1,
                policy_version=R7_RIGHTS_POLICY_VERSION,
                retained_asset_checksum=None,
                retention_permission_reference=None,
            )
        )
        source = R7SourceReferenceVersion(
            schema_version=1 if legacy_rights else 2,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="r7d-reference",
            version_number=1,
            source_identifier="https://example.test/r7d-reference",
            canonical_source_identifier=(
                None if legacy_rights else "https://example.test/r7d-reference"
            ),
            source_type="url",
            source_role="generation_input",
            author_publisher="Synthetic fixture",
            accessed_on=date(2026, 11, 2),
            rights_metadata_json={"licence": "public-domain"},
            restrictions_json=[],
            reference_record_checksum=source_checksum,
            retained_asset_allowed=False,
            policy_version=None if legacy_rights else R7_RIGHTS_POLICY_VERSION,
            created_by_actor_id=actors[R7OperationKind.SOURCE_REFERENCE_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
            session.add(source)
            await session.flush([source])
        decided_at = datetime.now(UTC)
        rights_fingerprint = (
            b"r" * 32
            if legacy_rights
            else canonical_r7e_disposition_fingerprint(
                source_reference_id=source.id,
                source_reference_checksum=source.reference_record_checksum,
                version=1,
                disposition="allowed",
                restrictions=(),
                licence_policy_identifier="public-domain",
                attribution_required=False,
                attribution_text=None,
                transformation_use="generation_and_transformation",
                decision_authority="owner",
                decision_capability=R7_OWNER_POLICY_CAPABILITY,
                decision_reference="synthetic-owner-decision",
                decided_at=decided_at,
                policy_version=R7_RIGHTS_POLICY_VERSION,
            )
        )
        rights = R7RightsDisposition(
            source_reference_version_id=source.id,
            version_number=1,
            disposition="allowed",
            restrictions_json=[],
            source_reference_checksum=(None if legacy_rights else source.reference_record_checksum),
            policy_version=None if legacy_rights else R7_RIGHTS_POLICY_VERSION,
            licence_policy_identifier=None if legacy_rights else "public-domain",
            attribution_required=None if legacy_rights else False,
            transformation_use=(None if legacy_rights else "generation_and_transformation"),
            decision_capability=None if legacy_rights else R7_OWNER_POLICY_CAPABILITY,
            decision_authority="owner",
            decision_authority_user_id=owner_id,
            decision_reference="synthetic-owner-decision",
            decided_at=decided_at,
            disposition_fingerprint=rights_fingerprint,
            created_by_actor_id=actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        packet_id = uuid4()
        packet_evidence: dict[str, object] = {}
        if evidence_mode != R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
            dossier_json: dict[str, object] = {
                "catalogue_item_facts_fingerprint": facts.hex(),
                "declaration": "no_third_party_reference_pixels_supplied",
                "packet_checksum": packet_checksum.hex(),
                "packet_id": str(packet_id),
                "required_facts": dict(subject.identity_json),
                "schema_version": 1,
                "subject_identity_fingerprint": subject.identity_fingerprint.hex(),
                "subject_identity_version_id": str(subject.id),
                "target_granularity": "exact_modification",
                "target_view": "front_three_quarter",
            }
            dossier_fingerprint = canonical_factual_dossier_fingerprint(dossier_json)
            packet_evidence = {
                "evidence_mode": evidence_mode,
                "evidence_mode_version": 1,
                "platform_reference_pixels_supplied": False,
                "owner_external_reference_use_declared": evidence_mode
                == R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION,
                "factual_dossier_schema_version": 1,
                "factual_dossier_fingerprint": dossier_fingerprint,
                "factual_dossier_json": dossier_json,
            }
            if evidence_mode == R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION:
                attestation_json: dict[str, object] = {
                    "catalogue_item_facts_fingerprint": facts.hex(),
                    "declarations": [
                        "legal_clearance_not_claimed",
                        "oma_does_not_retain_redistribute_or_publish_reference_pixels",
                        "output_must_be_new_rendering_not_source_reproduction",
                        "owner_accepts_external_reference_responsibility",
                    ],
                    "factual_dossier_fingerprint": dossier_fingerprint.hex(),
                    "owner_user_id": str(owner_id),
                    "packet_id": str(packet_id),
                    "reference_count": 1,
                    "scarce_evidence_basis": "prototype_photographs",
                    "schema_version": 1,
                    "subject_identity_version_id": str(subject.id),
                    "uncertainty_summary": "Synthetic rare-vehicle reconstruction fixture.",
                }
                packet_evidence.update(
                    {
                        "owner_reference_attestation_version": 1,
                        "owner_reference_attestation_fingerprint": (
                            canonical_owner_reference_attestation_fingerprint(attestation_json)
                        ),
                        "owner_reference_attestation_json": attestation_json,
                    }
                )
        packet = R7GenerationPacket(
            id=packet_id,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=packet_checksum,
            instruction_checksum=instruction_checksum,
            transformation_description="Synthetic R7D provider packet.",
            sanitized_for_provider=True,
            packet_json=packet_json,
            created_by_actor_id=actors[R7OperationKind.PACKET_RECORD].id,
            audit_correlation_id=uuid4(),
            **packet_evidence,
        )
        if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
            session.add_all([rights, packet])
            await session.flush([rights, packet])
        else:
            session.add(packet)
            await session.flush([packet])
        packet_audit = uuid4()
        if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
            session.add(
                R7GenerationPacketReference(
                    packet_id=packet.id,
                    source_reference_version_id=source.id,
                    rights_disposition_id=rights.id,
                    ordinal=1,
                    created_by_actor_id=actors[R7OperationKind.PACKET_RECORD].id,
                    audit_correlation_id=packet_audit,
                )
            )
            await session.flush()
        packet_actor = await session.get(R7OperationActor, actors[R7OperationKind.PACKET_RECORD].id)
        assert packet_actor is not None
        await repository.seal_generation_packet(
            session,
            actor=packet_actor,
            job_id=job.id,
            packet_id=packet.id,
            audit_correlation_id=packet_audit,
        )
        if evidence_mode != R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
            dossier_valid = await session.scalar(
                text("SELECT r7h1_factual_dossier_is_valid(:packet_id)"),
                {"packet_id": packet.id},
            )
            evidence_valid = await session.scalar(
                text("SELECT r7h1_packet_evidence_is_valid(:packet_id)"),
                {"packet_id": packet.id},
            )
            eligible = await session.scalar(
                text("SELECT r7e_packet_is_eligible(:packet_id)"),
                {"packet_id": packet.id},
            )
            assert (dossier_valid, evidence_valid, eligible) == (True, True, True)
        attempt = R7RenderAttempt(
            id=attempt_id,
            job_id=job.id,
            generation_packet_id=packet.id,
            idempotency_key=attempt_key,
            ordinal=1,
            attempt_ceiling=job.attempt_ceiling,
            packet_checksum=packet.packet_checksum,
            state=R7AttemptState.PREPARED,
            request_fingerprint=b"a" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=actors[R7OperationKind.ATTEMPT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(attempt)
        await session.flush([attempt])
        export_input = api.R7ProviderExportInput(
            handoff_id=handoff_id,
            attempt_id=attempt.id,
            request_idempotency_key=handoff_key,
            subject_facts=subject.identity_json,
            content_kind=packet_json["content_kind"],
            prototype_granularity=packet_json["prototype_granularity"],
            rendering_instructions=packet_json["rendering_instructions"],
            packet_checksum=packet.packet_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            instruction_checksum=packet.instruction_checksum,
            provider="interactive_file_v1",
            model="operator_selected",
            model_version="v1",
            output_constraints=packet_json["output_constraints"],
            deadline_at=deadline,
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
            owner_reference_attestation_fingerprint=(
                packet.owner_reference_attestation_fingerprint
            ),
            owner_reference_attestation=packet.owner_reference_attestation_json,
        )
        bundle = api.build_provider_bundle(export_input)
        handoff = R7RenderHandoff(
            id=handoff_id,
            job_id=job.id,
            attempt_id=attempt.id,
            generation_packet_id=packet.id,
            idempotency_key=handoff_key,
            provider="interactive_file_v1",
            model="operator_selected",
            model_version="v1",
            handoff_mode="interactive",
            expected_packet_checksum=packet.packet_checksum,
            deadline_at=deadline,
            state=R7HandoffState.PREPARED,
            request_fingerprint=bundle.checksum,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=actors[R7OperationKind.HANDOFF_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff)
        await session.flush([handoff])
    return SimpleNamespace(
        owner_id=owner_id,
        item_id=item_id,
        job_id=job.id,
        attempt_id=attempt.id,
        handoff_id=handoff.id,
        subject_id=subject.id,
        packet_id=packet.id,
        source_id=(
            source.id
            if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING
            else None
        ),
        source_checksum=(
            source.reference_record_checksum
            if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING
            else None
        ),
        rights_id=(
            rights.id
            if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING
            else None
        ),
        rights_fingerprint=(
            rights.disposition_fingerprint
            if evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING
            else packet.reference_set_fingerprint
        ),
        facts=facts,
        bundle=bundle,
        owner_job_actor_id=actors[R7OperationKind.JOB_TRANSITION].id,
        service_job_actor_id=service_job_actor.id,
        attempt_actor_id=actors[R7OperationKind.ATTEMPT_TRANSITION].id,
    )


async def _request_job_cancellation(database, graph) -> None:  # type: ignore[no-untyped-def]
    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph.owner_job_actor_id)
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert actor is not None and job is not None
        await repository.transition(
            session,
            actor=actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.RUNNING,
                target=R7JobState.CANCEL_REQUESTED,
                version=3,
                authorization_reference=job.authorization_reference,
            ),
        )


@pytest.mark.integration
async def test_dispatch_ack_worker_ingress_stops_at_qa_boundary(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _graph(r7_database, r7d_api)
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    command = r7d_api.R7HandoffCommand(
        job_id=graph.job_id,
        attempt_id=graph.attempt_id,
        handoff_id=graph.handoff_id,
    )

    first_dispatch = await service.dispatch(command)
    replay_dispatch = await service.dispatch(command)
    first_ack = await service.acknowledge(command)
    replay_ack = await service.acknowledge(command)
    assert first_dispatch.replayed is False
    assert replay_dispatch.replayed is True
    assert first_ack.replayed is False
    assert replay_ack.replayed is True

    body = _png()
    ingress_key = uuid4()
    ingress = await service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=ingress_key,
            body=body,
            claimed_media_type="image/png",
            provider_result_reference="operator-file:synthetic.png",
        )
    )
    replay = await service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=ingress_key,
            body=body,
            claimed_media_type="image/png",
            provider_result_reference="operator-file:synthetic.png",
        )
    )
    assert replay == ingress
    with pytest.raises(r7d_api.R7HandoffError, match="result_ingress_already_queued"):
        await service.enqueue_result(
            r7d_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=uuid4(),
                body=body,
                claimed_media_type="image/png",
                provider_result_reference="operator-file:second-command.png",
            )
        )
    with pytest.raises(r7d_api.R7HandoffError, match="idempotency_conflict"):
        await service.enqueue_result(
            r7d_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=ingress_key,
                body=_png("#305b76"),
                claimed_media_type="image/png",
                provider_result_reference="operator-file:synthetic.png",
            )
        )

    worker = Worker(
        r7_database.sessions,
        r7c_settings,
        NullEmail(),
        storage,
        worker_id="r7d-integration-worker",
    )
    assert await worker.run_once() is True

    async with r7_database.sessions() as session:
        result = await session.get(R7ExternalResultReceipt, ingress.external_result_id)
        handoff = await session.get(R7RenderHandoff, graph.handoff_id)
        attempt = await session.get(R7RenderAttempt, graph.attempt_id)
        assert result is not None and result.state == "accepted_for_qa"
        assert result.output_checksum == hashlib.sha256(body).digest()
        assert handoff is not None and handoff.state == "result_received"
        assert attempt is not None and attempt.state == "qa_pending"
        assert await session.scalar(select(func.count()).select_from(R7TechnicalQaResult)) == 0
        assert await session.scalar(select(func.count()).select_from(R7FactualVisualQaResult)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(R7CandidateRegistrationOperation))
            == 0
        )
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0

    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph.service_job_actor_id)
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert actor is not None and job is not None
        await repository.transition(
            session,
            actor=actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.RUNNING,
                target=R7JobState.COMPLETED,
                version=3,
                authorization_reference=job.authorization_reference,
            ),
        )

    assert (await service.dispatch(command)).replayed is True
    assert (await service.acknowledge(command)).replayed is True
    assert (
        await service.enqueue_result(
            r7d_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=ingress_key,
                body=body,
                claimed_media_type="image/png",
                provider_result_reference="operator-file:synthetic.png",
            )
        )
        == ingress
    )


@pytest.mark.integration
async def test_cancel_before_worker_removes_exact_object_without_result(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _graph(r7_database, r7d_api)
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    ingress = await service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=_png(),
            claimed_media_type="image/png",
            provider_result_reference="operator-file:cancel.png",
        )
    )
    assert ingress.storage_key in storage.objects

    await _request_job_cancellation(r7_database, graph)

    worker = Worker(
        r7_database.sessions,
        r7c_settings,
        NullEmail(),
        storage,
        worker_id="r7d-cancel-worker",
    )
    assert await worker.run_once() is True
    assert ingress.storage_key not in storage.objects
    async with r7_database.sessions() as session:
        assert await session.get(R7ExternalResultReceipt, ingress.external_result_id) is None


@pytest.mark.integration
async def test_cancel_after_exact_put_is_reconciled_before_worker_storage_read(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    graph = await _graph(r7_database, r7d_api)

    class CancellingStorage(MemoryStorage):
        cancelled = False

        async def put(self, *, key: str, body: bytes, content_type: str) -> None:
            await super().put(key=key, body=body, content_type=content_type)
            if not self.cancelled:
                self.cancelled = True
                await _request_job_cancellation(r7_database, graph)

    storage = CancellingStorage()
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    ingress_key = uuid4()
    identity = r7d_api.derive_ingress_identity(graph.handoff_id, ingress_key, job_id=graph.job_id)

    with pytest.raises(r7d_api.R7HandoffError, match="parent_job_phase_denied"):
        await service.enqueue_result(
            r7d_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=ingress_key,
                body=_png(),
                claimed_media_type="image/png",
                provider_result_reference="operator-file:cancel-after-put.png",
            )
        )
    assert identity.storage_key not in storage.objects

    worker = Worker(
        r7_database.sessions,
        r7c_settings,
        NullEmail(),
        storage,
        worker_id="r7d-cancel-after-put-worker",
    )
    assert await worker.run_once() is True
    assert identity.storage_key not in storage.objects
    async with r7_database.sessions() as session:
        background = await session.get(BackgroundJob, identity.background_job_id)
        assert background is not None
        assert background.status == "succeeded"
        assert background.provider_message_id == "r7-ingress-cancelled"
        assert await session.get(R7ExternalResultReceipt, identity.external_result_id) is None


@pytest.mark.integration
async def test_stale_worker_lease_cannot_commit_but_reclaimer_can(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _graph(r7_database, r7d_api)
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    ingress = await service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=_png(),
            claimed_media_type="image/png",
            provider_result_reference="stub:lease",
        )
    )

    async with r7_database.sessions.begin() as session:
        first = await claim_job(session, worker_id="worker-a", lease_seconds=30)
    assert first is not None and first.id == ingress.background_job_id
    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == first.id)
            .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
    async with r7_database.sessions.begin() as session:
        second = await claim_job(session, worker_id="worker-b", lease_seconds=30)
    assert second is not None and second.id == first.id and second.lease_token != first.lease_token

    with pytest.raises(r7d_api.R7LeaseLostError):
        await r7d_api.execute_result_ingress(
            r7_database.sessions,
            storage,
            r7c_settings,
            background_job_id=first.id,
            worker_id="worker-a",
            lease_token=first.lease_token,
        )
    await r7d_api.execute_result_ingress(
        r7_database.sessions,
        storage,
        r7c_settings,
        background_job_id=second.id,
        worker_id="worker-b",
        lease_token=second.lease_token,
    )
    async with r7_database.sessions() as session:
        result = await session.get(R7ExternalResultReceipt, ingress.external_result_id)
        assert result is not None and result.state == "accepted_for_qa"


@pytest.mark.integration
async def test_timeout_is_terminal_and_late_result_is_denied(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _graph(r7_database, r7d_api)
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    await service.timeout(command, now=datetime.now(UTC) + timedelta(hours=2))

    with pytest.raises(r7d_api.R7HandoffError, match="handoff_state_invalid"):
        await service.enqueue_result(
            r7d_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=uuid4(),
                body=_png(),
                claimed_media_type="image/png",
                provider_result_reference="operator-file:late.png",
            )
        )
    async with r7_database.sessions() as session:
        handoff = await session.get(R7RenderHandoff, graph.handoff_id)
        attempt = await session.get(R7RenderAttempt, graph.attempt_id)
        assert handoff is not None and handoff.state == "timed_out"
        assert attempt is not None and attempt.state == "failed"


@pytest.mark.integration
@pytest.mark.parametrize(
    "evidence_mode",
    [
        R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING,
        R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY,
        R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION,
    ],
)
async def test_exact_bytes_continue_through_r7c_and_normal_media_worker(
    r7_database,
    r7d_api: ModuleType,
    r7c_settings: Settings,
    evidence_mode: str,
) -> None:
    storage = MemoryStorage()
    graph = await _graph(r7_database, r7d_api, evidence_mode=evidence_mode)
    handoff_service = r7d_api.R7HandoffService(r7_database.sessions, storage, r7c_settings)
    handoff_command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await handoff_service.dispatch(handoff_command)
    body = _png("#305b76")
    ingress = await handoff_service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=body,
            claimed_media_type="image/png",
            provider_result_reference="stub:exact-byte-chain",
        )
    )
    worker = Worker(
        r7_database.sessions,
        r7c_settings,
        NullEmail(),
        storage,
        worker_id="r7d-byte-chain-worker",
    )
    assert await worker.run_once() is True

    technical_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    factual_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.FACTUAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    qa_service = R7QaService(storage, r7c_settings)
    checksum = hashlib.sha256(body).digest()
    async with r7_database.sessions.begin() as session:
        attempt = await session.get(R7RenderAttempt, graph.attempt_id)
        attempt_actor = await session.get(R7OperationActor, graph.attempt_actor_id)
        technical_actor_row = await session.get(R7OperationActor, technical_actor.id)
        factual_actor_row = await session.get(R7OperationActor, factual_actor.id)
        assert (
            attempt is not None
            and attempt_actor is not None
            and technical_actor_row is not None
            and factual_actor_row is not None
        )
        technical = await qa_service.record_technical_qa(
            session,
            actor=technical_actor_row,
            command=R7TechnicalQaCommand(
                job_id=graph.job_id,
                subject_identity_version_id=graph.subject_id,
                generation_packet_id=graph.packet_id,
                attempt_id=graph.attempt_id,
                external_result_id=ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                audit_correlation_id=uuid4(),
            ),
        )
        factual = await qa_service.record_factual_qa(
            session,
            actor=factual_actor_row,
            command=R7FactualQaCommand(
                job_id=graph.job_id,
                subject_identity_version_id=graph.subject_id,
                generation_packet_id=graph.packet_id,
                external_result_id=ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                evidence_mode="deterministic_test_stub",
                findings=(
                    {
                        "code": "identity_consistent",
                        "outcome": "pass",
                        "detail": "synthetic exact-byte chain",
                    },
                    {"code": "geometry_consistent", "outcome": "pass"},
                    {"code": "colour_consistent", "outcome": "pass"},
                    {"code": "markings_consistent", "outcome": "pass"},
                ),
                model_version=R7_TEST_STUB_MODEL_VERSION,
                operator_evidence_reference=None,
                audit_correlation_id=uuid4(),
            ),
        )
        await qa_service.complete_attempt(
            session,
            actor=attempt_actor,
            command=R7CompleteAttemptCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                external_result_id=ingress.external_result_id,
                technical_qa_result_id=technical.id,
                factual_visual_qa_result_id=factual.id,
                expected_version=5,
                idempotency_key=uuid4(),
                audit_correlation_id=uuid4(),
            ),
        )

    rights_fingerprint = (
        r7_rights_set_fingerprint(
            [
                (
                    1,
                    graph.source_id,
                    graph.source_checksum,
                    graph.rights_id,
                    graph.rights_fingerprint,
                )
            ]
        )
        if graph.source_id is not None
        else graph.rights_fingerprint
    )
    qa_fingerprint = r7_qa_set_fingerprint(
        technical_qa_result_id=technical.id,
        technical_outcome=technical.outcome,
        technical_evidence_checksum=technical.evidence_checksum,
        factual_visual_qa_result_id=factual.id,
        factual_outcome=factual.outcome,
        factual_evidence_checksum=factual.evidence_checksum,
    )
    receipt_token = r7d_api.r7d_temporary_receipt_token(
        r7c_settings,
        job_id=graph.job_id,
        handoff_id=graph.handoff_id,
        external_result_id=ingress.external_result_id,
        output_checksum=checksum,
    )
    registration = await R7CandidateRegistrationService(
        r7_database.sessions, storage, r7c_settings
    ).register(
        R7CandidateRegistrationCommand(
            idempotency_key=uuid4(),
            operation_version=R7C_REGISTRATION_VERSION,
            job_id=graph.job_id,
            subject_identity_version_id=graph.subject_id,
            generation_packet_id=graph.packet_id,
            render_attempt_id=graph.attempt_id,
            external_result_id=ingress.external_result_id,
            catalogue_item_id=graph.item_id,
            expected_item_facts_fingerprint=graph.facts,
            output_checksum=checksum,
            output_byte_size=len(body),
            output_media_type="image/png",
            rights_set_fingerprint=rights_fingerprint,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            qa_set_fingerprint=qa_fingerprint,
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            temporary_object_receipt_token=receipt_token,
        )
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, registration.catalogue_media_id)
        assert media is not None
        assert media.content_sha256 == checksum
        assert media.content_sha256 == ingress.checksum
        assert media.processing_status == "pending_review"


@pytest.mark.integration
async def test_real_garage_worker_ingress_uses_only_the_exact_temporary_key(
    r7_database,
    r7d_api: ModuleType,
) -> None:
    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure the isolated Garage service for R7D storage proof")
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7d-real-worker",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=SecretStr(access_key),
        s3_secret_key=SecretStr(secret_key),
        s3_manage_bucket=True,
    )
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin="http://testserver")
    graph = await _graph(r7_database, r7d_api)
    service = r7d_api.R7HandoffService(r7_database.sessions, storage, settings)
    command = r7d_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    body = _png("#305b76")
    ingress = await service.enqueue_result(
        r7d_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=body,
            claimed_media_type="image/png",
            provider_result_reference="interactive-file:garage-proof.png",
        )
    )
    try:
        assert (await storage.head(key=ingress.storage_key)).byte_size == len(body)
        worker = Worker(
            r7_database.sessions,
            settings,
            NullEmail(),
            storage,
            worker_id="r7d-real-worker:one",
        )
        assert await worker.run_once() is True
        async with r7_database.sessions() as session:
            result = await session.get(R7ExternalResultReceipt, ingress.external_result_id)
            assert result is not None
            assert result.state == "accepted_for_qa"
            assert result.output_checksum == hashlib.sha256(body).digest()
        assert (await storage.head(key=ingress.storage_key)).byte_size == len(body)
    finally:
        await storage.delete(key=ingress.storage_key)
    with pytest.raises(StorageNotFound):
        await storage.head(key=ingress.storage_key)
