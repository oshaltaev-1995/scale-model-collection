"""R7B.4 regressions for fresh authority, replay privacy, and sealed packets."""

import asyncio
from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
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

from scale_model_collection.models import User
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7OperationKind,
    R7ResourceKind,
    canonical_reference_record_checksum,
)
from scale_model_collection.r7_models import (
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RightsDisposition,
    R7SourceReferenceVersion,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)

ZERO_UUID = UUID(int=0)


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


async def _draft_job(database):  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(database)
    create_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    transition_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    command = _job_command(owner_id, item_id)
    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, create_actor.id)
        assert actor is not None
        created = await R7FoundationRepository().create_job(session, actor=actor, command=command)
    return owner_id, item_id, command, transition_actor.id, created.resource.id


@pytest.mark.integration
async def test_r7b4_red_exact_replay_rechecks_fresh_owner_role(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, _, _, actor_id, job_id = await _draft_job(r7_database)
    repository = R7FoundationRepository()
    key = uuid4()

    async with r7_database.sessions() as session_a:
        async with session_a.begin():
            actor = await session_a.get(R7OperationActor, actor_id)
            job = await session_a.get(R7MediaRecoveryJob, job_id)
            cached_user = await session_a.get(User, owner_id)
            assert actor is not None and job is not None and cached_user is not None
            request = _transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current="draft",
                target="ready",
                version=1,
                authorization_reference=job.authorization_reference,
                key=key,
            )
            first = await repository.transition(session_a, actor=actor, request=request)
            assert first.replayed is False

        # The replay linearized before revocation remains a valid historical result.
        async with session_a.begin():
            actor = await session_a.get(R7OperationActor, actor_id)
            assert actor is not None
            before_revoke = await repository.transition(session_a, actor=actor, request=request)
            assert before_revoke.replayed is True

        await _set_user_authority(r7_database, owner_id, owner=False, site_admin=True)

        # The same long-lived Session must not reuse its cached User authority.
        async with session_a.begin():
            actor = await session_a.get(R7OperationActor, actor_id)
            assert actor is not None
            with pytest.raises(R7AuthorityDenied):
                await repository.transition(session_a, actor=actor, request=request)


@pytest.mark.integration
async def test_r7b4_red_reviewer_principal_is_fresh_after_revocation(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, _ = await _owner_and_item(r7_database)
    actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.REVIEWER,
        operation_kind=R7OperationKind.REVIEWER_RECOMMENDATION_RECORD,
        user_id=owner_id,
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions() as session_a:
        async with session_a.begin():
            loaded = await session_a.get(R7OperationActor, actor.id)
            cached_user = await session_a.get(User, owner_id)
            assert loaded is not None and cached_user is not None
            principal = await repository.principal(session_a, loaded)
            assert principal.user_is_reviewer is True
        # Either admin role grants review authority. Keep the same ORM session
        # through both partial revocations and the final loss of all privileges.
        for owner, site_admin, can_review in (
            (True, False, True),
            (False, True, True),
            (False, False, False),
        ):
            await _set_user_authority(r7_database, owner_id, owner=owner, site_admin=site_admin)
            async with session_a.begin():
                loaded = await session_a.get(R7OperationActor, actor.id)
                assert loaded is not None
                principal = await repository.principal(session_a, loaded)
                assert principal.user_is_owner is owner
                assert principal.user_is_reviewer is can_review


@pytest.mark.integration
async def test_r7b4_red_owner_scope_denial_does_not_disclose_job_or_receipt(r7_database) -> None:  # type: ignore[no-untyped-def]
    _, _, _, foreign_actor_id, foreign_job_id = await _draft_job(r7_database)
    other_owner_id, _ = await _owner_and_item(r7_database)
    other_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=other_owner_id,
    )
    async with r7_database.sessions.begin() as session:
        foreign_job = await session.get(R7MediaRecoveryJob, foreign_job_id)
        actor = await session.get(R7OperationActor, other_actor.id)
        assert foreign_job is not None and actor is not None
        known_key = uuid4()
        foreign_actor = await session.get(R7OperationActor, foreign_actor_id)
        assert foreign_actor is not None
        await R7FoundationRepository().transition(
            session,
            actor=foreign_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=foreign_job.id,
                resource_id=foreign_job.id,
                current="draft",
                target="ready",
                version=1,
                authorization_reference=foreign_job.authorization_reference,
                key=known_key,
            ),
        )
        requests = (
            _transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=uuid4(),
                resource_id=uuid4(),
                current="draft",
                target="ready",
                version=1,
                authorization_reference=foreign_job.authorization_reference,
                key=uuid4(),
            ),
            _transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=foreign_job.id,
                resource_id=foreign_job.id,
                current="draft",
                target="ready",
                version=1,
                authorization_reference=foreign_job.authorization_reference,
                key=known_key,
            ),
        )
        codes: list[str] = []
        repository = R7FoundationRepository()
        for request in requests:
            try:
                await repository.transition(session, actor=actor, request=request)
            except (R7AuthorityDenied, R7Conflict) as exc:
                codes.append(str(exc))
        assert codes == ["resource_scope_denied", "resource_scope_denied"]


