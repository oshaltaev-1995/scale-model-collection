"""PostgreSQL and object-storage contract for bounded R7D handoff execution."""

from __future__ import annotations

import hashlib
import importlib
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from types import ModuleType, SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, update
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _actor, _owner_and_item, _transition

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.jobs import Worker, claim_job
from scale_model_collection.models import BackgroundJob, CatalogueItem, CatalogueMedia
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityKind,
    R7CreateJobCommand,
    R7FoundationRepository,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
    canonical_reference_record_checksum,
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


async def _graph(database, api: ModuleType, *, deadline_hours: int = 1):  # type: ignore[no-untyped-def]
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
            "max_bytes": 20_000_000,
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
                "manufacturer": "OMA fixtures",
                "model_number": "A20",
                "scale": "1:43",
            },
            created_by_actor_id=actors[R7OperationKind.SUBJECT_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        source = R7SourceReferenceVersion(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="r7d-reference",
            version_number=1,
            source_identifier="https://example.test/r7d-reference",
            source_type="url",
            source_role="visual_verification_only",
            author_publisher="Synthetic fixture",
            accessed_on=date(2026, 11, 2),
            rights_metadata_json={"fixture": True},
            restrictions_json=[],
            reference_record_checksum=canonical_reference_record_checksum(
                source_identifier="https://example.test/r7d-reference",
                source_type="url",
                source_role="visual_verification_only",
                author_publisher="Synthetic fixture",
                accessed_on="2026-11-02",
                rights_metadata={"fixture": True},
                restrictions=[],
                version=1,
            ),
            retained_asset_allowed=False,
            created_by_actor_id=actors[R7OperationKind.SOURCE_REFERENCE_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(source)
        await session.flush([source])
        rights = R7RightsDisposition(
            source_reference_version_id=source.id,
            version_number=1,
            disposition="allowed",
            restrictions_json=[],
            decision_authority="owner",
            decision_authority_user_id=owner_id,
            decision_reference="synthetic-owner-decision",
            decided_at=datetime.now(UTC),
            disposition_fingerprint=b"d" * 32,
            created_by_actor_id=actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        packet = R7GenerationPacket(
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
        )
        session.add_all([rights, packet])
        await session.flush([rights, packet])
        packet_audit = uuid4()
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
        bundle=bundle,
        owner_job_actor_id=actors[R7OperationKind.JOB_TRANSITION].id,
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

    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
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
