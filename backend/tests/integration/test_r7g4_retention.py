"""R7G.4 RED regressions for durable R7 authority-job retention."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import DBAPIError
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7g_recovery import _authorize, _fixture
from tests.integration.test_worker_reliability import _email_job

from scale_model_collection.jobs import (
    Worker,
    claim_job,
    complete_job,
    fail_job,
    prune_operational_history,
)
from scale_model_collection.models import BackgroundJob, JobStatus, WorkerInstance, WorkerState
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7CompensationTarget,
    R7OwnerRecoveryGrant,
)
from scale_model_collection.r7_recovery import R7AuthorizedEvent, R7RecoveryService
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration


async def _aged_r7_authority_job(
    database: Any,
    *,
    status: JobStatus,
) -> tuple[Any, R7RecoveryService, dict[str, object], R7AuthorizedEvent, dict[str, object]]:
    fixture, storage, manifest = await _fixture(database)
    service = R7RecoveryService(database.sessions, storage, fixture.settings)
    authorized = (await _authorize(database, service, manifest, fixture.owner_id))[0]
    worker_id = f"r7g4-terminalize-{status.value}"
    async with database.sessions.begin() as session:
        claimed = await claim_job(session, worker_id=worker_id, lease_seconds=30)
    assert claimed is not None and claimed.id == authorized.background_job_id
    async with database.sessions.begin() as session:
        if status is JobStatus.SUCCEEDED:
            assert await complete_job(
                session,
                job=claimed,
                worker_id=worker_id,
                provider_message_id="r7g4-retained-authority",
            )
        else:
            assert await fail_job(
                session,
                job=claimed,
                worker_id=worker_id,
                summary="synthetic retained R7 terminal failure",
                permanent=True,
            )
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == authorized.background_job_id)
            .values(completed_at=utcnow() - timedelta(days=100))
        )
    async with database.sessions() as session:
        row = await session.get(BackgroundJob, authorized.background_job_id)
    assert row is not None and row.status == status.value and row.r7_authority_payload is not None
    payload = json.loads(json.dumps(row.r7_authority_payload, sort_keys=True))
    return fixture, service, manifest, authorized, payload


def _ordinary_terminal_job(settings: Any, *, status: JobStatus, age_days: int) -> BackgroundJob:
    row = _email_job(settings)
    row.status = status
    row.completed_at = utcnow() - timedelta(days=age_days)
    row.payload_encrypted = None
    if status is JobStatus.DEAD:
        row.last_error_summary = "synthetic old ordinary failure"
    return row


async def _authority_snapshot(database: Any, result: R7AuthorizedEvent) -> dict[str, object]:
    async with database.sessions() as session:
        job = await session.get(BackgroundJob, result.background_job_id)
        authorization = await session.get(R7CompensationAuthorization, result.authorization_id)
        event = await session.get(R7CleanupEvent, result.event_id)
        assert job is not None and authorization is not None and event is not None
        grant = await session.get(R7OwnerRecoveryGrant, authorization.owner_grant_id)
        assert grant is not None
        target_ids = tuple(
            await session.scalars(
                select(R7CompensationTarget.id)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        return {
            "job_id": job.id,
            "job_status": job.status,
            "authority_payload": json.loads(json.dumps(job.r7_authority_payload, sort_keys=True)),
            "authorization_id": authorization.id,
            "grant_id": grant.id,
            "grant_result_identity_map": json.loads(
                json.dumps(grant.result_identity_map, sort_keys=True)
            ),
            "event_id": event.id,
            "event_state": event.state,
            "target_ids": target_ids,
        }


async def test_prune_retains_aged_r7_authority_jobs_and_removes_ordinary_history(
    r7_database: Any,
) -> None:
    (
        succeeded_fixture,
        succeeded_service,
        succeeded_manifest,
        succeeded,
        succeeded_payload,
    ) = await _aged_r7_authority_job(r7_database, status=JobStatus.SUCCEEDED)
    dead_fixture, dead_service, dead_manifest, dead, dead_payload = await _aged_r7_authority_job(
        r7_database, status=JobStatus.DEAD
    )
    old_succeeded = _ordinary_terminal_job(
        succeeded_fixture.settings,
        status=JobStatus.SUCCEEDED,
        age_days=100,
    )
    old_dead = _ordinary_terminal_job(
        succeeded_fixture.settings,
        status=JobStatus.DEAD,
        age_days=100,
    )
    recent = _ordinary_terminal_job(
        succeeded_fixture.settings,
        status=JobStatus.SUCCEEDED,
        age_days=1,
    )
    async with r7_database.sessions.begin() as session:
        session.add_all([old_succeeded, old_dead, recent])

    before = {
        succeeded.event_id: await _authority_snapshot(r7_database, succeeded),
        dead.event_id: await _authority_snapshot(r7_database, dead),
    }
    print("R7G4_TRACE direct-prune-start")
    try:
        async with r7_database.sessions.begin() as session:
            await prune_operational_history(session, settings=succeeded_fixture.settings)
    except DBAPIError as error:
        assert "R7 background authority history cannot be deleted" in str(error)
        async with r7_database.sessions() as session:
            assert await session.get(BackgroundJob, old_succeeded.id) is not None
            assert await session.get(BackgroundJob, old_dead.id) is not None
            assert await session.get(BackgroundJob, succeeded.background_job_id) is not None
            assert await session.get(BackgroundJob, dead.background_job_id) is not None
        print("R7G4_TRACE direct-prune-rolled-back-with-ordinary-history-retained")
        pytest.fail(
            "generic pruning collided with durable R7 authority history and rolled back",
            pytrace=False,
        )
    print("R7G4_TRACE direct-prune-committed")

    async with r7_database.sessions() as session:
        assert await session.get(BackgroundJob, old_succeeded.id) is None
        assert await session.get(BackgroundJob, old_dead.id) is None
        assert await session.get(BackgroundJob, recent.id) is not None
        succeeded_row = await session.get(BackgroundJob, succeeded.background_job_id)
        dead_row = await session.get(BackgroundJob, dead.background_job_id)
    assert succeeded_row is not None and succeeded_row.r7_authority_payload == succeeded_payload
    assert dead_row is not None and dead_row.r7_authority_payload == dead_payload
    assert await _authority_snapshot(r7_database, succeeded) == before[succeeded.event_id]
    assert await _authority_snapshot(r7_database, dead) == before[dead.event_id]

    replayed_succeeded = (
        await _authorize(
            r7_database,
            succeeded_service,
            succeeded_manifest,
            succeeded_fixture.owner_id,
        )
    )[0]
    replayed_dead = (
        await _authorize(
            r7_database,
            dead_service,
            dead_manifest,
            dead_fixture.owner_id,
        )
    )[0]
    assert replayed_succeeded.replayed and replayed_succeeded.event_id == succeeded.event_id
    assert replayed_dead.replayed and replayed_dead.event_id == dead.event_id

    async with r7_database.sessions.begin() as session:
        await prune_operational_history(session, settings=succeeded_fixture.settings)
    print("R7G4_TRACE direct-prune-repeat-committed")


async def test_direct_delete_of_r7_authority_job_remains_rejected(r7_database: Any) -> None:
    _fixture_row, _service, _manifest, authorized, _payload = await _aged_r7_authority_job(
        r7_database,
        status=JobStatus.SUCCEEDED,
    )
    with pytest.raises(DBAPIError, match="R7 background authority history cannot be deleted"):
        async with r7_database.sessions.begin() as session:
            await session.execute(
                delete(BackgroundJob).where(BackgroundJob.id == authorized.background_job_id)
            )
    async with r7_database.sessions() as session:
        assert await session.get(BackgroundJob, authorized.background_job_id) is not None
    print("R7G4_TRACE direct-delete-rejected")


async def test_worker_startup_and_repeat_maintenance_retain_aged_r7_authority_jobs(
    r7_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture, _service, _manifest, authorized, payload = await _aged_r7_authority_job(
        r7_database,
        status=JobStatus.SUCCEEDED,
    )
    old_succeeded = _ordinary_terminal_job(
        fixture.settings,
        status=JobStatus.SUCCEEDED,
        age_days=100,
    )
    old_dead = _ordinary_terminal_job(
        fixture.settings,
        status=JobStatus.DEAD,
        age_days=100,
    )
    async with r7_database.sessions.begin() as session:
        session.add_all([old_succeeded, old_dead])

    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        worker_id=f"r7g4-startup-{authorized.event_id}",
    )
    stop = asyncio.Event()
    polling_entered = asyncio.Event()

    async def bounded_poll() -> bool:
        polling_entered.set()
        stop.set()
        return False

    monkeypatch.setattr(worker, "run_once", bounded_poll)
    print("R7G4_TRACE worker-startup-begin")
    await asyncio.wait_for(worker.run_forever(stop), timeout=5)
    assert polling_entered.is_set()
    print("R7G4_TRACE worker-startup-stopped")

    async with r7_database.sessions() as session:
        assert await session.get(BackgroundJob, old_succeeded.id) is None
        assert await session.get(BackgroundJob, old_dead.id) is None
        retained = await session.get(BackgroundJob, authorized.background_job_id)
        worker_row = await session.get(WorkerInstance, worker.worker_id)
    assert retained is not None and retained.r7_authority_payload == payload
    assert worker_row is not None and worker_row.state == WorkerState.STOPPED.value

    async with r7_database.sessions.begin() as session:
        await prune_operational_history(session, settings=fixture.settings)
    async with r7_database.sessions() as session:
        assert await session.get(BackgroundJob, authorized.background_job_id) is not None
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.r7_authority_payload.is_not(None))
                )
                or 0
            )
            == 1
        )
    print("R7G4_TRACE repeat-maintenance-committed")