@pytest.mark.integration
async def test_r7b4_actor_denial_is_identical_before_job_lookup(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, _, _, _, job_id = await _draft_job(r7_database)
    wrong_operation_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    async with r7_database.sessions.begin() as session:
        job = await session.get(R7MediaRecoveryJob, job_id)
        actor = await session.get(R7OperationActor, wrong_operation_actor.id)
        assert job is not None and actor is not None
        for target_id in (uuid4(), job.id):
            with pytest.raises(R7AuthorityDenied, match="actor_operation_mismatch"):
                await R7FoundationRepository().transition(
                    session,
                    actor=actor,
                    request=_transition(
                        operation=R7OperationKind.JOB_TRANSITION,
                        resource=R7ResourceKind.JOB,
                        job_id=target_id,
                        resource_id=target_id,
                        current="draft",
                        target="ready",
                        version=1,
                        authorization_reference=job.authorization_reference,
                    ),
                )


@pytest.mark.integration
async def test_r7b4_red_create_job_replay_returns_fresh_row(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, _, command, transition_actor_id, _ = await _draft_job(r7_database)
    create_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    command = replace(
        command,
        idempotency_key=uuid4(),
        audit_correlation_id=uuid4(),
    )
    repository = R7FoundationRepository()
    async with r7_database.sessions() as session_a:
        async with session_a.begin():
            actor = await session_a.get(R7OperationActor, create_actor.id)
            assert actor is not None
            created = await repository.create_job(session_a, actor=actor, command=command)
            job_id = created.resource.id
            grant = created.resource.authorization_reference
        async with r7_database.sessions.begin() as session_b:
            transition_actor = await session_b.get(R7OperationActor, transition_actor_id)
            assert transition_actor is not None
            await repository.transition(
                session_b,
                actor=transition_actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job_id,
                    resource_id=job_id,
                    current="draft",
                    target="ready",
                    version=1,
                    authorization_reference=grant,
                ),
            )
        async with session_a.begin():
            actor = await session_a.get(R7OperationActor, create_actor.id)
            assert actor is not None
            replay = await repository.create_job(session_a, actor=actor, command=command)
            assert replay.replayed is True
            assert replay.resource.state == "ready"
            assert replay.resource.lock_version == 2
            assert replay.resource.last_transition_actor_id == transition_actor_id


@pytest.mark.integration
async def test_r7b4_red_packet_references_cannot_be_added_after_downstream_use(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    source_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
        user_id=graph["owner_id"],
    )
    rights_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        user_id=graph["owner_id"],
    )
    packet_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.PACKET_RECORD,
        user_id=graph["owner_id"],
    )
    checksum = canonical_reference_record_checksum(
        source_identifier="https://example.test/r7b4-late",
        source_type="url",
        source_role="visual_verification_only",
        author_publisher="Synthetic fixture",
        accessed_on="2026-11-02",
        rights_metadata={"status": "allowed"},
        restrictions=[],
        version=1,
    )
    async with r7_database.sessions.begin() as session:
        source = R7SourceReferenceVersion(
            job_id=graph["job_id"],
            subject_identity_version_id=graph["subject_id"],
            reference_key="r7b4-late-reference",
            version_number=1,
            source_identifier="https://example.test/r7b4-late",
            source_type="url",
            source_role="visual_verification_only",
            author_publisher="Synthetic fixture",
            accessed_on=date(2026, 11, 2),
            rights_metadata_json={"status": "allowed"},
            restrictions_json=[],
            reference_record_checksum=checksum,
            retained_asset_checksum=None,
            retained_asset_allowed=False,
            created_by_actor_id=source_actor.id,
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
            decision_authority_user_id=graph["owner_id"],
            decision_reference="synthetic-owner-decision",
            decided_at=datetime.now(UTC),
            disposition_fingerprint=b"d" * 32,
            created_by_actor_id=rights_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(rights)
        await session.flush([rights])
        with pytest.raises(DBAPIError, match="sealed|membership"):
            async with session.begin_nested():
                session.add(
                    R7GenerationPacketReference(
                        packet_id=graph["packet_id"],
                        source_reference_version_id=source.id,
                        rights_disposition_id=rights.id,
                        ordinal=1,
                        created_by_actor_id=packet_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
@pytest.mark.parametrize(
    ("authority", "decision_user_mode"),
    [
        ("owner", None),
        ("owner", "other"),
        ("qualified_legal_review", None),
        ("operator_record", None),
    ],
)
async def test_r7b4_red_rights_authority_is_exact_and_fail_closed(
    r7_database,
    authority: str,
    decision_user_mode: str | None,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    decision_user = None
    if decision_user_mode == "other":
        decision_user, _ = await _owner_and_item(r7_database)
    source_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
        user_id=graph["owner_id"],
    )
    rights_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        user_id=graph["owner_id"],
    )
    async with r7_database.sessions.begin() as session:
        source = R7SourceReferenceVersion(
            job_id=graph["job_id"],
            subject_identity_version_id=graph["subject_id"],
            reference_key=f"r7b4-rights-{authority}",
            version_number=1,
            source_identifier=f"https://example.test/r7b4/{authority}",
            source_type="url",
            source_role="visual_verification_only",
            author_publisher="Synthetic fixture",
            accessed_on=date(2026, 11, 2),
            rights_metadata_json={"status": "allowed"},
            restrictions_json=[],
            reference_record_checksum=b"r" * 32,
            retained_asset_checksum=None,
            retained_asset_allowed=False,
            created_by_actor_id=source_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(source)
        await session.flush([source])
        with pytest.raises(DBAPIError, match="rights authority"):
            async with session.begin_nested():
                session.add(
                    R7RightsDisposition(
                        source_reference_version_id=source.id,
                        version_number=1,
                        disposition="allowed",
                        restrictions_json=[],
                        decision_authority=authority,
                        decision_authority_user_id=decision_user,
                        decision_reference="synthetic-red",
                        decided_at=datetime.now(UTC),
                        disposition_fingerprint=b"d" * 32,
                        created_by_actor_id=rights_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()


@pytest.mark.integration
async def test_r7b4_red_zero_uuid_is_rejected_by_python_and_database(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    with pytest.raises(DBAPIError, match="zero UUID"):
        async with r7_database.sessions.begin() as session:
            session.add(
                R7OperationActor(
                    id=ZERO_UUID,
                    actor_kind="user",
                    authority_kind="owner",
                    user_id=owner_id,
                    non_user_identity=None,
                    operation_kind="job_create",
                    audit_correlation_id=uuid4(),
                )
            )
            await session.flush()
    with pytest.raises(DBAPIError, match="zero UUID"):
        async with r7_database.sessions.begin() as session:
            session.add(
                R7OperationActor(
                    actor_kind="user",
                    authority_kind="owner",
                    user_id=owner_id,
                    non_user_identity=None,
                    operation_kind="job_create",
                    audit_correlation_id=ZERO_UUID,
                )
            )
            await session.flush()

    actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    async with r7_database.sessions.begin() as session:
        loaded = await session.get(R7OperationActor, actor.id)
        assert loaded is not None
        with pytest.raises(R7Conflict, match="identity"):
            await R7FoundationRepository().create_job(
                session,
                actor=loaded,
                command=replace(
                    _job_command(owner_id, item_id),
                    idempotency_key=ZERO_UUID,
                ),
            )

    _, _, _, transition_actor_id, job_id = await _draft_job(r7_database)
    async with r7_database.sessions.begin() as session:
        transition_actor = await session.get(R7OperationActor, transition_actor_id)
        job = await session.get(R7MediaRecoveryJob, job_id)
        assert transition_actor is not None and job is not None
        with pytest.raises(R7AuthorityDenied, match="audit_identity_required"):
            await R7FoundationRepository().transition(
                session,
                actor=transition_actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job.id,
                    resource_id=job.id,
                    current="draft",
                    target="ready",
                    version=1,
                    authorization_reference=job.authorization_reference,
                    key=ZERO_UUID,
                ),
            )


@pytest.mark.integration
async def test_r7b4_red_changed_create_identity_still_conflicts(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    command = _job_command(owner_id, item_id)
    async with r7_database.sessions.begin() as session:
        loaded = await session.get(R7OperationActor, actor.id)
        assert loaded is not None
        repository = R7FoundationRepository()
        await repository.create_job(session, actor=loaded, command=command)
        with pytest.raises(R7Conflict, match="idempotency_conflict"):
            await repository.create_job(
                session,
                actor=loaded,
                command=replace(command, manifest_fingerprint=b"x" * 32),
            )


@pytest.mark.integration
async def test_r7b4_sealed_packet_has_database_verified_membership_and_is_immutable(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    async with r7_database.sessions.begin() as session:
        packet = await session.get(R7GenerationPacket, graph["packet_id"])
        assert packet is not None
        database_fingerprint = await session.scalar(
            text("SELECT r7_packet_reference_fingerprint(:packet_id)"),
            {"packet_id": packet.id},
        )
        assert packet.assembly_state == "sealed"
        assert packet.reference_set_fingerprint == database_fingerprint
        assert packet.sealed_at is not None
        membership = await session.scalar(
            select(R7GenerationPacketReference).where(
                R7GenerationPacketReference.packet_id == packet.id
            )
        )
        assert membership is not None
        assert membership.created_by_actor_id is not None
        assert membership.audit_correlation_id.int != 0

        with pytest.raises(DBAPIError, match="immutable"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packet_references SET ordinal = 2 "
                        "WHERE packet_id = :packet_id"
                    ),
                    {"packet_id": packet.id},
                )
        with pytest.raises(DBAPIError, match="durable evidence"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "DELETE FROM r7_generation_packet_references WHERE packet_id = :packet_id"
                    ),
                    {"packet_id": packet.id},
                )
        with pytest.raises(DBAPIError, match="one-time sealing"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets "
                        "SET reference_set_fingerprint = :fingerprint WHERE id = :packet_id"
                    ),
                    {"packet_id": packet.id, "fingerprint": b"x" * 32},
                )


@pytest.mark.integration
async def test_r7b4_unsealed_packet_cannot_start_downstream_work(r7_database) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    packet_actor = await _actor(
        r7_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.PACKET_RECORD,
        user_id=graph["owner_id"],
    )
    async with r7_database.sessions.begin() as session:
        packet = R7GenerationPacket(
            job_id=graph["job_id"],
            subject_identity_version_id=graph["subject_id"],
            packet_version=2,
            supersedes_id=graph["packet_id"],
            packet_checksum=b"2" * 32,
            instruction_checksum=b"3" * 32,
            reference_set_fingerprint=None,
            transformation_description="Synthetic assembling packet.",
            sanitized_for_provider=True,
            packet_json={"subject": "synthetic"},
            created_by_actor_id=packet_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])
        attempt_actor = await session.get(R7OperationActor, graph["attempt_actor_id"])
        assert attempt_actor is not None
        with pytest.raises(DBAPIError, match="lineage"):
            async with session.begin_nested():
                session.add(
                    R7RenderAttempt(
                        job_id=graph["job_id"],
                        generation_packet_id=packet.id,
                        idempotency_key=uuid4(),
                        ordinal=2,
                        attempt_ceiling=3,
                        packet_checksum=packet.packet_checksum,
                        state="prepared",
                        request_fingerprint=b"a" * 32,
                        authorization_reference=graph["grant"],
                        created_by_actor_id=attempt_actor.id,
                        audit_correlation_id=uuid4(),
                    )
                )
                await session.flush()
        packet_owner = await session.get(R7OperationActor, packet_actor.id)
        assert packet_owner is not None
        with pytest.raises(R7Conflict, match="packet_reference_ordinals_invalid"):
            await R7FoundationRepository().seal_generation_packet(
                session,
                actor=packet_owner,
                job_id=graph["job_id"],
                packet_id=packet.id,
                audit_correlation_id=uuid4(),
            )


@pytest.mark.integration
async def test_r7b4_child_scope_denial_precedes_child_and_receipt_lookup(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    graph = await _correction_graph(r7_database)
    other = await _correction_graph(r7_database)
    async with r7_database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph["handoff_actor_id"])
        assert actor is not None
        requests = (
            _transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=graph["job_id"],
                resource_id=uuid4(),
                current="prepared",
                target="dispatched",
                version=1,
                authorization_reference=graph["grant"],
                outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"h" * 32),
            ),
            _transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=graph["job_id"],
                resource_id=other["handoff_id"],
                current="prepared",
                target="dispatched",
                version=1,
                authorization_reference=graph["grant"],
                outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"h" * 32),
            ),
        )
        for request in requests:
            with pytest.raises(R7AuthorityDenied, match="resource_scope_denied"):
                await R7FoundationRepository().transition(session, actor=actor, request=request)


