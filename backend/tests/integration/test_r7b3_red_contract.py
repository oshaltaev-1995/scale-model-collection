"""RED regressions for R7B.3 owner, phase, serialization, and replay boundaries."""

import asyncio
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError
from tests.integration.test_r7_foundation import (
    _actor,
    _job_command,
    _owner_and_item,
    _transition,
)
from tests.integration.test_r7b2_red_contract import (
    _correction_graph,
    _wait_until_backend_is_lock_blocked,
)

from scale_model_collection.models import CatalogueMedia, CatalogueMediaStatus
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7CandidateRegistrationOutcome,
    R7Conflict,
    R7ConsumeCorrectionCommand,
    R7CreateJobCommand,
    R7ExternalResultQuarantineOutcome,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7OperationKind,
    R7ResourceKind,
    canonical_reference_record_checksum,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CorrectionRequest,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7ReviewerRecommendation,
    R7RightsDisposition,
    R7RollbackEvent,
    R7SourceReferenceVersion,
    R7StateTransitionAudit,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_r7_foundation",)


async def _create_draft_job(database):  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(database)
    create_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    command = _job_command(owner_id, item_id)
    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        created = await R7FoundationRepository().create_job(
            session,
            actor=actor,
            command=command,
        )
    return owner_id, item_id, create_actor.id, command, created.resource.id


