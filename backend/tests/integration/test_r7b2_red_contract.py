"""RED PostgreSQL/repository checks for the R7B.2 durable foundation."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import DBAPIError

from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7FoundationRepository,
    R7OperationKind,
    R7ResourceKind,
)
from scale_model_collection.r7_models import (
    R7MediaRecoveryJob,
    R7OperationActor,
    R7StateTransitionAudit,
)
from tests.integration.test_r7_foundation import (
    _actor,
    _job_command,
    _owner_and_item,
    _transition,
    r7_database,
)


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
