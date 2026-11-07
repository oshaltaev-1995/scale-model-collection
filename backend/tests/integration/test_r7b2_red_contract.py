"""RED PostgreSQL/repository checks for the R7B.2 durable foundation."""

import asyncio
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from tests.integration.test_r7_foundation import (
    _actor,
    _job_command,
    _owner_and_item,
    _transition,
)

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.models import CatalogueItem
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptCorrectionOutcome,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7ConsumeCorrectionCommand,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7OperationKind,
    R7ResourceKind,
    canonical_sha256,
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

pytest_plugins = ("tests.integration.test_r7_foundation",)


async def _correction_graph(database):  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(database)
    create_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    owner_job_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    service_job_actor = await _actor(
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
    source_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
        user_id=owner_id,
    )
    rights_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        user_id=owner_id,
    )
    attempt_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.ATTEMPT_TRANSITION,
        identity="r7-orchestrator",
    )
    handoff_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.HANDOFF_TRANSITION,
        identity="r7-orchestrator",
    )
    result_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.RESULT_TRANSITION,
        identity="r7-ingress-worker",
    )
    qa_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    owner_correction_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        user_id=owner_id,
    )
    service_correction_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        identity="r7-orchestrator",
    )
    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        facts = item_facts_fingerprint(item)
        create = await session.get(R7OperationActor, create_actor.id)
        owner_job = await session.get(R7OperationActor, owner_job_actor.id)
        service_job = await session.get(R7OperationActor, service_job_actor.id)
        assert create is not None and owner_job is not None and service_job is not None
        created = await repository.create_job(
            session,
            actor=create,
            command=replace(
                _job_command(owner_id, item_id),
                expected_item_facts_fingerprint=facts,
            ),
        )
        job = created.resource
        await repository.transition(
            session,
            actor=owner_job,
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
            actor=service_job,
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
        subject = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="R7B.2 correction subject",
            granularity="exact_modification",
            facts_fingerprint=facts,
            identity_fingerprint=b"i" * 32,
            identity_json={"name": "R7B.2 correction subject"},
            created_by_actor_id=subject_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        packet_json = {
            "content_kind": "prototype_illustration",
            "prototype_granularity": "exact_modification",
            "rendering_instructions": {
                "instruction": "Render the synthetic R7B.2 fixture.",
                "negative_constraints": ["no text", "no people"],
                "view": "front_three_quarter",
                "background": "transparent",
            },
            "output_constraints": {
                "allowed_media_types": ["image/jpeg", "image/png", "image/webp"],
                "max_bytes": 20_000_000,
                "max_width": 8192,
                "max_height": 8192,
            },
        }
        packet = R7GenerationPacket(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=canonical_sha256(packet_json),
            instruction_checksum=canonical_sha256(packet_json["rendering_instructions"]),
            reference_set_fingerprint=None,
            transformation_description="Synthetic R7B.2 test packet.",
            sanitized_for_provider=True,
            packet_json=packet_json,
            created_by_actor_id=packet_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])
        source_checksum = canonical_r7e_reference_checksum(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="r7b2-synthetic-reference",
            source_identifier="https://example.test/r7b2-reference",
            canonical_source_identifier="https://example.test/r7b2-reference",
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
        source = R7SourceReferenceVersion(
            schema_version=2,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            reference_key="r7b2-synthetic-reference",
            version_number=1,
            source_identifier="https://example.test/r7b2-reference",
            canonical_source_identifier="https://example.test/r7b2-reference",
            source_type="url",
            source_role="generation_input",
            author_publisher="Synthetic fixture",
            accessed_on=date(2026, 11, 2),
            rights_metadata_json={"licence": "public-domain"},
            restrictions_json=[],
            reference_record_checksum=source_checksum,
            retained_asset_checksum=None,
            retained_asset_allowed=False,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            created_by_actor_id=source_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(source)
        await session.flush([source])
        rights_decided_at = datetime.now(UTC)
        rights_fingerprint = canonical_r7e_disposition_fingerprint(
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
            decided_at=rights_decided_at,
            policy_version=R7_RIGHTS_POLICY_VERSION,
        )
        rights = R7RightsDisposition(
            source_reference_version_id=source.id,
            version_number=1,
            disposition="allowed",
            restrictions_json=[],
            source_reference_checksum=source.reference_record_checksum,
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
            created_by_actor_id=rights_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(rights)
        await session.flush([rights])
        membership_audit = uuid4()
        session.add(
            R7GenerationPacketReference(
                packet_id=packet.id,
                source_reference_version_id=source.id,
                rights_disposition_id=rights.id,
                ordinal=1,
                created_by_actor_id=packet_actor.id,
                audit_correlation_id=membership_audit,
            )
        )
        await session.flush()
        packet_owner = await session.get(R7OperationActor, packet_actor.id)
        assert packet_owner is not None
        await repository.seal_generation_packet(
            session,
            actor=packet_owner,
            job_id=job.id,
            packet_id=packet.id,
            audit_correlation_id=membership_audit,
        )
        attempt = R7RenderAttempt(
            job_id=job.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            ordinal=1,
            attempt_ceiling=job.attempt_ceiling,
            packet_checksum=packet.packet_checksum,
            state="prepared",
            request_fingerprint=b"a" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=attempt_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(attempt)
        await session.flush([attempt])
        handoff = R7RenderHandoff(
            job_id=job.id,
            attempt_id=attempt.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            provider="synthetic-metadata",
            model="synthetic-model",
            model_version="v1",
            handoff_mode="interactive",
            expected_packet_checksum=packet.packet_checksum,
            deadline_at=datetime.now(UTC) + timedelta(hours=1),
            state="prepared",
            request_fingerprint=b"h" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=handoff_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff)
        await session.flush([handoff])
        result = R7ExternalResultReceipt(
            job_id=job.id,
            attempt_id=attempt.id,
            handoff_id=handoff.id,
            idempotency_key=uuid4(),
            provider_result_reference="synthetic:r7b2",
            output_checksum=b"o" * 32,
            byte_size=100,
            media_type="image/png",
            width=10,
            height=10,
            received_at=datetime.now(UTC),
            state="received",
            request_fingerprint=b"r" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=result_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(result)
        await session.flush([result])
        qa = R7TechnicalQaResult(
            job_id=job.id,
            external_result_id=result.id,
            result_checksum=result.output_checksum,
            ruleset_version="r7b2-v1",
            tool_version="fixture-v1",
            outcome="fail",
            evidence_checksum=b"q" * 32,
            checks_json=[{"check": "synthetic", "outcome": "fail"}],
            created_by_actor_id=qa_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(qa)
        await session.flush([qa])
        service_attempt = await session.get(R7OperationActor, attempt_actor.id)
        assert service_attempt is not None
        for version, current, target in (
            (1, "prepared", "handoff_pending"),
            (2, "handoff_pending", "rendering"),
            (3, "rendering", "result_received"),
            (4, "result_received", "qa_pending"),
        ):
            await repository.transition(
                session,
                actor=service_attempt,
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
            technical_qa_result_id=qa.id,
            factual_visual_qa_result_id=None,
            idempotency_key=uuid4(),
            instructions_checksum=b"c" * 32,
            instructions_json=[{"action": "retry"}],
            next_attempt_ceiling=job.attempt_ceiling,
            state="open",
            request_fingerprint=b"c" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=owner_correction_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(correction)
        await session.flush([correction])
        await repository.transition(
            session,
            actor=service_attempt,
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
        owner_correction = await session.get(R7OperationActor, owner_correction_actor.id)
        assert owner_correction is not None
        await repository.transition(
            session,
            actor=owner_correction,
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
        return {
            "owner_id": owner_id,
            "item_id": item_id,
            "job_id": job.id,
            "grant": job.authorization_reference,
            "subject_id": subject.id,
            "packet_id": packet.id,
            "attempt_id": attempt.id,
            "handoff_id": handoff.id,
            "result_id": result.id,
            "qa_id": qa.id,
            "correction_id": correction.id,
            "owner_job_actor_id": owner_job_actor.id,
            "service_job_actor_id": service_job_actor.id,
            "attempt_actor_id": attempt_actor.id,
            "handoff_actor_id": handoff_actor.id,
            "result_actor_id": result_actor.id,
            "owner_correction_actor_id": owner_correction_actor.id,
            "service_correction_actor_id": service_correction_actor.id,
        }


async def _wait_until_backend_is_lock_blocked(database, backend_pid: int) -> None:  # type: ignore[no-untyped-def]
    for _ in range(200):
        async with database.sessions() as session:
            wait_event_type = await session.scalar(
                text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                {"pid": backend_pid},
            )
        if wait_event_type == "Lock":
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"PostgreSQL backend {backend_pid} did not reach a lock wait")


@pytest.mark.integration
async def test_r7b2_red_historical_replay_uses_immutable_receipt(r7_database) -> None:  # type: ignore[no-untyped-def]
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
    command = _job_command(owner_id, item_id)
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        created = await repository.create_job(session, actor=actor, command=command)
        job = created.resource
        job_id = job.id
        grant = job.authorization_reference

    key_a = uuid4()
    request_a = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="draft",
        target="ready",
        version=1,
        authorization_reference=grant,
        key=key_a,
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, owner_transition.id)
        assert actor is not None
        first = await repository.transition(session, actor=actor, request=request_a)
        assert first.replayed is False

    request_b = _transition(
        operation=R7OperationKind.JOB_TRANSITION,
        resource=R7ResourceKind.JOB,
        job_id=job_id,
        resource_id=job_id,
        current="ready",
        target="running",
        version=2,
        authorization_reference=grant,
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, service_transition.id)
        assert actor is not None
        second = await repository.transition(session, actor=actor, request=request_b)
        assert second.replayed is False

    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, owner_transition.id)
        assert actor is not None
        replay = await repository.transition(session, actor=actor, request=request_a)
        assert replay.replayed is True
        assert replay.resource.state == "running"
        assert replay.resource.lock_version == 3
        assert replay.receipt.from_state == "draft"
        assert replay.receipt.to_state == "ready"
        assert replay.receipt.from_version == 1
        assert replay.receipt.to_version == 2

    async with r7_database.sessions() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(R7StateTransitionAudit)
            .where(R7StateTransitionAudit.idempotency_key == key_a)
        )
        assert count == 1


@pytest.mark.integration
async def test_r7b2_postgresql_rejects_every_mixed_actor_authority_pair(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, _ = await _owner_and_item(r7_database)
    invalid = (
        ("user", "bounded_service", owner_id, None, "job_transition"),
        ("service", "owner", None, "r7-orchestrator", "job_transition"),
        ("service", "reviewer", None, "r7-orchestrator", "job_transition"),
        ("worker", "bounded_service", None, "r7-ingress-worker", "result_transition"),
        ("system_recovery", "bounded_worker", None, "r7-recovery", "cleanup_transition"),
    )
    async with r7_database.sessions.begin() as session:
        for actor_kind, authority, user_id, identity, operation in invalid:
            with pytest.raises(IntegrityError, match="actor_identity_shape"):
                async with session.begin_nested():
                    session.add(
                        R7OperationActor(
                            actor_kind=actor_kind,
                            authority_kind=authority,
                            user_id=user_id,
                            non_user_identity=identity,
                            operation_kind=operation,
                            audit_correlation_id=uuid4(),
                        )
                    )
                    await session.flush()


@pytest.mark.integration
async def test_r7b2_historical_replay_conflicts_and_denies_before_lookup(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    owner_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    service_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        create = await session.get(R7OperationActor, create_actor.id)
        assert create is not None
        job = (
            await repository.create_job(
                session,
                actor=create,
                command=_job_command(owner_id, item_id),
            )
        ).resource
        request = _transition(
            operation=R7OperationKind.JOB_TRANSITION,
            resource=R7ResourceKind.JOB,
            job_id=job.id,
            resource_id=job.id,
            current="draft",
            target="ready",
            version=1,
            authorization_reference=job.authorization_reference,
        )
        owner = await session.get(R7OperationActor, owner_actor.id)
        assert owner is not None
        await repository.transition(session, actor=owner, request=request)

    conflict_variants = (
        replace(request, request_fingerprint=b"x" * 32),
        replace(request, audit_correlation_id=uuid4()),
        replace(request, authorization_reference="owner-intent:changed"),
        replace(request, expected_version=2),
        replace(
            request, expected_state="ready", target_state="cancel_requested", expected_version=2
        ),
    )
    for changed in conflict_variants:
        async with r7_database.sessions.begin() as session:
            owner = await session.get(R7OperationActor, owner_actor.id)
            assert owner is not None
            with pytest.raises(R7Conflict, match="idempotency_conflict"):
                await repository.transition(session, actor=owner, request=changed)

    async with r7_database.sessions.begin() as session:
        service = await session.get(R7OperationActor, service_actor.id)
        assert service is not None
        with pytest.raises(R7AuthorityDenied, match="job_authorization_owner_required"):
            await repository.transition(session, actor=service, request=request)

    other_owner_id, _ = await _owner_and_item(r7_database)
    wrong_owner_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=other_owner_id,
    )
    async with r7_database.sessions.begin() as session:
        wrong_owner = await session.get(R7OperationActor, wrong_owner_actor.id)
        assert wrong_owner is not None
        with pytest.raises(R7AuthorityDenied, match="resource_scope_denied"):
            await repository.transition(session, actor=wrong_owner, request=request)

    async with r7_database.sessions.begin() as session:
        await session.execute(
            text("UPDATE users SET status = 'disabled' WHERE id = :owner"),
            {"owner": owner_id},
        )
    async with r7_database.sessions.begin() as session:
        owner = await session.get(R7OperationActor, owner_actor.id)
        assert owner is not None
        with pytest.raises(R7AuthorityDenied, match="user_inactive"):
            await repository.transition(session, actor=owner, request=request)


@pytest.mark.integration
async def test_r7b2_red_direct_sql_transition_creates_exact_audit(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    transition_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        created = await repository.create_job(
            session,
            actor=actor,
            command=_job_command(owner_id, item_id),
        )
        job_id = created.resource.id
        transition_key = uuid4()
        correlation = uuid4()
        fingerprint = b"d" * 32
        await session.execute(
            update(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == job_id)
            .values(
                state="ready",
                lock_version=2,
                last_transition_actor_id=transition_actor.id,
                last_audit_correlation_id=correlation,
                last_transition_idempotency_key=transition_key,
                last_transition_fingerprint=fingerprint,
                last_transition_from_state="draft",
                last_transition_at=datetime.now(UTC),
            )
        )

    async with r7_database.sessions() as session:
        receipt = await session.scalar(
            select(R7StateTransitionAudit).where(
                R7StateTransitionAudit.idempotency_key == transition_key
            )
        )
        assert receipt is not None
        assert receipt.resource_id == job_id
        assert receipt.actor_id == transition_actor.id
        assert receipt.from_state == "draft" and receipt.to_state == "ready"
        assert receipt.from_version == 1 and receipt.to_version == 2
        assert receipt.request_fingerprint == fingerprint
        assert receipt.audit_correlation_id == correlation


@pytest.mark.integration
async def test_r7b2_audit_is_unforgeable_unique_and_rolls_back_transition(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, first_item_id = await _owner_and_item(r7_database)
    async with r7_database.sessions.begin() as session:
        mutations = CatalogueMutationService(session)
        manufacturer = await mutations.create_manufacturer(f"R7B.2 audit {uuid4()}")
        second_item = await mutations.create_item(
            manufacturer_id=manufacturer.id,
            name=f"R7B.2 second audit item {uuid4()}",
        )
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    transition_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        create = await session.get(R7OperationActor, create_actor.id)
        assert create is not None
        first = (
            await repository.create_job(
                session, actor=create, command=_job_command(owner_id, first_item_id)
            )
        ).resource
        second = (
            await repository.create_job(
                session, actor=create, command=_job_command(owner_id, second_item.id)
            )
        ).resource
        shared_key = uuid4()
        await session.execute(
            update(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == first.id)
            .values(
                state="ready",
                lock_version=2,
                last_transition_actor_id=transition_actor.id,
                last_audit_correlation_id=uuid4(),
                last_transition_idempotency_key=shared_key,
                last_transition_fingerprint=b"1" * 32,
                last_transition_from_state="draft",
                last_transition_at=datetime.now(UTC),
            )
        )

    async with r7_database.sessions.begin() as session:
        with pytest.raises(IntegrityError, match="r7_state_transition_audits_pkey"):
            async with session.begin_nested():
                await session.execute(
                    update(R7MediaRecoveryJob)
                    .where(R7MediaRecoveryJob.id == second.id)
                    .values(
                        state="ready",
                        lock_version=2,
                        last_transition_actor_id=transition_actor.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=shared_key,
                        last_transition_fingerprint=b"2" * 32,
                        last_transition_from_state="draft",
                        last_transition_at=datetime.now(UTC),
                    )
                )
        persisted = await session.get(R7MediaRecoveryJob, second.id)
        assert persisted is not None
        await session.refresh(persisted)
        assert persisted.state == "draft" and persisted.lock_version == 1

        with pytest.raises(DBAPIError, match="only be recorded by its state transition"):
            async with session.begin_nested():
                session.add(
                    R7StateTransitionAudit(
                        job_id=second.id,
                        resource_kind="job",
                        resource_id=second.id,
                        operation_kind="job_transition",
                        actor_id=transition_actor.id,
                        from_state="draft",
                        to_state="ready",
                        from_version=1,
                        to_version=2,
                        idempotency_key=uuid4(),
                        request_fingerprint=b"f" * 32,
                        authorization_reference=second.authorization_reference,
                        audit_correlation_id=uuid4(),
                        outcome_code="transition_applied",
                    )
                )
                await session.flush()

    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(R7StateTransitionAudit)
                .where(R7StateTransitionAudit.idempotency_key == shared_key)
            )
            == 1
        )


@pytest.mark.integration
async def test_r7b2_direct_sql_rejects_null_mandatory_outcomes(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="handoff outcome is invalid"):
            async with session.begin_nested():
                await session.execute(
                    update(R7RenderHandoff)
                    .where(R7RenderHandoff.id == graph["handoff_id"])
                    .values(
                        state="dispatched",
                        lock_version=2,
                        last_transition_actor_id=graph["handoff_actor_id"],
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"h" * 32,
                        last_transition_from_state="prepared",
                        last_transition_at=datetime.now(UTC),
                        provider_receipt_fingerprint=None,
                    )
                )
        with pytest.raises(DBAPIError, match="result outcome is invalid"):
            async with session.begin_nested():
                await session.execute(
                    update(R7ExternalResultReceipt)
                    .where(R7ExternalResultReceipt.id == graph["result_id"])
                    .values(
                        state="quarantined",
                        lock_version=2,
                        last_transition_actor_id=graph["result_actor_id"],
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"r" * 32,
                        last_transition_from_state="received",
                        last_transition_at=datetime.now(UTC),
                        quarantine_locator_fingerprint=None,
                    )
                )

        handoff = await session.get(R7RenderHandoff, graph["handoff_id"])
        result = await session.get(R7ExternalResultReceipt, graph["result_id"])
        assert handoff is not None and handoff.state == "prepared"
        assert result is not None and result.state == "received"


@pytest.mark.integration
async def test_r7b2_historical_replay_binds_typed_outcome(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    repository = R7FoundationRepository()
    dispatch = _transition(
        operation=R7OperationKind.HANDOFF_TRANSITION,
        resource=R7ResourceKind.HANDOFF,
        job_id=graph["job_id"],
        resource_id=graph["handoff_id"],
        current="prepared",
        target="dispatched",
        version=1,
        authorization_reference=graph["grant"],
        outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"p" * 32),
    )
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph["handoff_actor_id"])
        assert actor is not None
        await repository.transition(session, actor=actor, request=dispatch)
        await repository.transition(
            session,
            actor=actor,
            request=_transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=graph["job_id"],
                resource_id=graph["handoff_id"],
                current="dispatched",
                target="acknowledged",
                version=2,
                authorization_reference=graph["grant"],
            ),
        )
        replay = await repository.transition(session, actor=actor, request=dispatch)
        assert replay.replayed is True
        assert replay.resource.state == "acknowledged"
        assert replay.receipt.from_state == "prepared"
        assert replay.receipt.to_state == "dispatched"
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.transition(
                session,
                actor=actor,
                request=replace(
                    dispatch,
                    outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"x" * 32),
                ),
            )


@pytest.mark.integration
async def test_r7b2_direct_sql_rejects_other_missing_edge_outcomes(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    registration_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
        identity="r7-orchestrator",
    )
    factual_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.FACTUAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    cleanup_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SYSTEM_RECOVERY,
        authority_kind=R7AuthorityKind.SYSTEM_RECOVERY,
        operation_kind=R7OperationKind.CLEANUP_TRANSITION,
        identity="r7-recovery",
    )
    rollback_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SYSTEM_RECOVERY,
        authority_kind=R7AuthorityKind.SYSTEM_RECOVERY,
        operation_kind=R7OperationKind.ROLLBACK_TRANSITION,
        identity="r7-recovery",
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        subject = await session.get(R7SubjectIdentityVersion, graph["subject_id"])
        result = await session.get(R7ExternalResultReceipt, graph["result_id"])
        technical = await session.get(R7TechnicalQaResult, graph["qa_id"])
        assert packet is not None and subject is not None
        assert result is not None and technical is not None

        extra_attempt = R7RenderAttempt(
            job_id=graph["job_id"],
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            ordinal=2,
            attempt_ceiling=3,
            packet_checksum=packet.packet_checksum,
            state="prepared",
            request_fingerprint=b"2" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=graph["attempt_actor_id"],
            audit_correlation_id=uuid4(),
        )
        session.add(extra_attempt)
        await session.flush([extra_attempt])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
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
                    job_id=graph["job_id"],
                    resource_id=extra_attempt.id,
                    current=current,
                    target=target,
                    version=version,
                    authorization_reference=graph["grant"],
                ),
            )
        with pytest.raises(DBAPIError, match="attempt correction outcome is invalid"):
            async with session.begin_nested():
                await session.execute(
                    update(R7RenderAttempt)
                    .where(R7RenderAttempt.id == extra_attempt.id)
                    .values(
                        state="correction_required",
                        lock_version=6,
                        correction_request_id=None,
                        last_transition_actor_id=graph["attempt_actor_id"],
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"x" * 32,
                        last_transition_from_state="qa_pending",
                        last_transition_at=datetime.now(UTC),
                    )
                )

        factual = R7FactualVisualQaResult(
            job_id=graph["job_id"],
            subject_identity_version_id=subject.id,
            generation_packet_id=packet.id,
            external_result_id=result.id,
            subject_fingerprint=subject.identity_fingerprint,
            packet_checksum=packet.packet_checksum,
            result_checksum=result.output_checksum,
            ruleset_version="r7b2-factual-v1",
            model_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"v" * 32,
            findings_json=[],
            created_by_actor_id=factual_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(factual)
        await session.flush([factual])
        registration = R7CandidateRegistrationOperation(
            job_id=graph["job_id"],
            catalogue_item_id=graph["item_id"],
            external_result_id=result.id,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            idempotency_key=uuid4(),
            expected_item_facts_fingerprint=subject.facts_fingerprint,
            expected_output_checksum=result.output_checksum,
            rights_set_fingerprint=b"r" * 32,
            qa_set_fingerprint=b"q" * 32,
            state="prepared",
            request_fingerprint=b"g" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=registration_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(registration)
        await session.flush([registration])
        service_registration = await session.get(R7OperationActor, registration_actor.id)
        assert service_registration is not None
        await repository.transition(
            session,
            actor=service_registration,
            request=_transition(
                operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                resource=R7ResourceKind.CANDIDATE_REGISTRATION,
                job_id=graph["job_id"],
                resource_id=registration.id,
                current="prepared",
                target="registering",
                version=1,
                authorization_reference=graph["grant"],
            ),
        )
        with pytest.raises(DBAPIError, match="registration outcome is invalid"):
            async with session.begin_nested():
                await session.execute(
                    update(R7CandidateRegistrationOperation)
                    .where(R7CandidateRegistrationOperation.id == registration.id)
                    .values(
                        state="registered",
                        lock_version=3,
                        catalogue_media_id=None,
                        last_transition_actor_id=registration_actor.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"z" * 32,
                        last_transition_from_state="registering",
                        last_transition_at=datetime.now(UTC),
                    )
                )

        owner_job_actor = await session.get(R7OperationActor, graph["owner_job_actor_id"])
        assert owner_job_actor is not None
        await repository.transition(
            session,
            actor=owner_job_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=graph["job_id"],
                resource_id=graph["job_id"],
                current="running",
                target="cancel_requested",
                version=3,
                authorization_reference=graph["grant"],
            ),
        )
        cleanup = R7CleanupEvent(
            job_id=graph["job_id"],
            candidate_registration_id=registration.id,
            idempotency_key=uuid4(),
            target_manifest_fingerprint=b"m" * 32,
            target_count=1,
            reason_code="r7b2_test",
            state="planned",
            request_fingerprint=b"u" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=cleanup_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(cleanup)
        await session.flush([cleanup])
        recovery = await session.get(R7OperationActor, cleanup_actor.id)
        assert recovery is not None
        await repository.transition(
            session,
            actor=recovery,
            request=_transition(
                operation=R7OperationKind.CLEANUP_TRANSITION,
                resource=R7ResourceKind.CLEANUP,
                job_id=graph["job_id"],
                resource_id=cleanup.id,
                current="planned",
                target="executing",
                version=1,
                authorization_reference=graph["grant"],
            ),
        )
        with pytest.raises(DBAPIError, match="compensation outcome is invalid"):
            async with session.begin_nested():
                await session.execute(
                    update(R7CleanupEvent)
                    .where(R7CleanupEvent.id == cleanup.id)
                    .values(
                        state="completed",
                        lock_version=3,
                        result_fingerprint=None,
                        residual_count=0,
                        last_transition_actor_id=cleanup_actor.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"y" * 32,
                        last_transition_from_state="executing",
                        last_transition_at=datetime.now(UTC),
                    )
                )

        rollback = R7RollbackEvent(
            job_id=graph["job_id"],
            candidate_registration_id=registration.id,
            cleanup_event_id=cleanup.id,
            idempotency_key=uuid4(),
            committed_boundary="none",
            compensation_manifest_fingerprint=b"b" * 32,
            reason_code="r7b2_test",
            state="planned",
            request_fingerprint=b"b" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=rollback_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(rollback)
        await session.flush([rollback])
        for model, row_id in (
            (R7CandidateRegistrationOperation, registration.id),
            (R7CleanupEvent, cleanup.id),
            (R7RollbackEvent, rollback.id),
        ):
            with pytest.raises(DBAPIError, match="durable evidence cannot be deleted"):
                async with session.begin_nested():
                    await session.execute(delete(model).where(model.id == row_id))


@pytest.mark.integration
async def test_r7b2_child_grant_and_parent_job_state_are_db_enforced(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    async with r7_database.sessions.begin() as session:
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        assert packet is not None
        with pytest.raises(IntegrityError, match="authorization grant"):
            async with session.begin_nested():
                session.add(
                    R7RenderAttempt(
                        job_id=graph["job_id"],
                        generation_packet_id=packet.id,
                        idempotency_key=uuid4(),
                        ordinal=3,
                        attempt_ceiling=3,
                        packet_checksum=packet.packet_checksum,
                        state="prepared",
                        request_fingerprint=b"g" * 32,
                        authorization_reference="owner-intent:wrong",
                        created_by_actor_id=graph["attempt_actor_id"],
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        with pytest.raises(IntegrityError, match="lineage"):
            async with session.begin_nested():
                session.add(
                    R7CorrectionRequest(
                        job_id=graph["job_id"],
                        failed_attempt_id=graph["attempt_id"],
                        technical_qa_result_id=graph["qa_id"],
                        factual_visual_qa_result_id=None,
                        idempotency_key=uuid4(),
                        instructions_checksum=b"o" * 32,
                        instructions_json=[{"action": "over_ceiling"}],
                        next_attempt_ceiling=4,
                        state="open",
                        request_fingerprint=b"o" * 32,
                        authorization_reference=graph["grant"],
                        created_by_actor_id=graph["owner_correction_actor_id"],
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        owner = await session.get(R7OperationActor, graph["owner_job_actor_id"])
        assert owner is not None
        repository = R7FoundationRepository()
        await repository.transition(
            session,
            actor=owner,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=graph["job_id"],
                resource_id=graph["job_id"],
                current="running",
                target="cancel_requested",
                version=3,
                authorization_reference=graph["grant"],
            ),
        )

        with pytest.raises(DBAPIError, match="parent job phase denies"):
            async with session.begin_nested():
                session.add(
                    R7RenderAttempt(
                        job_id=graph["job_id"],
                        generation_packet_id=packet.id,
                        idempotency_key=uuid4(),
                        ordinal=3,
                        attempt_ceiling=3,
                        packet_checksum=packet.packet_checksum,
                        state="prepared",
                        request_fingerprint=b"s" * 32,
                        authorization_reference=graph["grant"],
                        created_by_actor_id=graph["attempt_actor_id"],
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()

        with pytest.raises(DBAPIError, match="parent job phase denies"):
            async with session.begin_nested():
                await session.execute(
                    update(R7RenderHandoff)
                    .where(R7RenderHandoff.id == graph["handoff_id"])
                    .values(
                        state="dispatched",
                        lock_version=2,
                        provider_receipt_fingerprint=b"p" * 32,
                        last_transition_actor_id=graph["handoff_actor_id"],
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"h" * 32,
                        last_transition_from_state="prepared",
                        last_transition_at=datetime.now(UTC),
                    )
                )

        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        with pytest.raises(R7Conflict, match="job_not_active"):
            await repository.consume_correction_and_create_attempt(
                session,
                correction_actor=correction_actor,
                attempt_actor=attempt_actor,
                command=R7ConsumeCorrectionCommand(
                    job_id=graph["job_id"],
                    correction_request_id=graph["correction_id"],
                    expected_version=2,
                    idempotency_key=uuid4(),
                    request_fingerprint=b"c" * 32,
                    authorization_reference=graph["grant"],
                    audit_correlation_id=uuid4(),
                ),
            )
        correction = await session.get(R7CorrectionRequest, graph["correction_id"])
        assert correction is not None and correction.state == "accepted"


@pytest.mark.integration
async def test_r7b2_two_concurrent_correction_consumes_create_one_successor(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"c" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    repository = R7FoundationRepository()

    async def consume_once() -> bool:
        async with r7_database.sessions.begin() as session:
            correction_actor = await session.get(
                R7OperationActor, graph["service_correction_actor_id"]
            )
            attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
            assert correction_actor is not None and attempt_actor is not None
            result = await repository.consume_correction_and_create_attempt(
                session,
                correction_actor=correction_actor,
                attempt_actor=attempt_actor,
                command=command,
            )
            return result.replayed

    assert sorted(await asyncio.gather(consume_once(), consume_once())) == [False, True]
    async with r7_database.sessions() as session:
        successors = await session.scalar(
            select(func.count())
            .select_from(R7RenderAttempt)
            .where(
                R7RenderAttempt.correction_request_id == graph["correction_id"],
                R7RenderAttempt.id != graph["attempt_id"],
            )
        )
        receipts = await session.scalar(
            select(func.count())
            .select_from(R7StateTransitionAudit)
            .where(
                R7StateTransitionAudit.resource_kind == "correction",
                R7StateTransitionAudit.resource_id == graph["correction_id"],
                R7StateTransitionAudit.to_state == "consumed",
            )
        )
        assert successors == 1
        assert receipts == 1


@pytest.mark.integration
async def test_r7b2_job_cancellation_lock_wins_over_correction_consume(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    repository = R7FoundationRepository()
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"l" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def blocked_consume() -> None:
        async with r7_database.sessions.begin() as session:
            pid = await session.scalar(text("SELECT pg_backend_pid()"))
            assert pid is not None
            pid_ready.set_result(pid)
            correction_actor = await session.get(
                R7OperationActor, graph["service_correction_actor_id"]
            )
            attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
            assert correction_actor is not None and attempt_actor is not None
            await repository.consume_correction_and_create_attempt(
                session,
                correction_actor=correction_actor,
                attempt_actor=attempt_actor,
                command=command,
            )

    async with r7_database.sessions.begin() as cancel_session:
        await cancel_session.scalar(
            select(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == graph["job_id"])
            .with_for_update()
        )
        consume_task = asyncio.create_task(blocked_consume())
        await _wait_until_backend_is_lock_blocked(r7_database, await pid_ready)
        owner = await cancel_session.get(R7OperationActor, graph["owner_job_actor_id"])
        assert owner is not None
        await repository.transition(
            cancel_session,
            actor=owner,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=graph["job_id"],
                resource_id=graph["job_id"],
                current="running",
                target="cancel_requested",
                version=3,
                authorization_reference=graph["grant"],
            ),
        )
    with pytest.raises(R7Conflict, match="job_not_active"):
        await consume_task

    async with r7_database.sessions() as session:
        correction = await session.get(R7CorrectionRequest, graph["correction_id"])
        assert correction is not None and correction.state == "accepted"
        successors = await session.scalar(
            select(func.count())
            .select_from(R7RenderAttempt)
            .where(
                R7RenderAttempt.correction_request_id == graph["correction_id"],
                R7RenderAttempt.id != graph["attempt_id"],
            )
        )
        assert successors == 0


@pytest.mark.integration
async def test_r7b2_correction_consume_lock_wins_then_cancellation_observes_commit(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    repository = R7FoundationRepository()
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"w" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def blocked_cancel() -> None:
        async with r7_database.sessions.begin() as session:
            pid = await session.scalar(text("SELECT pg_backend_pid()"))
            assert pid is not None
            pid_ready.set_result(pid)
            owner = await session.get(R7OperationActor, graph["owner_job_actor_id"])
            assert owner is not None
            await repository.transition(
                session,
                actor=owner,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=graph["job_id"],
                    resource_id=graph["job_id"],
                    current="running",
                    target="cancel_requested",
                    version=3,
                    authorization_reference=graph["grant"],
                ),
            )

    async with r7_database.sessions.begin() as consume_session:
        correction_actor = await consume_session.get(
            R7OperationActor, graph["service_correction_actor_id"]
        )
        attempt_actor = await consume_session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        consumed = await repository.consume_correction_and_create_attempt(
            consume_session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        assert consumed.replayed is False
        cancel_task = asyncio.create_task(blocked_cancel())
        await _wait_until_backend_is_lock_blocked(r7_database, await pid_ready)
    await cancel_task

    async with r7_database.sessions() as session:
        job = await session.get(R7MediaRecoveryJob, graph["job_id"])
        correction = await session.get(R7CorrectionRequest, graph["correction_id"])
        assert job is not None and job.state == "cancel_requested"
        assert correction is not None and correction.state == "consumed"
        successors = await session.scalar(
            select(func.count())
            .select_from(R7RenderAttempt)
            .where(
                R7RenderAttempt.correction_request_id == graph["correction_id"],
                R7RenderAttempt.id != graph["attempt_id"],
            )
        )
        assert successors == 1


@pytest.mark.integration
async def test_r7b2_red_durable_job_cannot_be_deleted(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        result = await repository.create_job(
            session,
            actor=actor,
            command=_job_command(owner_id, item_id),
        )
        job_id = result.resource.id

    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="durable evidence cannot be deleted"):
            await session.execute(delete(R7MediaRecoveryJob).where(R7MediaRecoveryJob.id == job_id))


@pytest.mark.integration
async def test_r7b2_every_durable_table_has_delete_fence_and_rows_reject_delete(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    expected_tables = {
        "background_jobs",
        "r7_operation_actors",
        "r7_media_recovery_jobs",
        "r7_state_transition_audits",
        "r7_subject_identity_versions",
        "r7_source_reference_versions",
        "r7_rights_dispositions",
        "r7_legal_review_cases",
        "r7_generation_packets",
        "r7_generation_packet_references",
        "r7_render_attempts",
        "r7_render_handoffs",
        "r7_external_result_receipts",
        "r7_technical_qa_results",
        "r7_factual_visual_qa_results",
        "r7_correction_requests",
        "r7_candidate_registration_operations",
        "r7_candidate_registration_stage_events",
        "r7_reviewer_recommendations",
        "r7_cleanup_events",
        "r7_rollback_events",
        "r7_owner_recovery_grants",
        "r7_compensation_authorizations",
        "r7_compensation_targets",
    }
    async with r7_database.sessions() as session:
        installed = set(
            await session.scalars(
                text(
                    "SELECT c.relname FROM pg_trigger t "
                    "JOIN pg_class c ON c.oid = t.tgrelid "
                    "WHERE NOT t.tgisinternal "
                    "AND t.tgname LIKE 'trg_r7_%_durable_delete'"
                )
            )
        )
        assert installed == expected_tables

    graph = await _correction_graph(r7_database)
    rows = {
        "r7_media_recovery_jobs": graph["job_id"],
        "r7_subject_identity_versions": graph["subject_id"],
        "r7_generation_packets": graph["packet_id"],
        "r7_render_attempts": graph["attempt_id"],
        "r7_render_handoffs": graph["handoff_id"],
        "r7_external_result_receipts": graph["result_id"],
        "r7_technical_qa_results": graph["qa_id"],
        "r7_correction_requests": graph["correction_id"],
        "r7_operation_actors": graph["attempt_actor_id"],
    }
    async with r7_database.sessions.begin() as session:
        receipt_id = await session.scalar(
            select(R7StateTransitionAudit.id).where(
                R7StateTransitionAudit.resource_id == graph["job_id"]
            )
        )
        assert receipt_id is not None
        rows["r7_state_transition_audits"] = receipt_id
        for table_name, row_id in rows.items():
            with pytest.raises(DBAPIError, match="durable evidence cannot be deleted"):
                async with session.begin_nested():
                    await session.execute(
                        text(f"DELETE FROM {table_name} WHERE id = :row_id"),  # noqa: S608
                        {"row_id": row_id},
                    )