@pytest.mark.integration
async def test_r7b4_raw_child_update_can_deadlock_and_must_retry_transaction(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    """Raw SQL may deadlock; only repository mutations promise parent-first locks."""

    graph = await _correction_graph(r7_database)
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def raw_child_update() -> str:
        try:
            async with r7_database.sessions.begin() as raw_session:
                pid = await raw_session.scalar(text("SELECT pg_backend_pid()"))
                assert pid is not None
                pid_ready.set_result(pid)
                await raw_session.execute(
                    text(
                        "UPDATE r7_render_handoffs SET failure_code = failure_code "
                        "WHERE id = :handoff_id"
                    ),
                    {"handoff_id": graph["handoff_id"]},
                )
            return "committed"
        except DBAPIError as exc:
            return str(getattr(exc.orig, "sqlstate", "database_error"))

    repository_result = "committed"
    async with r7_database.sessions.begin() as repository_session:
        await repository_session.execute(
            text("SELECT id FROM r7_media_recovery_jobs WHERE id = :job_id FOR UPDATE"),
            {"job_id": graph["job_id"]},
        )
        raw_task = asyncio.create_task(raw_child_update())
        await _wait_until_backend_is_lock_blocked(r7_database, await pid_ready)
        actor = await repository_session.get(R7OperationActor, graph["handoff_actor_id"])
        assert actor is not None
        try:
            await R7FoundationRepository().transition(
                repository_session,
                actor=actor,
                request=_transition(
                    operation=R7OperationKind.HANDOFF_TRANSITION,
                    resource=R7ResourceKind.HANDOFF,
                    job_id=graph["job_id"],
                    resource_id=graph["handoff_id"],
                    current="prepared",
                    target="dispatched",
                    version=1,
                    authorization_reference=graph["grant"],
                    outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"h" * 32),
                ),
            )
        except DBAPIError as exc:
            repository_result = str(getattr(exc.orig, "sqlstate", "database_error"))
    raw_result = await raw_task
    assert "40P01" in {repository_result, raw_result}
