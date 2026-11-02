"""R7B.4 regressions for fresh authority, replay privacy, and sealed packets."""

from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tests.integration.test_r7_foundation import (
    _actor,
    _job_command,
    _owner_and_item,
    _transition,
)
from tests.integration.test_r7b2_red_contract import _correction_graph

from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7FoundationRepository,
    R7OperationKind,
    R7ResourceKind,
    canonical_reference_record_checksum,
)
from scale_model_collection.models import User
from scale_model_collection.r7_models import (
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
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
    reviewer: bool,
) -> None:
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "UPDATE users SET status = :status, is_owner_admin = :owner, "
                "is_catalogue_reviewer = :reviewer WHERE id = :user_id"
            ),
            {
                "status": status,
                "owner": owner,
                "reviewer": reviewer,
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

        await _set_user_authority(r7_database, owner_id, owner=False, reviewer=True)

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
        await _set_user_authority(r7_database, owner_id, owner=True, reviewer=False)
        async with session_a.begin():
            loaded = await session_a.get(R7OperationActor, actor.id)
            assert loaded is not None
            principal = await repository.principal(session_a, loaded)
            assert principal.user_is_reviewer is False


@pytest.mark.integration
async def test_r7b4_red_owner_scope_denial_does_not_disclose_job_or_receipt(r7_database) -> None:  # type: ignore[no-untyped-def]
    _, _, _, _, foreign_job_id = await _draft_job(r7_database)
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
