"""PostgreSQL/storage coverage for the bounded R7E rights and QA boundary."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _actor
from tests.integration.test_r7d_handoff import _graph, _png

import scale_model_collection.r7_handoff as r7_handoff_module
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    User,
    UserStatus,
)
from scale_model_collection.r7_handoff import (
    R7HandoffCommand,
    R7HandoffError,
    R7HandoffService,
    R7ResultFileIngressCommand,
    R7ResultIngressCommand,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7OperationKind,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7LegalReviewCase,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7RightsDisposition,
    R7SourceReferenceVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7_FACTUAL_QA_RULESET_VERSION,
    R7_OWNER_POLICY_CAPABILITY,
    R7_QA_TOOL_VERSION,
    R7_RIGHTS_POLICY_VERSION,
    R7_TEST_STUB_MODEL_VERSION,
    R7CompleteAttemptCommand,
    R7EligibilityError,
    R7FactualQaCommand,
    R7QaService,
    R7RightsDispositionCommand,
    R7RightsEvidenceService,
    R7SourceReferenceCommand,
    R7TechnicalQaCommand,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)


@pytest.fixture
def r7e_settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7e-test-worker",
        worker_lease_seconds=10,
    )


async def _create_user(
    database,  # type: ignore[no-untyped-def]
    *,
    owner: bool = False,
    reviewer: bool = False,
) -> UUID:
    user_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_owner_admin, "
                "is_catalogue_reviewer) VALUES "
                "(:user_id, :collection_id, :email, 'hash', 'en', 'EUR', 'active', "
                ":owner, :reviewer)"
            ),
            {
                "collection_id": collection_id,
                "email": f"r7e-{user_id}@example.test",
                "owner": owner,
                "reviewer": reviewer,
                "user_id": user_id,
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:collection_id, :user_id, 'R7E synthetic', :slug, true)"
            ),
            {
                "collection_id": collection_id,
                "slug": f"r7e-{user_id}",
                "user_id": user_id,
            },
        )
    return user_id


async def _operation_actor(
    session,
    *,
    user_id: UUID,
    operation: R7OperationKind,
) -> R7OperationActor:  # type: ignore[no-untyped-def]
    actor = await session.scalar(
        select(R7OperationActor).where(
            R7OperationActor.user_id == user_id,
            R7OperationActor.operation_kind == operation,
        )
    )
    assert actor is not None
    return actor


async def _ready_result(
    database,  # type: ignore[no-untyped-def]
    settings: Settings,
) -> SimpleNamespace:
    graph = await _graph(database, r7_handoff_module)
    storage = MemoryStorage()
    handoff = R7HandoffService(database.sessions, storage, settings)
    command = R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await handoff.dispatch(command)
    body = _png("#4b6674")
    ingress = await handoff.enqueue_result(
        R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=body,
            claimed_media_type="image/png",
            provider_result_reference="r7e-test:bounded-result",
        )
    )
    worker = Worker(
        database.sessions,
        settings,
        NullEmail(),
        storage,
        worker_id="r7e-ingress-worker",
    )
    assert await worker.run_once() is True
    technical_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    factual_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.FACTUAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    return SimpleNamespace(
        body=body,
        command=command,
        factual_actor_id=factual_actor.id,
        graph=graph,
        ingress=ingress,
        storage=storage,
        technical_actor_id=technical_actor.id,
    )


async def _record_qa(
    database,  # type: ignore[no-untyped-def]
    settings: Settings,
    ready: SimpleNamespace,
) -> tuple[UUID, UUID]:
    service = R7QaService(ready.storage, settings)
    async with database.sessions.begin() as session:
        technical_actor = await session.get(R7OperationActor, ready.technical_actor_id)
        factual_actor = await session.get(R7OperationActor, ready.factual_actor_id)
        assert technical_actor is not None and factual_actor is not None
        technical = await service.record_technical_qa(
            session,
            actor=technical_actor,
            command=R7TechnicalQaCommand(
                job_id=ready.graph.job_id,
                subject_identity_version_id=ready.graph.subject_id,
                generation_packet_id=ready.graph.packet_id,
                attempt_id=ready.graph.attempt_id,
                external_result_id=ready.ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                audit_correlation_id=uuid4(),
            ),
        )
        factual = await service.record_factual_qa(
            session,
            actor=factual_actor,
            command=R7FactualQaCommand(
                job_id=ready.graph.job_id,
                subject_identity_version_id=ready.graph.subject_id,
                generation_packet_id=ready.graph.packet_id,
                external_result_id=ready.ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                evidence_mode="deterministic_test_stub",
                findings=(
                    {
                        "code": "identity_consistent",
                        "detail": "deterministic state-machine fixture",
                        "outcome": "pass",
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
    return technical.id, factual.id


@pytest.mark.integration
async def test_source_correction_legal_blocker_and_protected_queue(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _graph(
        r7_database,
        r7_handoff_module,
    )
    reviewer_id = await _create_user(r7_database, reviewer=True)
    ordinary_id = await _create_user(r7_database)
    service = R7RightsEvidenceService()
    source_audit = uuid4()
    source_command = R7SourceReferenceCommand(
        job_id=graph.job_id,
        subject_identity_version_id=graph.subject_id,
        reference_key="r7d-reference",
        version_number=2,
        supersedes_id=graph.source_id,
        source_identifier="HTTPS://Example.TEST:443/Corrected/Reference?Image=A%2fb",
        source_type="url",
        source_role="generation_input",
        author_publisher="Corrected fixture publisher",
        accessed_on=date(2026, 11, 3),
        rights_metadata={"licence": "custom-owner-note"},
        restrictions=(),
        retained_asset_checksum=None,
        retention_permission_reference=None,
        audit_correlation_id=source_audit,
    )
    rights_audit = uuid4()
    rights_command: R7RightsDispositionCommand | None = None
    async with r7_database.sessions.begin() as session:
        source_actor = await _operation_actor(
            session,
            user_id=graph.owner_id,
            operation=R7OperationKind.SOURCE_REFERENCE_RECORD,
        )
        rights_actor = await _operation_actor(
            session,
            user_id=graph.owner_id,
            operation=R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        )
        created = await service.record_source_reference(
            session, actor=source_actor, command=source_command
        )
        replay = await service.record_source_reference(
            session, actor=source_actor, command=source_command
        )
        assert created.replayed is False and replay.replayed is True
        assert created.resource.id == replay.resource.id
        assert created.resource.source_identifier.startswith("HTTPS://")
        assert created.resource.canonical_source_identifier == (
            "https://example.test/Corrected/Reference?Image=A%2Fb"
        )
        with pytest.raises(R7Conflict, match="source_reference_replay_conflict"):
            await service.record_source_reference(
                session,
                actor=source_actor,
                command=replace(source_command, source_identifier="https://example.test/other"),
            )

        rights_command = R7RightsDispositionCommand(
            job_id=graph.job_id,
            source_reference_version_id=created.resource.id,
            version_number=1,
            supersedes_id=None,
            disposition="allowed",
            restrictions=(),
            licence_policy_identifier="custom-owner-note",
            attribution_required=False,
            attribution_text=None,
            transformation_use="generation_and_transformation",
            decision_authority="owner",
            decision_capability=R7_OWNER_POLICY_CAPABILITY,
            decision_reference="owner engineering intake only",
            decided_at=datetime.now(UTC),
            legal_review_idempotency_key=uuid4(),
            audit_correlation_id=rights_audit,
        )
        recorded = await service.record_rights_disposition(
            session, actor=rights_actor, command=rights_command
        )
        rights_replay = await service.record_rights_disposition(
            session, actor=rights_actor, command=rights_command
        )
        assert recorded.disposition.disposition == "legal_review_required"
        assert recorded.legal_review_case is not None
        assert rights_replay.replayed is True
        assert rights_replay.disposition.id == recorded.disposition.id
        assert rights_replay.legal_review_case is not None
        assert rights_replay.legal_review_case.id == recorded.legal_review_case.id
        with pytest.raises(R7Conflict, match="rights_disposition_replay_conflict"):
            await service.record_rights_disposition(
                session,
                actor=rights_actor,
                command=replace(rights_command, decision_reference="changed replay"),
            )
        assert recorded.legal_review_case.qualified_assignee_capability is None
        assert recorded.legal_review_case.resolved_by_actor_id is None

        owner_queue = await service.legal_review_queue(
            session, viewer_user_id=graph.owner_id, job_id=graph.job_id
        )
        reviewer_queue = await service.legal_review_queue(
            session, viewer_user_id=reviewer_id, job_id=graph.job_id
        )
        assert owner_queue == reviewer_queue
        assert len(owner_queue) == 1
        payload = owner_queue[0].as_dict()
        assert payload["state"] == "open"
        assert "licence_policy_unsupported" in payload["issue_codes"]
        serialized = repr(payload).lower()
        assert all(
            sentinel not in serialized
            for sentinel in (
                "example.test",
                "source_identifier",
                "storage_key",
                "rights_metadata",
                "token",
            )
        )
        with pytest.raises(R7AuthorityDenied, match="legal_review_queue_denied"):
            await service.legal_review_queue(
                session, viewer_user_id=ordinary_id, job_id=graph.job_id
            )

    assert rights_command is not None
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7LegalReviewCase)) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(R7SourceReferenceVersion)
                .where(R7SourceReferenceVersion.supersedes_id == graph.source_id)
            )
            == 1
        )


@pytest.mark.integration
async def test_owner_scope_and_operation_family_are_deny_by_default(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _graph(
        r7_database,
        r7_handoff_module,
    )
    wrong_owner_id = await _create_user(r7_database, owner=True)
    reviewer_id = await _create_user(r7_database, reviewer=True)
    wrong_owner_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
        user_id=wrong_owner_id,
    )
    reviewer_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.REVIEWER,
        operation_kind=R7OperationKind.REVIEWER_RECOMMENDATION_RECORD,
        user_id=reviewer_id,
    )
    service_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )
    command = R7SourceReferenceCommand(
        job_id=graph.job_id,
        subject_identity_version_id=graph.subject_id,
        reference_key="authority-negative",
        version_number=1,
        supersedes_id=None,
        source_identifier="https://example.test/authority-negative",
        source_type="url",
        source_role="generation_input",
        author_publisher="Synthetic",
        accessed_on=date(2026, 11, 3),
        rights_metadata={"licence": "cc0-1.0"},
        restrictions=(),
        retained_asset_checksum=None,
        retention_permission_reference=None,
        audit_correlation_id=uuid4(),
    )
    evidence = R7RightsEvidenceService()
    for actor_id in (wrong_owner_actor.id, reviewer_actor.id, service_actor.id):
        async with r7_database.sessions.begin() as session:
            actor = await session.get(R7OperationActor, actor_id)
            assert actor is not None
            with pytest.raises(R7AuthorityDenied):
                await evidence.record_source_reference(session, actor=actor, command=command)

    async with r7_database.sessions.begin() as session:
        owner = await session.get(User, graph.owner_id)
        actor = await _operation_actor(
            session,
            user_id=graph.owner_id,
            operation=R7OperationKind.SOURCE_REFERENCE_RECORD,
        )
        assert owner is not None
        owner.status = UserStatus.DISABLED
        await session.flush([owner])
        with pytest.raises(R7AuthorityDenied):
            await evidence.record_source_reference(session, actor=actor, command=command)

    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(R7SourceReferenceVersion)
                .where(R7SourceReferenceVersion.reference_key == "authority-negative")
            )
            == 0
        )


@pytest.mark.integration
async def test_direct_sql_dispatch_cannot_bypass_legacy_incomplete_rights(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _graph(
        r7_database,
        r7_handoff_module,
        legacy_rights=True,
    )
    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                text("SELECT r7e_packet_is_eligible(:packet_id)"),
                {"packet_id": graph.packet_id},
            )
            is False
        )
    with pytest.raises(DBAPIError):
        async with r7_database.sessions.begin() as session:
            await session.execute(
                text("UPDATE r7_render_handoffs SET state = 'dispatched' WHERE id = :id"),
                {"id": graph.handoff_id},
            )
    async with r7_database.sessions() as session:
        handoff = await session.get(R7RenderHandoff, graph.handoff_id)
        assert handoff is not None and handoff.state == "prepared"


@pytest.mark.integration
async def test_exact_packet_limit_rejects_bytes_and_operator_file_before_enqueue(
    r7_database,
    r7e_settings: Settings,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _graph(
        r7_database,
        r7_handoff_module,
        packet_max_bytes=100,
    )
    storage = MemoryStorage()
    service = R7HandoffService(r7_database.sessions, storage, r7e_settings)
    await service.dispatch(R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id))
    body = _png()
    assert len(body) > 100
    with pytest.raises(R7HandoffError, match="packet_max_bytes_exceeded"):
        await service.enqueue_result(
            R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=uuid4(),
                body=body,
                claimed_media_type="image/png",
                provider_result_reference="r7e-test:oversized-bytes",
            )
        )
    oversized = tmp_path / "oversized.png"
    oversized.write_bytes(b"x" * 101)
    with pytest.raises(R7HandoffError, match="packet_max_bytes_exceeded"):
        await service.enqueue_result_file(
            R7ResultFileIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=uuid4(),
                input_path=oversized,
                claimed_media_type="image/png",
                provider_result_reference="r7e-test:oversized-file",
            )
        )
    assert storage.objects == {}
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0


@pytest.mark.integration
async def test_exact_qa_can_complete_attempt_without_product_effects(
    r7_database,
    r7e_settings: Settings,
) -> None:  # type: ignore[no-untyped-def]
    ready = await _ready_result(r7_database, r7e_settings)
    technical_id, factual_id = await _record_qa(r7_database, r7e_settings, ready)
    service = R7QaService(ready.storage, r7e_settings)
    async with r7_database.sessions.begin() as session:
        attempt_actor = await session.get(R7OperationActor, ready.graph.attempt_actor_id)
        assert attempt_actor is not None
        completed = await service.complete_attempt(
            session,
            actor=attempt_actor,
            command=R7CompleteAttemptCommand(
                job_id=ready.graph.job_id,
                attempt_id=ready.graph.attempt_id,
                external_result_id=ready.ingress.external_result_id,
                technical_qa_result_id=technical_id,
                factual_visual_qa_result_id=factual_id,
                expected_version=5,
                idempotency_key=uuid4(),
                audit_correlation_id=uuid4(),
            ),
        )
        assert completed.state == R7AttemptState.COMPLETED

    async with r7_database.sessions() as session:
        technical = await session.get(R7TechnicalQaResult, technical_id)
        assert technical is not None and technical.outcome == "pass"
        assert technical.policy_version == R7_RIGHTS_POLICY_VERSION
        serialized = repr(technical.checks_json).lower()
        assert all(
            sentinel not in serialized
            for sentinel in ("storage_key", "token", "credential", "private_media")
        )
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaDecision)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaItemPublication))
            == 0
        )


@pytest.mark.integration
async def test_changed_storage_bytes_and_non_test_stub_fail_closed(
    r7_database,
    r7e_settings: Settings,
) -> None:  # type: ignore[no-untyped-def]
    ready = await _ready_result(r7_database, r7e_settings)
    result_key = f"r7-results/{ready.graph.job_id}/{ready.ingress.external_result_id}/output"
    ready.storage.objects[result_key] = b"not-a-raster"
    service = R7QaService(ready.storage, r7e_settings)
    production_service = R7QaService(
        ready.storage,
        r7e_settings.model_copy(update={"environment": RuntimeEnvironment.PRODUCTION}),
    )
    async with r7_database.sessions.begin() as session:
        technical_actor = await session.get(R7OperationActor, ready.technical_actor_id)
        factual_actor = await session.get(R7OperationActor, ready.factual_actor_id)
        assert technical_actor is not None and factual_actor is not None
        technical = await service.record_technical_qa(
            session,
            actor=technical_actor,
            command=R7TechnicalQaCommand(
                job_id=ready.graph.job_id,
                subject_identity_version_id=ready.graph.subject_id,
                generation_packet_id=ready.graph.packet_id,
                attempt_id=ready.graph.attempt_id,
                external_result_id=ready.ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                audit_correlation_id=uuid4(),
            ),
        )
        assert technical.outcome == "fail"
        factual_command = R7FactualQaCommand(
            job_id=ready.graph.job_id,
            subject_identity_version_id=ready.graph.subject_id,
            generation_packet_id=ready.graph.packet_id,
            external_result_id=ready.ingress.external_result_id,
            run_number=1,
            supersedes_id=None,
            evidence_mode="deterministic_test_stub",
            findings=(
                {"code": "identity_consistent", "outcome": "pass"},
                {"code": "geometry_consistent", "outcome": "pass"},
                {"code": "colour_consistent", "outcome": "pass"},
                {"code": "markings_consistent", "outcome": "pass"},
            ),
            model_version=R7_TEST_STUB_MODEL_VERSION,
            operator_evidence_reference=None,
            audit_correlation_id=uuid4(),
        )
        with pytest.raises(R7AuthorityDenied, match="test_stub_environment_denied"):
            await production_service.record_factual_qa(
                session, actor=factual_actor, command=factual_command
            )
        factual = await service.record_factual_qa(
            session, actor=factual_actor, command=factual_command
        )

    async with r7_database.sessions.begin() as session:
        attempt_actor = await session.get(R7OperationActor, ready.graph.attempt_actor_id)
        assert attempt_actor is not None
        with pytest.raises(R7EligibilityError, match="qa_not_eligible"):
            await service.complete_attempt(
                session,
                actor=attempt_actor,
                command=R7CompleteAttemptCommand(
                    job_id=ready.graph.job_id,
                    attempt_id=ready.graph.attempt_id,
                    external_result_id=ready.ingress.external_result_id,
                    technical_qa_result_id=technical.id,
                    factual_visual_qa_result_id=factual.id,
                    expected_version=5,
                    idempotency_key=uuid4(),
                    audit_correlation_id=uuid4(),
                ),
            )
    async with r7_database.sessions() as session:
        attempt = await session.get(R7RenderAttempt, ready.graph.attempt_id)
        assert attempt is not None and attempt.state == R7AttemptState.QA_PENDING
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0


@pytest.mark.integration
async def test_database_rejects_qa_evidence_from_wrong_actor_family(
    r7_database,
    r7e_settings: Settings,
) -> None:  # type: ignore[no-untyped-def]
    ready = await _ready_result(r7_database, r7e_settings)
    owner_actor_id: UUID
    async with r7_database.sessions() as session:
        owner_actor = await _operation_actor(
            session,
            user_id=ready.graph.owner_id,
            operation=R7OperationKind.SOURCE_REFERENCE_RECORD,
        )
        owner_actor_id = owner_actor.id
    with pytest.raises(DBAPIError):
        async with r7_database.sessions.begin() as session:
            packet = await session.get(R7GenerationPacket, ready.graph.packet_id)
            result = await session.get(R7ExternalResultReceipt, ready.ingress.external_result_id)
            assert packet is not None and result is not None
            session.add(
                R7TechnicalQaResult(
                    job_id=ready.graph.job_id,
                    external_result_id=ready.ingress.external_result_id,
                    generation_packet_id=ready.graph.packet_id,
                    result_checksum=ready.ingress.checksum,
                    packet_checksum=packet.packet_checksum,
                    instruction_checksum=packet.instruction_checksum,
                    reference_set_fingerprint=packet.reference_set_fingerprint,
                    output_constraints_fingerprint=canonical_sha256(
                        packet.packet_json["output_constraints"]
                    ),
                    byte_size=result.byte_size,
                    media_type=result.media_type,
                    width=result.width,
                    height=result.height,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    run_number=1,
                    ruleset_version="forged-v1",
                    tool_version="forged-v1",
                    outcome="pass",
                    evidence_checksum=b"e" * 32,
                    checks_json=[{"code": "forged", "outcome": "pass"}],
                    created_by_actor_id=owner_actor_id,
                    audit_correlation_id=uuid4(),
                )
            )
            await session.flush()

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7TechnicalQaResult)) == 0
        assert await session.scalar(select(func.count()).select_from(R7RightsDisposition)) == 1


@pytest.mark.integration
async def test_database_rejects_incomplete_v2_factual_rubric(
    r7_database,
    r7e_settings: Settings,
) -> None:  # type: ignore[no-untyped-def]
    ready = await _ready_result(r7_database, r7e_settings)
    with pytest.raises(DBAPIError):
        async with r7_database.sessions.begin() as session:
            packet = await session.get(R7GenerationPacket, ready.graph.packet_id)
            result = await session.get(R7ExternalResultReceipt, ready.ingress.external_result_id)
            assert packet is not None and result is not None
            session.add(
                R7FactualVisualQaResult(
                    job_id=ready.graph.job_id,
                    subject_identity_version_id=ready.graph.subject_id,
                    generation_packet_id=packet.id,
                    external_result_id=result.id,
                    subject_fingerprint=b"i" * 32,
                    packet_checksum=packet.packet_checksum,
                    instruction_checksum=packet.instruction_checksum,
                    reference_set_fingerprint=packet.reference_set_fingerprint,
                    result_checksum=result.output_checksum,
                    ruleset_version=R7_FACTUAL_QA_RULESET_VERSION,
                    model_version=R7_TEST_STUB_MODEL_VERSION,
                    tool_version=R7_QA_TOOL_VERSION,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    evidence_mode="deterministic_test_stub",
                    run_number=1,
                    outcome="pass",
                    evidence_checksum=b"e" * 32,
                    findings_json=[{"code": "identity_consistent", "outcome": "pass"}],
                    created_by_actor_id=ready.factual_actor_id,
                    audit_correlation_id=uuid4(),
                )
            )
            await session.flush()

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7FactualVisualQaResult)) == 0
