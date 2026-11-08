"""PostgreSQL coverage for the bounded R7B state and authority foundation."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media_review import public_rows_from_cohort_publications
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueIllustrationJob,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaStatus,
)
from scale_model_collection.r7_media_recovery import (
    MACHINES,
    R7ActorKind,
    R7AttemptCorrectionOutcome,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7CandidateRegistrationOutcome,
    R7CompensationOutcome,
    R7Conflict,
    R7ConsumeCorrectionCommand,
    R7CreateJobCommand,
    R7ExternalResultQuarantineOutcome,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7InvalidTransition,
    R7OperationKind,
    R7OperationRequest,
    R7ResourceKind,
    R7TransitionOutcome,
    canonical_reference_record_checksum,
    canonical_sha256,
    item_facts_fingerprint,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CorrectionRequest,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7ReviewerRecommendation,
    R7RightsDisposition,
    R7RollbackEvent,
    R7SourceReferenceVersion,
    R7StateTransitionAudit,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7_OWNER_POLICY_CAPABILITY,
    R7_RIGHTS_POLICY_VERSION,
    canonical_r7e_disposition_fingerprint,
    canonical_r7e_reference_checksum,
)
from scale_model_collection.security import utcnow

R7_TABLES = (
    "r7_compensation_targets",
    "r7_compensation_authorizations",
    "r7_owner_recovery_grants",
    "r7_rollback_events",
    "r7_reviewer_recommendations",
    "r7_cleanup_events",
    "r7_correction_requests",
    "r7_candidate_registration_stage_events",
    "r7_candidate_registration_operations",
    "r7_technical_qa_results",
    "r7_factual_visual_qa_results",
    "r7_external_result_receipts",
    "r7_render_handoffs",
    "r7_generation_packet_references",
    "r7_legal_review_cases",
    "r7_rights_dispositions",
    "r7_render_attempts",
    "r7_source_reference_versions",
    "r7_generation_packets",
    "r7_subject_identity_versions",
    "r7_state_transition_audits",
    "r7_media_recovery_jobs",
    "r7_operation_actors",
)


@pytest.fixture
async def r7_database() -> AsyncIterator[Database]:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE "
                + ", ".join(R7_TABLES)
                + ", background_jobs, audit_events, catalogue_illustration_jobs, "
                "catalogue_media, catalogue_items, catalogue_manufacturers, collections, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    try:
        yield database
    finally:
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "TRUNCATE "
                    + ", ".join(R7_TABLES)
                    + ", background_jobs, audit_events, catalogue_illustration_jobs, "
                    "catalogue_media, catalogue_items, catalogue_manufacturers, collections, users "
                    "RESTART IDENTITY CASCADE"
                )
            )
            remaining = await connection.scalar(
                text(
                    "SELECT (SELECT count(*) FROM r7_media_recovery_jobs) + "
                    "(SELECT count(*) FROM r7_operation_actors) + "
                    "(SELECT count(*) FROM r7_source_reference_versions)"
                )
            )
            assert remaining == 0
        await database.dispose()


async def _owner_and_item(database: Database) -> tuple[UUID, UUID]:
    owner_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_owner_admin, "
                "is_catalogue_reviewer) VALUES "
                "(:owner, :collection, :email, 'hash', 'en', 'EUR', 'active', true, true)"
            ),
            {
                "owner": owner_id,
                "collection": collection_id,
                "email": f"r7-owner-{owner_id}@example.test",
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:collection, :owner, 'R7 synthetic', :slug, true)"
            ),
            {"owner": owner_id, "collection": collection_id, "slug": f"r7-{owner_id}"},
        )
    async with database.sessions.begin() as session:
        mutations = CatalogueMutationService(session)
        manufacturer = await mutations.create_manufacturer(f"R7 maker {uuid4()}")
        item = await mutations.create_item(
            manufacturer_id=manufacturer.id, name=f"R7 synthetic item {uuid4()}"
        )
    return owner_id, item.id


async def _actor(
    database: Database,
    *,
    actor_kind: R7ActorKind,
    authority_kind: R7AuthorityKind,
    operation_kind: R7OperationKind,
    user_id: UUID | None = None,
    identity: str | None = None,
) -> R7OperationActor:
    async with database.sessions.begin() as session:
        actor = R7OperationActor(
            actor_kind=actor_kind,
            authority_kind=authority_kind,
            user_id=user_id,
            non_user_identity=identity,
            operation_kind=operation_kind,
            audit_correlation_id=uuid4(),
        )
        session.add(actor)
        await session.flush([actor])
    return actor


@pytest.mark.integration
async def test_postgresql_transition_matrix_matches_every_python_edge(
    r7_database: Database,
) -> None:
    table_by_resource = {
        R7ResourceKind.JOB: "r7_media_recovery_jobs",
        R7ResourceKind.HANDOFF: "r7_render_handoffs",
        R7ResourceKind.ATTEMPT: "r7_render_attempts",
        R7ResourceKind.EXTERNAL_RESULT: "r7_external_result_receipts",
        R7ResourceKind.CORRECTION: "r7_correction_requests",
        R7ResourceKind.CANDIDATE_REGISTRATION: "r7_candidate_registration_operations",
        R7ResourceKind.CLEANUP: "r7_cleanup_events",
        R7ResourceKind.ROLLBACK: "r7_rollback_events",
    }
    checked = 0
    async with r7_database.sessions() as session:
        for resource_kind, machine in MACHINES.items():
            states = set(machine.transitions) | set(machine.terminal)
            for current in states:
                for target in states:
                    postgres_allows = await session.scalar(
                        text("SELECT r7_state_transition_allowed(:table, :current, :target)"),
                        {
                            "table": table_by_resource[resource_kind],
                            "current": current.value,
                            "target": target.value,
                        },
                    )
                    assert postgres_allows is machine.allows(current, target), (
                        resource_kind,
                        current,
                        target,
                    )
                    checked += 1
    assert checked == sum(
        len(set(machine.transitions) | set(machine.terminal)) ** 2 for machine in MACHINES.values()
    )


def _job_command(owner_id: UUID, item_id: UUID, *, key: UUID | None = None) -> R7CreateJobCommand:
    return R7CreateJobCommand(
        catalogue_item_id=item_id,
        authorized_owner_user_id=owner_id,
        idempotency_key=key or uuid4(),
        manifest_version="r7b-test-v1",
        manifest_fingerprint=b"m" * 32,
        authorization_reference=f"owner-intent:{owner_id}",
        authorization_fingerprint=b"a" * 32,
        expected_item_facts_fingerprint=b"i" * 32,
        attempt_ceiling=3,
        request_fingerprint=b"q" * 32,
        audit_correlation_id=uuid4(),
    )


def _transition(
    *,
    operation: R7OperationKind,
    resource: R7ResourceKind,
    job_id: UUID,
    resource_id: UUID,
    current: str,
    target: str,
    version: int,
    authorization_reference: str,
    key: UUID | None = None,
    fingerprint: bytes = b"t" * 32,
    failure_code: str | None = None,
    outcome: R7TransitionOutcome | None = None,
) -> R7OperationRequest:
    return R7OperationRequest(
        operation_kind=operation,
        job_id=job_id,
        resource_kind=resource,
        resource_id=resource_id,
        expected_state=current,
        target_state=target,
        expected_version=version,
        idempotency_key=key or uuid4(),
        request_fingerprint=fingerprint,
        authorization_reference=authorization_reference,
        audit_correlation_id=uuid4(),
        failure_code=failure_code,
        outcome=outcome,
    )


@pytest.mark.integration
async def test_job_idempotency_exact_transitions_audit_and_terminal_behavior(
    r7_database: Database,
) -> None:
    owner_id, item_id = await _owner_and_item(r7_database)
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    owner_transition = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    service_transition = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions() as session:
        current_item = await session.get(CatalogueItem, item_id)
        assert current_item is not None
        current_item_fingerprint = item_facts_fingerprint(current_item)
    command = R7CreateJobCommand(
        **{
            **_job_command(owner_id, item_id).__dict__,
            "expected_item_facts_fingerprint": current_item_fingerprint,
        }
    )

    async def create_once() -> bool:
        async with r7_database.sessions.begin() as session:
            actor = await session.get(R7OperationActor, create_actor.id)
            assert actor is not None
            result = await repository.create_job(session, actor=actor, command=command)
            return result.replayed

    assert sorted(await asyncio.gather(create_once(), create_once())) == [False, True]
    async with r7_database.sessions() as session:
        jobs = list(await session.scalars(select(R7MediaRecoveryJob)))
        assert len(jobs) == 1
        job_id = jobs[0].id
        authorization_reference = jobs[0].authorization_reference

    conflicting = R7CreateJobCommand(**{**command.__dict__, "manifest_fingerprint": b"x" * 32})
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.create_job(session, actor=actor, command=conflicting)

    ready_key = uuid4()
    ready_request = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="draft",
        target="ready",
        version=1,
        authorization_reference=authorization_reference,
        key=ready_key,
    )
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="transition actor authority"):
            async with session.begin_nested():
                await session.execute(
                    update(R7MediaRecoveryJob)
                    .where(R7MediaRecoveryJob.id == job_id)
                    .values(
                        state="ready",
                        lock_version=2,
                        last_transition_actor_id=service_transition.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"d" * 32,
                        last_transition_from_state="draft",
                        last_transition_at=datetime.now(UTC),
                    )
                )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, owner_transition.id)
        assert actor is not None
        row, replayed = await repository.transition(session, actor=actor, request=ready_request)
        assert row.state == "ready" and row.lock_version == 2 and replayed is False
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, owner_transition.id)
        assert actor is not None
        row, replayed = await repository.transition(session, actor=actor, request=ready_request)
        assert row.state == "ready" and replayed is True
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, service_transition.id)
        assert actor is not None
        with pytest.raises(R7AuthorityDenied, match="job_authorization_owner_required"):
            await repository.transition(session, actor=actor, request=ready_request)

    running_request = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="ready",
        target="running",
        version=2,
        authorization_reference=authorization_reference,
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, service_transition.id)
        assert actor is not None
        row, replayed = await repository.transition(session, actor=actor, request=running_request)
        assert row.state == "running" and row.lock_version == 3 and replayed is False

    stale = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="ready",
        target="running",
        version=2,
        authorization_reference=authorization_reference,
        fingerprint=b"z" * 32,
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, service_transition.id)
        assert actor is not None
        with pytest.raises(R7Conflict, match="stale_state_version"):
            await repository.transition(session, actor=actor, request=stale)

    complete = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="running",
        target="completed",
        version=3,
        authorization_reference=authorization_reference,
    )
    async with r7_database.sessions.begin() as session:
        owner_actor = await session.get(R7OperationActor, owner_transition.id)
        assert owner_actor is not None
        with pytest.raises(R7AuthorityDenied, match="job_execution_service_required"):
            await repository.transition(session, actor=owner_actor, request=complete)
        service_actor = await session.get(R7OperationActor, service_transition.id)
        assert service_actor is not None
        row, _ = await repository.transition(session, actor=service_actor, request=complete)
        assert row.state == "completed"

    terminal_reopen = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="completed",
        target="running",
        version=4,
        authorization_reference=authorization_reference,
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, service_transition.id)
        assert actor is not None
        with pytest.raises(R7InvalidTransition, match="transition_not_allowed"):
            await repository.transition(session, actor=actor, request=terminal_reopen)
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7MediaRecoveryJob)) == 1
        assert await session.scalar(select(func.count()).select_from(R7StateTransitionAudit)) == 3


@pytest.mark.integration
async def test_all_r7_concepts_persist_with_immutable_evidence_and_restrictive_links(
    r7_database: Database,
) -> None:
    owner_id, item_id = await _owner_and_item(r7_database)
    operation_actors: dict[R7OperationKind, R7OperationActor] = {}
    for operation in R7OperationKind:
        if operation == R7OperationKind.REVIEWER_RECOMMENDATION_RECORD:
            actor_kind, authority, user_id, identity = (
                R7ActorKind.USER,
                R7AuthorityKind.REVIEWER,
                owner_id,
                None,
            )
        elif operation in {
            R7OperationKind.RESULT_TRANSITION,
            R7OperationKind.TECHNICAL_QA_RECORD,
            R7OperationKind.FACTUAL_QA_RECORD,
        }:
            actor_kind, authority, user_id, identity = (
                R7ActorKind.WORKER,
                R7AuthorityKind.BOUNDED_WORKER,
                None,
                "r7-ingress-worker",
            )
        elif operation in {
            R7OperationKind.HANDOFF_TRANSITION,
            R7OperationKind.ATTEMPT_TRANSITION,
            R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
        }:
            actor_kind, authority, user_id, identity = (
                R7ActorKind.SERVICE,
                R7AuthorityKind.BOUNDED_SERVICE,
                None,
                "r7-orchestrator",
            )
        elif operation in {R7OperationKind.CLEANUP_TRANSITION, R7OperationKind.ROLLBACK_TRANSITION}:
            actor_kind, authority, user_id, identity = (
                R7ActorKind.SYSTEM_RECOVERY,
                R7AuthorityKind.SYSTEM_RECOVERY,
                None,
                "r7-recovery",
            )
        else:
            actor_kind, authority, user_id, identity = (
                R7ActorKind.USER,
                R7AuthorityKind.OWNER,
                owner_id,
                None,
            )
        operation_actors[operation] = await _actor(
            r7_database,
            actor_kind=actor_kind,
            authority_kind=authority,
            operation_kind=operation,
            user_id=user_id,
            identity=identity,
        )
    correction_service_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        identity="r7-orchestrator",
    )
    job_service_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )

    repository = R7FoundationRepository()
    async with r7_database.sessions() as session:
        current_item = await session.get(CatalogueItem, item_id)
        assert current_item is not None
        current_item_fingerprint = item_facts_fingerprint(current_item)
    command = R7CreateJobCommand(
        **{
            **_job_command(owner_id, item_id).__dict__,
            "expected_item_facts_fingerprint": current_item_fingerprint,
        }
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, operation_actors[R7OperationKind.JOB_CREATE].id)
        assert actor is not None
        result = await repository.create_job(session, actor=actor, command=command)
        job = result.resource
        subject = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="synthetic exact model",
            granularity="exact_modification",
            facts_fingerprint=current_item_fingerprint,
            identity_fingerprint=b"n" * 32,
            identity_json={"name": "Synthetic exact model"},
            created_by_actor_id=operation_actors[R7OperationKind.SUBJECT_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        reference_checksum = canonical_r7e_reference_checksum(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="reference-1",
            source_identifier="https://example.test/reference",
            canonical_source_identifier="https://example.test/reference",
            source_type="url",
            source_role="generation_input",
            author_publisher="Synthetic archive",
            accessed_on=date(2026, 11, 1),
            rights_metadata={"licence": "public-domain"},
            restrictions=[],
            version=1,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            retained_asset_checksum=None,
            retention_permission_reference=None,
        )
        reference = R7SourceReferenceVersion(
            schema_version=2,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="reference-1",
            version_number=1,
            source_identifier="https://example.test/reference",
            canonical_source_identifier="https://example.test/reference",
            source_type="url",
            source_role="generation_input",
            author_publisher="Synthetic archive",
            accessed_on=date(2026, 11, 1),
            rights_metadata_json={"licence": "public-domain"},
            restrictions_json=[],
            reference_record_checksum=reference_checksum,
            retained_asset_checksum=None,
            retained_asset_allowed=False,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            created_by_actor_id=operation_actors[R7OperationKind.SOURCE_REFERENCE_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(reference)
        await session.flush([reference])
        rights_decided_at = datetime.now(UTC)
        rights_fingerprint = canonical_r7e_disposition_fingerprint(
            source_reference_id=reference.id,
            source_reference_checksum=reference.reference_record_checksum,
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
            decided_at=rights_decided_at,
            policy_version=R7_RIGHTS_POLICY_VERSION,
        )
        rights = R7RightsDisposition(
            source_reference_version_id=reference.id,
            version_number=1,
            disposition="allowed",
            restrictions_json=[],
            source_reference_checksum=reference.reference_record_checksum,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            licence_policy_identifier="public-domain",
            attribution_required=False,
            transformation_use="generation_and_transformation",
            decision_capability=R7_OWNER_POLICY_CAPABILITY,
            decision_authority="owner",
            decision_authority_user_id=owner_id,
            decision_reference="synthetic-owner-decision",
            decided_at=rights_decided_at,
            disposition_fingerprint=rights_fingerprint,
            created_by_actor_id=operation_actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        packet = R7GenerationPacket(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=b"p" * 32,
            instruction_checksum=b"u" * 32,
            reference_set_fingerprint=None,
            transformation_description="Synthetic test transformation; no provider call.",
            sanitized_for_provider=True,
            packet_json={"subject": "synthetic", "references": ["reference-1"]},
            created_by_actor_id=operation_actors[R7OperationKind.PACKET_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add_all([rights, packet])
        await session.flush([rights, packet])
        packet_audit = uuid4()
        session.add(
            R7GenerationPacketReference(
                packet_id=packet.id,
                source_reference_version_id=reference.id,
                rights_disposition_id=rights.id,
                ordinal=1,
                created_by_actor_id=operation_actors[R7OperationKind.PACKET_RECORD].id,
                audit_correlation_id=packet_audit,
            )
        )
        await session.flush()
        packet_owner = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.PACKET_RECORD].id
        )
        assert packet_owner is not None
        await repository.seal_generation_packet(
            session,
            actor=packet_owner,
            job_id=job.id,
            packet_id=packet.id,
            audit_correlation_id=packet_audit,
        )
        owner_job_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.JOB_TRANSITION].id
        )
        service_job_actor = await session.get(R7OperationActor, job_service_actor.id)
        assert owner_job_actor is not None and service_job_actor is not None
        await repository.transition(
            session,
            actor=owner_job_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current="draft",
                target="ready",
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=service_job_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current="ready",
                target="running",
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        attempt = R7RenderAttempt(
            job_id=job.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            ordinal=1,
            attempt_ceiling=3,
            packet_checksum=packet.packet_checksum,
            state="prepared",
            request_fingerprint=b"1" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.ATTEMPT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(attempt)
        await session.flush([attempt])
        handoff = R7RenderHandoff(
            job_id=job.id,
            attempt_id=attempt.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            provider="synthetic-provider-metadata",
            model="synthetic-model-metadata",
            model_version="test-v1",
            handoff_mode="interactive",
            expected_packet_checksum=packet.packet_checksum,
            deadline_at=datetime.now(UTC) + timedelta(hours=1),
            state="prepared",
            request_fingerprint=b"2" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.HANDOFF_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff)
        await session.flush([handoff])
        handoff_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.HANDOFF_TRANSITION].id
        )
        assert handoff_actor is not None
        dispatch_key = uuid4()
        dispatch = _transition(
            operation=R7OperationKind.HANDOFF_TRANSITION,
            resource=R7ResourceKind.HANDOFF,
            job_id=job.id,
            resource_id=handoff.id,
            current="prepared",
            target="dispatched",
            version=1,
            authorization_reference=job.authorization_reference,
            key=dispatch_key,
            outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"h" * 32),
        )
        transitioned_handoff, replayed = await repository.transition(
            session, actor=handoff_actor, request=dispatch
        )
        assert isinstance(transitioned_handoff, R7RenderHandoff)
        assert transitioned_handoff.provider_receipt_fingerprint == b"h" * 32
        assert replayed is False
        transitioned_handoff, replayed = await repository.transition(
            session, actor=handoff_actor, request=dispatch
        )
        assert transitioned_handoff.state == "dispatched" and replayed is True
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.transition(
                session,
                actor=handoff_actor,
                request=R7OperationRequest(
                    **{
                        **dispatch.__dict__,
                        "outcome": R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"x" * 32),
                    }
                ),
            )
        await repository.transition(
            session,
            actor=handoff_actor,
            request=_transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=job.id,
                resource_id=handoff.id,
                current="dispatched",
                target="acknowledged",
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=handoff_actor,
            request=_transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=job.id,
                resource_id=handoff.id,
                current="acknowledged",
                target="result_received",
                version=3,
                authorization_reference=job.authorization_reference,
            ),
        )
        external_result = R7ExternalResultReceipt(
            job_id=job.id,
            attempt_id=attempt.id,
            handoff_id=handoff.id,
            idempotency_key=uuid4(),
            provider_result_reference="synthetic:receipt:1",
            output_checksum=b"o" * 32,
            byte_size=100,
            media_type="image/png",
            width=100,
            height=100,
            quarantine_locator_fingerprint=None,
            received_at=datetime.now(UTC),
            state="received",
            request_fingerprint=b"3" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.RESULT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(external_result)
        await session.flush([external_result])
        result_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.RESULT_TRANSITION].id
        )
        assert result_actor is not None
        await repository.transition(
            session,
            actor=result_actor,
            request=_transition(
                operation=R7OperationKind.RESULT_TRANSITION,
                resource=R7ResourceKind.EXTERNAL_RESULT,
                job_id=job.id,
                resource_id=external_result.id,
                current="received",
                target="quarantined",
                version=1,
                authorization_reference=job.authorization_reference,
                outcome=R7ExternalResultQuarantineOutcome(quarantine_locator_fingerprint=b"l" * 32),
            ),
        )
        await repository.transition(
            session,
            actor=result_actor,
            request=_transition(
                operation=R7OperationKind.RESULT_TRANSITION,
                resource=R7ResourceKind.EXTERNAL_RESULT,
                job_id=job.id,
                resource_id=external_result.id,
                current="quarantined",
                target="accepted_for_qa",
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        technical = R7TechnicalQaResult(
            job_id=job.id,
            external_result_id=external_result.id,
            result_checksum=external_result.output_checksum,
            ruleset_version="technical-test-v1",
            tool_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"v" * 32,
            checks_json=[{"check": "shape", "outcome": "pass"}],
            created_by_actor_id=operation_actors[R7OperationKind.TECHNICAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        factual = R7FactualVisualQaResult(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            generation_packet_id=packet.id,
            external_result_id=external_result.id,
            subject_fingerprint=subject.identity_fingerprint,
            packet_checksum=packet.packet_checksum,
            result_checksum=external_result.output_checksum,
            ruleset_version="factual-test-v1",
            model_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"f" * 32,
            findings_json=[],
            created_by_actor_id=operation_actors[R7OperationKind.FACTUAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add_all([technical, factual])
        await session.flush([technical, factual])
        attempt_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.ATTEMPT_TRANSITION].id
        )
        assert attempt_actor is not None
        for version, current, target in (
            (1, "prepared", "handoff_pending"),
            (2, "handoff_pending", "rendering"),
            (3, "rendering", "result_received"),
            (4, "result_received", "qa_pending"),
        ):
            await repository.transition(
                session,
                actor=attempt_actor,
                request=_transition(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    resource=R7ResourceKind.ATTEMPT,
                    job_id=job.id,
                    resource_id=attempt.id,
                    current=current,
                    target=target,
                    version=version,
                    authorization_reference=job.authorization_reference,
                ),
            )
        correction = R7CorrectionRequest(
            job_id=job.id,
            failed_attempt_id=attempt.id,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            idempotency_key=uuid4(),
            instructions_checksum=b"c" * 32,
            instructions_json=[{"field": "geometry", "action": "review"}],
            next_attempt_ceiling=3,
            state="open",
            request_fingerprint=b"4" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.CORRECTION_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(correction)
        await session.flush([correction])
        await repository.transition(
            session,
            actor=attempt_actor,
            request=_transition(
                operation=R7OperationKind.ATTEMPT_TRANSITION,
                resource=R7ResourceKind.ATTEMPT,
                job_id=job.id,
                resource_id=attempt.id,
                current="qa_pending",
                target="correction_required",
                version=5,
                authorization_reference=job.authorization_reference,
                outcome=R7AttemptCorrectionOutcome(correction_request_id=correction.id),
            ),
        )
        owner_correction_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.CORRECTION_TRANSITION].id
        )
        service_correction_actor = await session.get(R7OperationActor, correction_service_actor.id)
        assert owner_correction_actor is not None and service_correction_actor is not None
        await repository.transition(
            session,
            actor=owner_correction_actor,
            request=_transition(
                operation=R7OperationKind.CORRECTION_TRANSITION,
                resource=R7ResourceKind.CORRECTION,
                job_id=job.id,
                resource_id=correction.id,
                current="open",
                target="accepted",
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        consume_command = R7ConsumeCorrectionCommand(
            job_id=job.id,
            correction_request_id=correction.id,
            expected_version=2,
            idempotency_key=uuid4(),
            request_fingerprint=b"z" * 32,
            authorization_reference=job.authorization_reference,
            audit_correlation_id=uuid4(),
        )
        consumed = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=service_correction_actor,
            attempt_actor=attempt_actor,
            command=consume_command,
        )
        assert consumed.correction.state == "consumed"
        assert consumed.next_attempt.ordinal == 2
        assert consumed.next_attempt.correction_request_id == correction.id
        assert consumed.replayed is False
        replayed_consumption = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=service_correction_actor,
            attempt_actor=attempt_actor,
            command=consume_command,
        )
        assert replayed_consumption.replayed is True
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.consume_correction_and_create_attempt(
                session,
                correction_actor=service_correction_actor,
                attempt_actor=attempt_actor,
                command=R7ConsumeCorrectionCommand(
                    **{
                        **consume_command.__dict__,
                        "request_fingerprint": b"X" * 32,
                    }
                ),
            )

        media_id = uuid4()
        media = CatalogueMedia(
            id=media_id,
            catalogue_item_id=item_id,
            original_target_catalogue_item_id=item_id,
            submitter_user_id=owner_id,
            quarantine_storage_key=f"r7b-test-only/{media_id}/no-object",
            original_filename="not-created.png",
            declared_media_type="image/png",
            processing_status=CatalogueMediaStatus.AWAITING_UPLOAD,
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            sort_order=0,
            is_primary=False,
            upload_expires_at=utcnow() + timedelta(hours=1),
        )
        session.add(media)
        await session.flush([media])
        registration = R7CandidateRegistrationOperation(
            job_id=job.id,
            catalogue_item_id=item_id,
            external_result_id=external_result.id,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            idempotency_key=uuid4(),
            expected_item_facts_fingerprint=subject.facts_fingerprint,
            expected_output_checksum=external_result.output_checksum,
            rights_set_fingerprint=canonical_sha256([str(rights.id)]),
            qa_set_fingerprint=canonical_sha256([str(technical.id), str(factual.id)]),
            state="prepared",
            catalogue_media_id=None,
            request_fingerprint=b"5" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[
                R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION
            ].id,
            audit_correlation_id=uuid4(),
        )
        session.add(registration)
        await session.flush([registration])
        registration_actor = await session.get(
            R7OperationActor,
            operation_actors[R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION].id,
        )
        assert registration_actor is not None
        await repository.transition(
            session,
            actor=registration_actor,
            request=_transition(
                operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                resource=R7ResourceKind.CANDIDATE_REGISTRATION,
                job_id=job.id,
                resource_id=registration.id,
                current="prepared",
                target="registering",
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=registration_actor,
            request=_transition(
                operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                resource=R7ResourceKind.CANDIDATE_REGISTRATION,
                job_id=job.id,
                resource_id=registration.id,
                current="registering",
                target="registered",
                version=2,
                authorization_reference=job.authorization_reference,
                outcome=R7CandidateRegistrationOutcome(catalogue_media_id=media.id),
            ),
        )
        recommendation = R7ReviewerRecommendation(
            job_id=job.id,
            candidate_registration_id=registration.id,
            catalogue_media_id=media.id,
            review_fingerprint=b"w" * 32,
            outcome="needs_owner_review",
            reason="Synthetic recommendation evidence only.",
            created_by_actor_id=operation_actors[R7OperationKind.REVIEWER_RECOMMENDATION_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        cleanup = R7CleanupEvent(
            job_id=job.id,
            candidate_registration_id=registration.id,
            idempotency_key=uuid4(),
            target_manifest_fingerprint=b"k" * 32,
            target_count=1,
            reason_code="synthetic_test_cleanup",
            state="planned",
            request_fingerprint=b"6" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.CLEANUP_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(recommendation)
        await session.flush([recommendation])

    async with r7_database.sessions.begin() as session:
        assert await session.scalar(select(func.count()).select_from(R7MediaRecoveryJob)) == 1
        for model in (
            R7SubjectIdentityVersion,
            R7SourceReferenceVersion,
            R7RightsDisposition,
            R7GenerationPacket,
            R7RenderAttempt,
            R7RenderHandoff,
            R7ExternalResultReceipt,
            R7TechnicalQaResult,
            R7FactualVisualQaResult,
            R7CorrectionRequest,
            R7CandidateRegistrationOperation,
            R7ReviewerRecommendation,
            R7CleanupEvent,
            R7RollbackEvent,
        ):
            expected = (
                2
                if model is R7RenderAttempt
                else 0
                if model
                in {
                    R7CleanupEvent,
                    R7RollbackEvent,
                }
                else 1
            )
            assert await session.scalar(select(func.count()).select_from(model)) == expected

        for table_name, source_id, invalid_state in (
            ("r7_media_recovery_jobs", job.id, "completed"),
            ("r7_render_handoffs", handoff.id, "result_received"),
            ("r7_render_attempts", attempt.id, "completed"),
            ("r7_external_result_receipts", external_result.id, "accepted_for_qa"),
            ("r7_correction_requests", correction.id, "consumed"),
            ("r7_candidate_registration_operations", registration.id, "registered"),
        ):
            with pytest.raises(IntegrityError, match="initial state"):
                async with session.begin_nested():
                    await session.execute(
                        text(
                            f"INSERT INTO {table_name} SELECT "  # noqa: S608 - fixed test table
                            f"(jsonb_populate_record(NULL::{table_name}, to_jsonb(source) || "
                            "jsonb_build_object('id', CAST(:new_id AS text), "
                            "'idempotency_key', CAST(:key AS text), "
                            "'state', CAST(:state AS text)))).* "
                            f"FROM {table_name} source "
                            "WHERE source.id = CAST(:source_id AS uuid)"
                        ),
                        {
                            "new_id": uuid4(),
                            "key": uuid4(),
                            "state": invalid_state,
                            "source_id": source_id,
                        },
                    )

        subject_two = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=2,
            normalized_identity="synthetic alternate subject",
            granularity="base_vehicle",
            facts_fingerprint=b"A" * 32,
            identity_fingerprint=b"B" * 32,
            identity_json={"name": "Synthetic alternate subject"},
            created_by_actor_id=operation_actors[R7OperationKind.SUBJECT_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject_two)
        await session.flush([subject_two])
        reference_two = R7SourceReferenceVersion(
            job_id=job.id,
            subject_identity_version_id=subject_two.id,
            reference_key="reference-2",
            version_number=1,
            source_identifier="https://example.test/reference-2",
            source_type="url",
            source_role="visual_verification_only",
            author_publisher="Synthetic archive",
            accessed_on=date(2026, 11, 1),
            rights_metadata_json={"status": "allowed"},
            restrictions_json=[],
            reference_record_checksum=canonical_reference_record_checksum(
                source_identifier="https://example.test/reference-2",
                source_type="url",
                source_role="visual_verification_only",
                author_publisher="Synthetic archive",
                accessed_on="2026-11-01",
                rights_metadata={"status": "allowed"},
                restrictions=[],
                version=1,
            ),
            retained_asset_checksum=None,
            retained_asset_allowed=False,
            created_by_actor_id=operation_actors[R7OperationKind.SOURCE_REFERENCE_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(reference_two)
        await session.flush([reference_two])
        rights_two = R7RightsDisposition(
            source_reference_version_id=reference_two.id,
            version_number=1,
            disposition="allowed",
            restrictions_json=[],
            decision_authority="owner",
            decision_authority_user_id=owner_id,
            decision_reference="synthetic-owner-decision-2",
            decided_at=datetime.now(UTC),
            disposition_fingerprint=b"C" * 32,
            created_by_actor_id=operation_actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        packet_two = R7GenerationPacket(
            job_id=job.id,
            subject_identity_version_id=subject_two.id,
            packet_version=2,
            packet_checksum=b"D" * 32,
            instruction_checksum=b"E" * 32,
            reference_set_fingerprint=None,
            transformation_description="Second synthetic packet for lineage rejection.",
            sanitized_for_provider=True,
            packet_json={"subject": "alternate"},
            created_by_actor_id=operation_actors[R7OperationKind.PACKET_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add_all([rights_two, packet_two])
        await session.flush([rights_two, packet_two])

        with pytest.raises(DBAPIError, match="sealed packet membership"):
            async with session.begin_nested():
                session.add(
                    R7GenerationPacketReference(
                        packet_id=packet.id,
                        source_reference_version_id=reference_two.id,
                        rights_disposition_id=rights_two.id,
                        ordinal=2,
                        created_by_actor_id=operation_actors[R7OperationKind.PACKET_RECORD].id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        packet_two_audit = uuid4()
        session.add(
            R7GenerationPacketReference(
                packet_id=packet_two.id,
                source_reference_version_id=reference_two.id,
                rights_disposition_id=rights_two.id,
                ordinal=1,
                created_by_actor_id=operation_actors[R7OperationKind.PACKET_RECORD].id,
                audit_correlation_id=packet_two_audit,
            )
        )
        await session.flush()
        packet_owner = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.PACKET_RECORD].id
        )
        assert packet_owner is not None
        await repository.seal_generation_packet(
            session,
            actor=packet_owner,
            job_id=job.id,
            packet_id=packet_two.id,
            audit_correlation_id=packet_two_audit,
        )

        attempt_three = R7RenderAttempt(
            job_id=job.id,
            generation_packet_id=packet_two.id,
            idempotency_key=uuid4(),
            ordinal=3,
            attempt_ceiling=3,
            packet_checksum=packet_two.packet_checksum,
            state="prepared",
            request_fingerprint=b"G" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.ATTEMPT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(attempt_three)
        await session.flush([attempt_three])
        handoff_two = R7RenderHandoff(
            job_id=job.id,
            attempt_id=attempt_three.id,
            generation_packet_id=packet_two.id,
            idempotency_key=uuid4(),
            provider="synthetic-provider-metadata",
            model="synthetic-model-metadata",
            model_version="test-v2",
            handoff_mode="interactive",
            expected_packet_checksum=packet_two.packet_checksum,
            deadline_at=datetime.now(UTC) + timedelta(hours=1),
            state="prepared",
            request_fingerprint=b"H" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.HANDOFF_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff_two)
        await session.flush([handoff_two])

        with pytest.raises(IntegrityError, match="lineage"):
            async with session.begin_nested():
                session.add(
                    R7ExternalResultReceipt(
                        job_id=job.id,
                        attempt_id=attempt_three.id,
                        handoff_id=handoff.id,
                        idempotency_key=uuid4(),
                        provider_result_reference="synthetic:cross-attempt",
                        output_checksum=b"I" * 32,
                        byte_size=100,
                        media_type="image/png",
                        width=100,
                        height=100,
                        received_at=datetime.now(UTC),
                        state="received",
                        request_fingerprint=b"J" * 32,
                        authorization_reference=job.authorization_reference,
                        created_by_actor_id=operation_actors[R7OperationKind.RESULT_TRANSITION].id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        result_two = R7ExternalResultReceipt(
            job_id=job.id,
            attempt_id=attempt_three.id,
            handoff_id=handoff_two.id,
            idempotency_key=uuid4(),
            provider_result_reference="synthetic:receipt:2",
            output_checksum=b"K" * 32,
            byte_size=100,
            media_type="image/png",
            width=100,
            height=100,
            received_at=datetime.now(UTC),
            state="received",
            request_fingerprint=b"L" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.RESULT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(result_two)
        await session.flush([result_two])
        technical_two = R7TechnicalQaResult(
            job_id=job.id,
            external_result_id=result_two.id,
            result_checksum=result_two.output_checksum,
            ruleset_version="technical-test-v2",
            tool_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"M" * 32,
            checks_json=[],
            created_by_actor_id=operation_actors[R7OperationKind.TECHNICAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        factual_two = R7FactualVisualQaResult(
            job_id=job.id,
            subject_identity_version_id=subject_two.id,
            generation_packet_id=packet_two.id,
            external_result_id=result_two.id,
            subject_fingerprint=subject_two.identity_fingerprint,
            packet_checksum=packet_two.packet_checksum,
            result_checksum=result_two.output_checksum,
            ruleset_version="factual-test-v2",
            model_version="fixture-v2",
            outcome="pass",
            evidence_checksum=b"N" * 32,
            findings_json=[],
            created_by_actor_id=operation_actors[R7OperationKind.FACTUAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add_all([technical_two, factual_two])
        await session.flush([technical_two, factual_two])

        with pytest.raises(IntegrityError, match="lineage"):
            async with session.begin_nested():
                session.add(
                    R7CandidateRegistrationOperation(
                        job_id=job.id,
                        catalogue_item_id=item_id,
                        external_result_id=external_result.id,
                        technical_qa_result_id=technical_two.id,
                        factual_visual_qa_result_id=factual_two.id,
                        idempotency_key=uuid4(),
                        expected_item_facts_fingerprint=subject.facts_fingerprint,
                        expected_output_checksum=external_result.output_checksum,
                        rights_set_fingerprint=b"O" * 32,
                        qa_set_fingerprint=b"P" * 32,
                        state="prepared",
                        request_fingerprint=b"Q" * 32,
                        authorization_reference=job.authorization_reference,
                        created_by_actor_id=operation_actors[
                            R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION
                        ].id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        with pytest.raises(DBAPIError, match="immutable orchestration facts"):
            async with session.begin_nested():
                await session.execute(
                    update(R7MediaRecoveryJob)
                    .where(R7MediaRecoveryJob.id == job.id)
                    .values(
                        manifest_version="rewritten-during-transition",
                        state="ready",
                        lock_version=2,
                        last_transition_actor_id=operation_actors[
                            R7OperationKind.JOB_TRANSITION
                        ].id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"x" * 32,
                        last_transition_from_state="draft",
                        last_transition_at=datetime.now(UTC),
                    )
                )

        with pytest.raises(DBAPIError, match="state transition is not allowed"):
            async with session.begin_nested():
                await session.execute(
                    update(R7MediaRecoveryJob)
                    .where(R7MediaRecoveryJob.id == job.id)
                    .values(
                        state="ready",
                        lock_version=4,
                        last_transition_actor_id=operation_actors[
                            R7OperationKind.JOB_TRANSITION
                        ].id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"x" * 32,
                        last_transition_from_state="running",
                        last_transition_at=datetime.now(UTC),
                    )
                )
        persisted_job = await session.get(R7MediaRecoveryJob, job.id)
        assert persisted_job is not None and persisted_job.state == "running"

        with pytest.raises(DBAPIError, match="immutable evidence"):
            async with session.begin_nested():
                await session.execute(
                    update(R7SubjectIdentityVersion)
                    .where(R7SubjectIdentityVersion.id == subject.id)
                    .values(normalized_identity="rewritten")
                )
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                session.add(
                    R7SubjectIdentityVersion(
                        job_id=job.id,
                        catalogue_item_id=item_id,
                        version_number=2,
                        supersedes_id=subject.id,
                        normalized_identity="successor one",
                        granularity="exact_modification",
                        facts_fingerprint=b"8" * 32,
                        identity_fingerprint=b"9" * 32,
                        identity_json={},
                        created_by_actor_id=operation_actors[R7OperationKind.SUBJECT_RECORD].id,
                        audit_correlation_id=uuid4(),
                    )
                )
                session.add(
                    R7SubjectIdentityVersion(
                        job_id=job.id,
                        catalogue_item_id=item_id,
                        version_number=3,
                        supersedes_id=subject.id,
                        normalized_identity="successor two",
                        granularity="exact_modification",
                        facts_fingerprint=b"8" * 32,
                        identity_fingerprint=b"0" * 32,
                        identity_json={},
                        created_by_actor_id=operation_actors[R7OperationKind.SUBJECT_RECORD].id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        await repository.transition(
            session,
            actor=owner_job_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current="running",
                target="cancel_requested",
                version=3,
                authorization_reference=job.authorization_reference,
            ),
        )
        session.add(cleanup)
        await session.flush([cleanup])
        rollback = R7RollbackEvent(
            job_id=job.id,
            candidate_registration_id=registration.id,
            cleanup_event_id=cleanup.id,
            idempotency_key=uuid4(),
            committed_boundary="none",
            compensation_manifest_fingerprint=b"b" * 32,
            reason_code="synthetic_test_rollback",
            state="planned",
            request_fingerprint=b"7" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=operation_actors[R7OperationKind.ROLLBACK_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(rollback)
        await session.flush([rollback])
        cleanup_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.CLEANUP_TRANSITION].id
        )
        rollback_actor = await session.get(
            R7OperationActor, operation_actors[R7OperationKind.ROLLBACK_TRANSITION].id
        )
        assert cleanup_actor is not None and rollback_actor is not None
        for actor_for_transition, resource_kind, resource_id in (
            (cleanup_actor, R7ResourceKind.CLEANUP, cleanup.id),
            (rollback_actor, R7ResourceKind.ROLLBACK, rollback.id),
        ):
            await repository.transition(
                session,
                actor=actor_for_transition,
                request=_transition(
                    operation=actor_for_transition.operation_kind,
                    resource=resource_kind,
                    job_id=job.id,
                    resource_id=resource_id,
                    current="planned",
                    target="executing",
                    version=1,
                    authorization_reference=job.authorization_reference,
                ),
            )
            await repository.transition(
                session,
                actor=actor_for_transition,
                request=_transition(
                    operation=actor_for_transition.operation_kind,
                    resource=resource_kind,
                    job_id=job.id,
                    resource_id=resource_id,
                    current="executing",
                    target="completed",
                    version=2,
                    authorization_reference=job.authorization_reference,
                    outcome=R7CompensationOutcome(
                        result_fingerprint=b"j" * 32,
                        residual_count=0,
                    ),
                ),
            )
        assert await session.scalar(select(func.count()).select_from(R7CleanupEvent)) == 1
        assert await session.scalar(select(func.count()).select_from(R7RollbackEvent)) == 1
        for table_name, source_id in (
            ("r7_cleanup_events", cleanup.id),
            ("r7_rollback_events", rollback.id),
        ):
            with pytest.raises(IntegrityError, match="initial state"):
                async with session.begin_nested():
                    await session.execute(
                        text(
                            f"INSERT INTO {table_name} SELECT "  # noqa: S608 - fixed test table
                            f"(jsonb_populate_record(NULL::{table_name}, to_jsonb(source) || "
                            "jsonb_build_object('id', CAST(:new_id AS text), "
                            "'idempotency_key', CAST(:key AS text), "
                            "'state', 'completed'))).* "
                            f"FROM {table_name} source "
                            "WHERE source.id = CAST(:source_id AS uuid)"
                        ),
                        {"new_id": uuid4(), "key": uuid4(), "source_id": source_id},
                    )
        with pytest.raises(DBAPIError, match="durable evidence cannot be deleted"):
            async with session.begin_nested():
                await session.execute(
                    delete(R7MediaRecoveryJob).where(R7MediaRecoveryJob.id == job.id)
                )
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                session.add(
                    R7OperationActor(
                        actor_kind="service",
                        authority_kind="bounded_service",
                        user_id=owner_id,
                        non_user_identity="r7-orchestrator",
                        operation_kind="job_transition",
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
async def test_legacy_factory_published_does_not_create_public_projection(
    r7_database: Database,
) -> None:
    _owner_id, item_id = await _owner_and_item(r7_database)
    async with r7_database.sessions.begin() as session:
        session.add(
            CatalogueIllustrationJob(
                prototype_key=f"legacy-published-{uuid4()}",
                canonical_name="Legacy completed factory row",
                normalized_identity="legacy completed factory row",
                identity_confidence="exact",
                target_granularity="exact_modification",
                status="published",
                manifest_version="historical-test-v1",
                planner_version="historical-test-v1",
                search_plan_json={},
                discovery_diagnostics_json={},
            )
        )
    async with r7_database.sessions() as session:
        assert (
            await public_rows_from_cohort_publications(
                session, [item_id], derivative_kind="thumbnail"
            )
            == {}
        )