async def _set_user_authority(
    database,  # type: ignore[no-untyped-def]
    user_id: UUID,
    *,
    status: str = "active",
    owner: bool,
    site_admin: bool,
) -> None:
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "UPDATE users SET status = :status, is_owner_admin = :owner, "
                "is_site_admin = :site_admin WHERE id = :user_id"
            ),
            {
                "status": status,
                "owner": owner,
                "site_admin": site_admin,
                "user_id": user_id,
            },
        )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("status", "owner", "site_admin", "authority", "operation"),
    [
        ("active", False, False, "owner", "job_transition"),
        ("disabled", True, True, "owner", "job_transition"),
        ("active", False, True, "owner", "job_transition"),
        ("active", False, False, "reviewer", "reviewer_recommendation_record"),
        ("active", True, True, "owner", "attempt_transition"),
        ("active", True, True, "reviewer", "job_transition"),
    ],
)
async def test_r7b3_red_user_actor_creation_requires_current_role(
    r7_database,
    status: str,
    owner: bool,
    site_admin: bool,
    authority: str,
    operation: str,
) -> None:  # type: ignore[no-untyped-def]
    user_id, _ = await _owner_and_item(r7_database)
    await _set_user_authority(
        r7_database,
        user_id,
        status=status,
        owner=owner,
        site_admin=site_admin,
    )
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="current user authority|actor_user_allowlist"):
            async with session.begin_nested():
                session.add(
                    R7OperationActor(
                        actor_kind="user",
                        authority_kind=authority,
                        user_id=user_id,
                        non_user_identity=None,
                        operation_kind=operation,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
async def test_r7b3_red_revoked_owner_actor_cannot_write_new_evidence(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id, _, _, job_id = await _create_draft_job(r7_database)
    subject_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SUBJECT_RECORD,
        user_id=owner_id,
    )
    await _set_user_authority(
        r7_database,
        owner_id,
        owner=False,
        site_admin=True,
    )
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="current user authority"):
            async with session.begin_nested():
                session.add(
                    R7SubjectIdentityVersion(
                        job_id=job_id,
                        catalogue_item_id=item_id,
                        version_number=1,
                        normalized_identity="revoked owner must not write",
                        granularity="exact_modification",
                        facts_fingerprint=b"f" * 32,
                        identity_fingerprint=b"i" * 32,
                        identity_json={"name": "revoked owner"},
                        created_by_actor_id=subject_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
async def test_r7b3_revoked_reviewer_actor_cannot_write_new_recommendation(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    prepared = await _prepare_serialized_action(r7_database, graph, "registration")
    reviewer_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.REVIEWER,
        operation_kind=R7OperationKind.REVIEWER_RECOMMENDATION_RECORD,
        user_id=graph["owner_id"],
    )
    media_id = uuid4()
    async with r7_database.sessions.begin() as session:
        media = CatalogueMedia(
            id=media_id,
            catalogue_item_id=graph["item_id"],
            original_target_catalogue_item_id=graph["item_id"],
            submitter_user_id=graph["owner_id"],
            quarantine_storage_key=f"r7b3-test-only/{media_id}/no-object",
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
        registration_actor = await session.get(R7OperationActor, prepared["actor_id"])
        assert registration_actor is not None
        repository = R7FoundationRepository()
        await repository.transition(
            session,
            actor=registration_actor,
            request=_transition(
                operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                resource=R7ResourceKind.CANDIDATE_REGISTRATION,
                job_id=graph["job_id"],
                resource_id=prepared["resource_id"],
                current="prepared",
                target="registering",
                version=1,
                authorization_reference=graph["grant"],
            ),
        )
        await repository.transition(
            session,
            actor=registration_actor,
            request=_transition(
                operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
                resource=R7ResourceKind.CANDIDATE_REGISTRATION,
                job_id=graph["job_id"],
                resource_id=prepared["resource_id"],
                current="registering",
                target="registered",
                version=2,
                authorization_reference=graph["grant"],
                outcome=R7CandidateRegistrationOutcome(catalogue_media_id=media_id),
            ),
        )

    # Since 0089 either admin role permits reviewing. Check the actor against
    # each grant before revoking both and exercising the write trigger.
    for owner, site_admin, can_review in (
        (True, False, True),
        (False, True, True),
        (False, False, False),
    ):
        await _set_user_authority(
            r7_database,
            graph["owner_id"],
            owner=owner,
            site_admin=site_admin,
        )
        async with r7_database.sessions.begin() as session:
            current = await session.scalar(
                text("SELECT r7_actor_is_current(:actor, 'reviewer_recommendation_record')"),
                {"actor": reviewer_actor.id},
            )
            assert current is can_review
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="current user authority"):
            async with session.begin_nested():
                session.add(
                    R7ReviewerRecommendation(
                        job_id=graph["job_id"],
                        candidate_registration_id=prepared["resource_id"],
                        catalogue_media_id=media_id,
                        review_fingerprint=b"r" * 32,
                        outcome="needs_owner_review",
                        reason="Revoked Reviewer must not create new evidence.",
                        created_by_actor_id=reviewer_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
@pytest.mark.parametrize("target_state", ["ready", "cancel_requested"])
async def test_r7b3_red_direct_sql_job_owner_transition_is_bound_to_exact_owner(
    r7_database,
    target_state: str,
) -> None:  # type: ignore[no-untyped-def]
    if target_state == "ready":
        _, _, _, _, job_id = await _create_draft_job(r7_database)
        current_state, current_version = "draft", 1
    else:
        graph = await _correction_graph(r7_database)
        job_id = graph["job_id"]
        current_state, current_version = "running", 3
    other_owner_id, _ = await _owner_and_item(r7_database)
    other_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=other_owner_id,
    )
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="authorized owner"):
            async with session.begin_nested():
                await session.execute(
                    update(R7MediaRecoveryJob)
                    .where(R7MediaRecoveryJob.id == job_id)
                    .values(
                        state=target_state,
                        lock_version=current_version + 1,
                        last_transition_actor_id=other_actor.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"x" * 32,
                        last_transition_from_state=current_state,
                        last_transition_at=datetime.now(UTC),
                    )
                )


@pytest.mark.integration
@pytest.mark.parametrize("resource_kind", ["correction", "cleanup", "rollback"])
async def test_r7b3_red_owner_rows_are_bound_to_job_authorized_owner(
    r7_database,
    resource_kind: str,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    other_owner_id, _ = await _owner_and_item(r7_database)
    operation = {
        "correction": R7OperationKind.CORRECTION_TRANSITION,
        "cleanup": R7OperationKind.CLEANUP_TRANSITION,
        "rollback": R7OperationKind.ROLLBACK_TRANSITION,
    }[resource_kind]
    other_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=operation,
        user_id=other_owner_id,
    )
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="authorized owner"):
            async with session.begin_nested():
                if resource_kind == "correction":
                    await session.execute(
                        update(R7CorrectionRequest)
                        .where(R7CorrectionRequest.id == graph["correction_id"])
                        .values(
                            state="cancelled",
                            lock_version=3,
                            last_transition_actor_id=other_actor.id,
                            last_audit_correlation_id=uuid4(),
                            last_transition_idempotency_key=uuid4(),
                            last_transition_fingerprint=b"c" * 32,
                            last_transition_from_state="accepted",
                            last_transition_at=datetime.now(UTC),
                        )
                    )
                elif resource_kind == "cleanup":
                    session.add(
                        R7CleanupEvent(
                            job_id=graph["job_id"],
                            candidate_registration_id=None,
                            idempotency_key=uuid4(),
                            target_manifest_fingerprint=b"m" * 32,
                            target_count=1,
                            reason_code="r7b3_red",
                            state="planned",
                            request_fingerprint=b"q" * 32,
                            authorization_reference=graph["grant"],
                            created_by_actor_id=other_actor.id,
                            audit_correlation_id=uuid4(),
                        )
                    )
                    await session.flush()
                else:
                    session.add(
                        R7RollbackEvent(
                            job_id=graph["job_id"],
                            candidate_registration_id=None,
                            cleanup_event_id=None,
                            idempotency_key=uuid4(),
                            committed_boundary="none",
                            compensation_manifest_fingerprint=b"m" * 32,
                            reason_code="r7b3_red",
                            state="planned",
                            request_fingerprint=b"q" * 32,
                            authorization_reference=graph["grant"],
                            created_by_actor_id=other_actor.id,
                            audit_correlation_id=uuid4(),
                        )
                    )
                    await session.flush()


@pytest.mark.integration
@pytest.mark.parametrize("evidence_kind", ["subject", "source", "rights", "packet"])
async def test_r7b3_red_owner_evidence_is_bound_to_job_authorized_owner(
    r7_database,
    evidence_kind: str,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    other_owner_id, _ = await _owner_and_item(r7_database)
    operation = {
        "subject": R7OperationKind.SUBJECT_RECORD,
        "source": R7OperationKind.SOURCE_REFERENCE_RECORD,
        "rights": R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        "packet": R7OperationKind.PACKET_RECORD,
    }[evidence_kind]
    other_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=operation,
        user_id=other_owner_id,
    )
    async with r7_database.sessions.begin() as session:
        subject = await session.get(R7SubjectIdentityVersion, graph["subject_id"])
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        assert subject is not None and packet is not None
        source = None
        if evidence_kind == "rights":
            source_actor = await _actor(
                r7_database,
                actor_kind=R7ActorKind.USER,
                authority_kind=R7AuthorityKind.OWNER,
                operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
                user_id=graph["owner_id"],
            )
            source = R7SourceReferenceVersion(
                job_id=graph["job_id"],
                subject_identity_version_id=subject.id,
                reference_key="r7b3-rights-source",
                version_number=1,
                source_identifier="https://example.test/r7b3-rights",
                source_type="url",
                source_role="visual_verification_only",
                author_publisher="Synthetic fixture",
                accessed_on=date(2026, 11, 2),
                rights_metadata_json={"status": "allowed"},
                restrictions_json=[],
                reference_record_checksum=canonical_reference_record_checksum(
                    source_identifier="https://example.test/r7b3-rights",
                    source_type="url",
                    source_role="visual_verification_only",
                    author_publisher="Synthetic fixture",
                    accessed_on="2026-11-02",
                    rights_metadata={"status": "allowed"},
                    restrictions=[],
                    version=1,
                ),
                retained_asset_checksum=None,
                retained_asset_allowed=False,
                created_by_actor_id=source_actor.id,
                audit_correlation_id=uuid4(),
            )
            session.add(source)
            await session.flush([source])
        with pytest.raises(DBAPIError, match="authorized owner"):
            async with session.begin_nested():
                if evidence_kind == "subject":
                    row = R7SubjectIdentityVersion(
                        job_id=graph["job_id"],
                        catalogue_item_id=graph["item_id"],
                        version_number=2,
                        supersedes_id=subject.id,
                        normalized_identity="foreign Owner subject",
                        granularity="exact_modification",
                        facts_fingerprint=b"2" * 32,
                        identity_fingerprint=b"3" * 32,
                        identity_json={"name": "foreign Owner subject"},
                        created_by_actor_id=other_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                elif evidence_kind == "source":
                    row = R7SourceReferenceVersion(
                        job_id=graph["job_id"],
                        subject_identity_version_id=subject.id,
                        reference_key="r7b3-foreign-owner-source",
                        version_number=1,
                        source_identifier="https://example.test/r7b3-source",
                        source_type="url",
                        source_role="visual_verification_only",
                        author_publisher="Synthetic fixture",
                        accessed_on=date(2026, 11, 2),
                        rights_metadata_json={"status": "unknown"},
                        restrictions_json=[],
                        reference_record_checksum=canonical_reference_record_checksum(
                            source_identifier="https://example.test/r7b3-source",
                            source_type="url",
                            source_role="visual_verification_only",
                            author_publisher="Synthetic fixture",
                            accessed_on="2026-11-02",
                            rights_metadata={"status": "unknown"},
                            restrictions=[],
                            version=1,
                        ),
                        retained_asset_checksum=None,
                        retained_asset_allowed=False,
                        created_by_actor_id=other_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                elif evidence_kind == "rights":
                    assert source is not None
                    row = R7RightsDisposition(
                        source_reference_version_id=source.id,
                        version_number=1,
                        disposition="allowed",
                        restrictions_json=[],
                        decision_authority="owner",
                        decision_authority_user_id=other_owner_id,
                        decision_reference="synthetic-r7b3-red",
                        decided_at=datetime.now(UTC),
                        disposition_fingerprint=b"d" * 32,
                        created_by_actor_id=other_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                else:
                    row = R7GenerationPacket(
                        job_id=graph["job_id"],
                        subject_identity_version_id=subject.id,
                        packet_version=2,
                        supersedes_id=packet.id,
                        packet_checksum=b"2" * 32,
                        instruction_checksum=b"3" * 32,
                        reference_set_fingerprint=None,
                        transformation_description="Foreign Owner packet.",
                        sanitized_for_provider=True,
                        packet_json={"subject": "synthetic"},
                        created_by_actor_id=other_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                session.add(row)
                await session.flush([row])


@pytest.mark.integration
async def test_r7b3_red_draft_disallows_forward_attempt_creation(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id, _, command, job_id = await _create_draft_job(r7_database)
    subject_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SUBJECT_RECORD,
        user_id=owner_id,
    )
    packet_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.PACKET_RECORD,
        user_id=owner_id,
    )
    attempt_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.ATTEMPT_TRANSITION,
        identity="r7-orchestrator",
    )
    async with r7_database.sessions.begin() as session:
        subject = R7SubjectIdentityVersion(
            job_id=job_id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="draft preparation",
            granularity="exact_modification",
            facts_fingerprint=b"f" * 32,
            identity_fingerprint=b"i" * 32,
            identity_json={"name": "draft preparation"},
            created_by_actor_id=subject_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        packet = R7GenerationPacket(
            job_id=job_id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=b"p" * 32,
            instruction_checksum=b"n" * 32,
            reference_set_fingerprint=None,
            transformation_description="Synthetic draft packet.",
            sanitized_for_provider=True,
            packet_json={"subject": "synthetic"},
            created_by_actor_id=packet_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])
        with pytest.raises(DBAPIError, match="parent job phase"):
            async with session.begin_nested():
                session.add(
                    R7RenderAttempt(
                        job_id=job_id,
                        generation_packet_id=packet.id,
                        idempotency_key=uuid4(),
                        ordinal=1,
                        attempt_ceiling=command.attempt_ceiling,
                        packet_checksum=packet.packet_checksum,
                        state="prepared",
                        request_fingerprint=b"a" * 32,
                        authorization_reference=command.authorization_reference,
                        created_by_actor_id=attempt_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
async def test_r7b3_red_parent_phase_matrix_is_explicit_and_fail_closed(r7_database) -> None:  # type: ignore[no-untyped-def]
    cases = [
        ("draft", "r7_render_attempts", "insert", "service", "bounded_service", None, False),
        (
            "draft",
            "r7_correction_requests",
            "update",
            "service",
            "bounded_service",
            "consumed",
            False,
        ),
        (
            "ready",
            "r7_render_handoffs",
            "update",
            "service",
            "bounded_service",
            "dispatched",
            False,
        ),
        (
            "ready",
            "r7_correction_requests",
            "update",
            "service",
            "bounded_service",
            "consumed",
            False,
        ),
        (
            "running",
            "r7_render_handoffs",
            "update",
            "service",
            "bounded_service",
            "dispatched",
            True,
        ),
        (
            "paused",
            "r7_external_result_receipts",
            "update",
            "worker",
            "bounded_worker",
            "quarantined",
            False,
        ),
        ("paused", "r7_correction_requests", "update", "user", "owner", "accepted", True),
        (
            "paused",
            "r7_correction_requests",
            "update",
            "service",
            "bounded_service",
            "consumed",
            False,
        ),
        (
            "paused",
            "r7_subject_identity_versions",
            "insert",
            "user",
            "owner",
            None,
            False,
        ),
        ("cancel_requested", "r7_cleanup_events", "insert", "user", "owner", None, True),
        (
            "completed",
            "r7_rollback_events",
            "update",
            "system_recovery",
            "system_recovery",
            "executing",
            True,
        ),
        (
            "completed",
            "r7_candidate_registration_operations",
            "update",
            "service",
            "bounded_service",
            "registered",
            False,
        ),
    ]
    async with r7_database.sessions() as session:
        for state, table, mutation, actor_kind, authority, target, expected in cases:
            actual = await session.scalar(
                text(
                    "SELECT r7_parent_phase_allows(:state, :table, :mutation, "
                    ":actor_kind, :authority, :target)"
                ),
                {
                    "state": state,
                    "table": table,
                    "mutation": mutation,
                    "actor_kind": actor_kind,
                    "authority": authority,
                    "target": target,
                },
            )
            assert actual is expected, (state, table, mutation, target)


@pytest.mark.integration
async def test_r7b3_red_compound_replay_survives_later_job_cancellation(r7_database) -> None:  # type: ignore[no-untyped-def]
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
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        first = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        assert first.replayed is False
        receipt_id = first.receipt.id
        successor_id = first.next_attempt.id
    async with r7_database.sessions.begin() as session:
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
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        replay = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        assert replay.replayed is True
        assert replay.receipt.id == receipt_id
        assert replay.next_attempt.id == successor_id


@pytest.mark.integration
async def test_r7b3_red_compound_replay_binds_both_actor_identities(r7_database) -> None:  # type: ignore[no-untyped-def]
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
    other_correction_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        identity="r7-orchestrator",
    )
    other_attempt_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.ATTEMPT_TRANSITION,
        identity="r7-orchestrator",
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
    for correction_actor_id, attempt_actor_id in (
        (other_correction_actor.id, graph["attempt_actor_id"]),
        (graph["service_correction_actor_id"], other_attempt_actor.id),
    ):
        async with r7_database.sessions.begin() as session:
            correction_actor = await session.get(R7OperationActor, correction_actor_id)
            attempt_actor = await session.get(R7OperationActor, attempt_actor_id)
            assert correction_actor is not None and attempt_actor is not None
            with pytest.raises(R7Conflict, match="idempotency_conflict"):
                await repository.consume_correction_and_create_attempt(
                    session,
                    correction_actor=correction_actor,
                    attempt_actor=attempt_actor,
                    command=command,
                )


@pytest.mark.integration
@pytest.mark.parametrize(
    "changed",
    [
        "actor",
        "audit_correlation",
        "authorization_reference",
        "authorization_fingerprint",
        "manifest_version",
        "manifest_fingerprint",
        "owner",
        "item",
        "expected_item_facts",
        "attempt_ceiling",
        "request_fingerprint",
    ],
)
async def test_r7b3_red_create_job_replay_identity_is_exact(
    r7_database,
    changed: str,
) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    other_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    other_owner_id, other_item_id = await _owner_and_item(r7_database)
    other_owner_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=other_owner_id,
    )
    command = _job_command(owner_id, item_id)
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        persisted = await session.get(R7OperationActor, actor.id)
        assert persisted is not None
        await repository.create_job(session, actor=persisted, command=command)
    replay_command: R7CreateJobCommand = command
    replay_actor_id = actor.id
    if changed == "actor":
        replay_actor_id = other_actor.id
    elif changed == "audit_correlation":
        replay_command = replace(command, audit_correlation_id=uuid4())
    elif changed == "authorization_reference":
        replay_command = replace(command, authorization_reference="owner-intent:changed")
    elif changed == "authorization_fingerprint":
        replay_command = replace(command, authorization_fingerprint=b"z" * 32)
    elif changed == "manifest_version":
        replay_command = replace(command, manifest_version="r7b3-changed")
    elif changed == "manifest_fingerprint":
        replay_command = replace(command, manifest_fingerprint=b"z" * 32)
    elif changed == "owner":
        replay_actor_id = other_owner_actor.id
        replay_command = replace(command, authorized_owner_user_id=other_owner_id)
    elif changed == "item":
        replay_command = replace(command, catalogue_item_id=other_item_id)
    elif changed == "expected_item_facts":
        replay_command = replace(command, expected_item_facts_fingerprint=b"z" * 32)
    elif changed == "attempt_ceiling":
        replay_command = replace(command, attempt_ceiling=command.attempt_ceiling + 1)
    else:
        replay_command = replace(command, request_fingerprint=b"z" * 32)
    async with r7_database.sessions.begin() as session:
        replay_actor = await session.get(R7OperationActor, replay_actor_id)
        assert replay_actor is not None
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.create_job(
                session,
                actor=replay_actor,
                command=replay_command,
            )


@pytest.mark.integration
@pytest.mark.parametrize(
    "changed",
    [
        "audit_correlation",
        "request_fingerprint",
        "authorization_reference",
        "expected_version",
        "job",
        "correction",
    ],
)
async def test_r7b3_compound_replay_rejects_changed_command_identity(
    r7_database,
    changed: str,
) -> None:  # type: ignore[no-untyped-def]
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
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )

    other_graph = await _correction_graph(r7_database) if changed in {"job", "correction"} else None
    if changed == "audit_correlation":
        replay_command = replace(command, audit_correlation_id=uuid4())
    elif changed == "request_fingerprint":
        replay_command = replace(command, request_fingerprint=b"z" * 32)
    elif changed == "authorization_reference":
        replay_command = replace(command, authorization_reference="owner-intent:changed")
    elif changed == "expected_version":
        replay_command = replace(command, expected_version=command.expected_version + 1)
    elif changed == "job":
        assert other_graph is not None
        replay_command = replace(command, job_id=other_graph["job_id"])
    else:
        assert other_graph is not None
        replay_command = replace(command, correction_request_id=other_graph["correction_id"])

    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.consume_correction_and_create_attempt(
                session,
                correction_actor=correction_actor,
                attempt_actor=attempt_actor,
                command=replay_command,
            )


async def _prepare_serialized_action(database, graph, kind: str):  # type: ignore[no-untyped-def]
    if kind in {"handoff", "result", "qa"}:
        if kind == "qa":
            actor = await _actor(
                database,
                actor_kind=R7ActorKind.WORKER,
                authority_kind=R7AuthorityKind.BOUNDED_WORKER,
                operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
                identity="r7-ingress-worker",
            )
            return {"kind": kind, "actor_id": actor.id}
        return {"kind": kind}
    actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=(
            R7OperationKind.ATTEMPT_TRANSITION
            if kind in {"attempt", "insert"}
            else R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION
        ),
        identity="r7-orchestrator",
    )
    async with database.sessions.begin() as session:
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        subject = await session.get(R7SubjectIdentityVersion, graph["subject_id"])
        result = await session.get(R7ExternalResultReceipt, graph["result_id"])
        assert packet is not None and subject is not None and result is not None
        if kind in {"attempt", "insert"}:
            if kind == "insert":
                return {"kind": kind, "actor_id": actor.id}
            row = R7RenderAttempt(
                job_id=graph["job_id"],
                generation_packet_id=packet.id,
                idempotency_key=uuid4(),
                ordinal=3,
                attempt_ceiling=3,
                packet_checksum=packet.packet_checksum,
                state="prepared",
                request_fingerprint=b"s" * 32,
                authorization_reference=graph["grant"],
                created_by_actor_id=actor.id,
                audit_correlation_id=uuid4(),
            )
            session.add(row)
            await session.flush([row])
            return {"kind": kind, "resource_id": row.id, "actor_id": actor.id}
        factual_actor = await _actor(
            database,
            actor_kind=R7ActorKind.WORKER,
            authority_kind=R7AuthorityKind.BOUNDED_WORKER,
            operation_kind=R7OperationKind.FACTUAL_QA_RECORD,
            identity="r7-ingress-worker",
        )
        factual = R7FactualVisualQaResult(
            job_id=graph["job_id"],
            subject_identity_version_id=subject.id,
            generation_packet_id=packet.id,
            external_result_id=result.id,
            subject_fingerprint=subject.identity_fingerprint,
            packet_checksum=packet.packet_checksum,
            result_checksum=result.output_checksum,
            ruleset_version=f"r7b3-{uuid4()}",
            model_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"v" * 32,
            findings_json=[],
            created_by_actor_id=factual_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(factual)
        await session.flush([factual])
        row = R7CandidateRegistrationOperation(
            job_id=graph["job_id"],
            catalogue_item_id=graph["item_id"],
            external_result_id=result.id,
            technical_qa_result_id=graph["qa_id"],
            factual_visual_qa_result_id=factual.id,
            idempotency_key=uuid4(),
            expected_item_facts_fingerprint=subject.facts_fingerprint,
            expected_output_checksum=result.output_checksum,
            rights_set_fingerprint=b"r" * 32,
            qa_set_fingerprint=b"q" * 32,
            state="prepared",
            request_fingerprint=b"g" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(row)
        await session.flush([row])
        return {"kind": kind, "resource_id": row.id, "actor_id": actor.id}


async def _execute_serialized_action(session, graph, prepared):  # type: ignore[no-untyped-def]
    repository = R7FoundationRepository()
    kind = prepared["kind"]
    if kind == "insert":
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        assert packet is not None
        row = R7RenderAttempt(
            job_id=graph["job_id"],
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            ordinal=3,
            attempt_ceiling=3,
            packet_checksum=packet.packet_checksum,
            state="prepared",
            request_fingerprint=b"i" * 32,
            authorization_reference=graph["grant"],
            created_by_actor_id=prepared["actor_id"],
            audit_correlation_id=uuid4(),
        )
        session.add(row)
        await session.flush([row])
        return
    if kind == "qa":
        result = await session.get(R7ExternalResultReceipt, graph["result_id"])
        assert result is not None
        row = R7TechnicalQaResult(
            job_id=graph["job_id"],
            external_result_id=result.id,
            result_checksum=result.output_checksum,
            ruleset_version=f"r7b3-concurrency-{uuid4()}",
            tool_version="fixture-v1",
            outcome="pass",
            evidence_checksum=b"e" * 32,
            checks_json=[],
            created_by_actor_id=prepared["actor_id"],
            audit_correlation_id=uuid4(),
        )
        session.add(row)
        await session.flush([row])
        return
    if kind == "handoff":
        actor = await session.get(R7OperationActor, graph["handoff_actor_id"])
        request = _transition(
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
    elif kind == "result":
        actor = await session.get(R7OperationActor, graph["result_actor_id"])
        request = _transition(
            operation=R7OperationKind.RESULT_TRANSITION,
            resource=R7ResourceKind.EXTERNAL_RESULT,
            job_id=graph["job_id"],
            resource_id=graph["result_id"],
            current="received",
            target="quarantined",
            version=1,
            authorization_reference=graph["grant"],
            outcome=R7ExternalResultQuarantineOutcome(quarantine_locator_fingerprint=b"l" * 32),
        )
    elif kind == "attempt":
        actor = await session.get(R7OperationActor, prepared["actor_id"])
        request = _transition(
            operation=R7OperationKind.ATTEMPT_TRANSITION,
            resource=R7ResourceKind.ATTEMPT,
            job_id=graph["job_id"],
            resource_id=prepared["resource_id"],
            current="prepared",
            target="handoff_pending",
            version=1,
            authorization_reference=graph["grant"],
        )
    else:
        actor = await session.get(R7OperationActor, prepared["actor_id"])
        request = _transition(
            operation=R7OperationKind.CANDIDATE_REGISTRATION_TRANSITION,
            resource=R7ResourceKind.CANDIDATE_REGISTRATION,
            job_id=graph["job_id"],
            resource_id=prepared["resource_id"],
            current="prepared",
            target="registering",
            version=1,
            authorization_reference=graph["grant"],
        )
    assert actor is not None
    await repository.transition(session, actor=actor, request=request)


async def _execute_parent_transition(session, graph, target: str):  # type: ignore[no-untyped-def]
    actor_id = (
        graph["owner_job_actor_id"]
        if target == "cancel_requested"
        else graph["service_job_actor_id"]
    )
    actor = await session.get(R7OperationActor, actor_id)
    assert actor is not None
    await R7FoundationRepository().transition(
        session,
        actor=actor,
        request=_transition(
            operation=R7OperationKind.JOB_TRANSITION,
            resource=R7ResourceKind.JOB,
            job_id=graph["job_id"],
            resource_id=graph["job_id"],
            current="running",
            target=target,
            version=3,
            authorization_reference=graph["grant"],
        ),
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("kind", "parent_target"),
    [
        ("attempt", "paused"),
        ("handoff", "cancel_requested"),
        ("result", "cancel_requested"),
        ("qa", "cancel_requested"),
        ("registration", "completed"),
        ("insert", "cancel_requested"),
    ],
)
async def test_r7b3_red_parent_transition_wins_and_rejects_late_child_commit(
    r7_database,
    kind: str,
    parent_target: str,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    prepared = await _prepare_serialized_action(r7_database, graph, kind)
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def child_mutation() -> str:
        try:
            async with r7_database.sessions.begin() as session:
                pid = await session.scalar(text("SELECT pg_backend_pid()"))
                assert pid is not None
                pid_ready.set_result(pid)
                await _execute_serialized_action(session, graph, prepared)
            return "committed"
        except DBAPIError, R7Conflict:
            return "rejected"

    async with r7_database.sessions.begin() as parent_session:
        await _execute_parent_transition(parent_session, graph, parent_target)
        child_task = asyncio.create_task(child_mutation())
        await _wait_until_backend_is_lock_blocked(r7_database, await pid_ready)
    assert await child_task == "rejected"


@pytest.mark.integration
@pytest.mark.parametrize(
    ("kind", "parent_target"),
    [
        ("attempt", "paused"),
        ("handoff", "cancel_requested"),
        ("result", "cancel_requested"),
        ("qa", "cancel_requested"),
        ("registration", "completed"),
        ("insert", "cancel_requested"),
    ],
)
async def test_r7b3_red_child_commit_wins_and_parent_waits_for_parent_lock(
    r7_database,
    kind: str,
    parent_target: str,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    prepared = await _prepare_serialized_action(r7_database, graph, kind)
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def parent_transition() -> str:
        try:
            async with r7_database.sessions.begin() as session:
                pid = await session.scalar(text("SELECT pg_backend_pid()"))
                assert pid is not None
                pid_ready.set_result(pid)
                await _execute_parent_transition(session, graph, parent_target)
            return "committed"
        except DBAPIError, R7Conflict:
            return "rejected"

    async with r7_database.sessions.begin() as child_session:
        await _execute_serialized_action(child_session, graph, prepared)
        parent_task = asyncio.create_task(parent_transition())
        await _wait_until_backend_is_lock_blocked(r7_database, await pid_ready)
    assert await parent_task == "committed"


@pytest.mark.integration
async def test_r7b3_red_compound_replay_keeps_one_receipt_and_successor(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"u" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        first = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        second = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        assert first.receipt.id == second.receipt.id
        assert first.next_attempt.id == second.next_attempt.id
    async with r7_database.sessions() as session:
        receipts = list(
            await session.scalars(
                select(R7StateTransitionAudit).where(
                    R7StateTransitionAudit.idempotency_key == command.idempotency_key
                )
            )
        )
        assert len(receipts) == 1


@pytest.mark.integration
@pytest.mark.parametrize("parent_target", ["paused", "completed"])
async def test_r7b3_new_correction_consume_requires_running_parent(
    r7_database,
    parent_target: str,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    await _execute_parent_transition_for_test(r7_database, graph, parent_target)
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"p" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        with pytest.raises(R7Conflict, match="job_not_active"):
            await R7FoundationRepository().consume_correction_and_create_attempt(
                session,
                correction_actor=correction_actor,
                attempt_actor=attempt_actor,
                command=command,
            )


async def _execute_parent_transition_for_test(database, graph, target: str) -> None:  # type: ignore[no-untyped-def]
    async with database.sessions.begin() as session:
        await _execute_parent_transition(session, graph, target)


@pytest.mark.integration
async def test_r7b3_compound_successor_identity_facts_are_immutable(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    command = R7ConsumeCorrectionCommand(
        job_id=graph["job_id"],
        correction_request_id=graph["correction_id"],
        expected_version=2,
        idempotency_key=uuid4(),
        request_fingerprint=b"i" * 32,
        authorization_reference=graph["grant"],
        audit_correlation_id=uuid4(),
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        correction_actor = await session.get(R7OperationActor, graph["service_correction_actor_id"])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert correction_actor is not None and attempt_actor is not None
        consumed = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=correction_actor,
            attempt_actor=attempt_actor,
            command=command,
        )
        with pytest.raises(DBAPIError, match="lineage is invalid|immutable orchestration facts"):
            async with session.begin_nested():
                await session.execute(
                    update(R7RenderAttempt)
                    .where(R7RenderAttempt.id == consumed.next_attempt.id)
                    .values(
                        ordinal=consumed.next_attempt.ordinal + 1,
                        state="handoff_pending",
                        lock_version=2,
                        last_transition_actor_id=attempt_actor.id,
                        last_audit_correlation_id=uuid4(),
                        last_transition_idempotency_key=uuid4(),
                        last_transition_fingerprint=b"x" * 32,
                        last_transition_from_state="prepared",
                        last_transition_at=datetime.now(UTC),
                    )
                )
