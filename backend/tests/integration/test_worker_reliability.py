"""P7.10 worker concurrency, retry, fencing, heartbeat, and drain coverage."""

import asyncio
import os
import signal
import sys
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import delete, func, select, update
from tests.destructive_safety import isolated_database_url

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import (
    EmailCommand,
    NotificationEmailCommand,
    TransientEmailError,
)
from scale_model_collection.jobs import (
    Worker,
    claim_job,
    complete_job,
    fail_job,
    prune_operational_history,
    renew_lease,
)
from scale_model_collection.models import BackgroundJob, JobStatus, WorkerInstance, WorkerState
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.worker_ops import failed_jobs, queue_status, worker_availability


class RecordingEmailService:
    def __init__(self, *, delay: float = 0) -> None:
        self.delay = delay
        self.intents: list[str] = []

    async def send_verification_email(self, command: EmailCommand) -> str:
        if self.delay:
            await asyncio.sleep(self.delay)
        self.intents.append(str(command.intent_id))
        return f"test:{command.intent_id}"

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self.send_verification_email(command)

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        self.intents.append(str(command.intent_id))
        return f"test:{command.intent_id}"


class TransientEmailService(RecordingEmailService):
    async def send_verification_email(self, command: EmailCommand) -> str:
        raise TransientEmailError("temporary provider failure")


class BlockingEmailService(RecordingEmailService):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def send_verification_email(self, command: EmailCommand) -> str:
        self.started.set()
        await self.release.wait()
        return await super().send_verification_email(command)


@pytest.fixture
async def worker_context() -> AsyncIterator[tuple[Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        worker_id="p7-10-test",
        worker_poll_seconds=0.05,
        worker_lease_seconds=10,
        worker_heartbeat_seconds=1,
        worker_stale_seconds=5,
        worker_shutdown_grace_seconds=5,
    )
    database = Database(isolated_database_url())
    async with database.sessions.begin() as session:
        await session.execute(delete(BackgroundJob))
        await session.execute(delete(WorkerInstance))
    yield database, settings
    async with database.sessions.begin() as session:
        await session.execute(delete(BackgroundJob))
        await session.execute(delete(WorkerInstance))
    await database.dispose()


def _email_job(
    settings: Settings, *, max_attempts: int = 6, kind: str = "send_verification_email"
) -> BackgroundJob:
    job_id = uuid4()
    return BackgroundJob(
        id=job_id,
        kind=kind,
        payload_encrypted=encrypt_job_payload(
            {
                "recipient": "worker-test@example.test",
                "locale": "en",
                "link": "https://example.invalid/en/verify-email?token=synthetic",
                "expires_at": (utcnow() + timedelta(hours=1)).isoformat(),
            },
            job_id=str(job_id),
            settings=settings,
        ),
        idempotency_key=f"p7-10:{job_id}",
        max_attempts=max_attempts,
        run_after=utcnow() - timedelta(seconds=1),
    )


@pytest.mark.integration
async def test_two_workers_process_backlog_once_and_isolate_poison_job(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    jobs = [_email_job(settings) for _ in range(100)]
    poison = _email_job(settings, kind="unsupported-p7-10-kind")
    async with database.sessions.begin() as session:
        session.add_all([*jobs, poison])
    email = RecordingEmailService(delay=0.001)
    workers = [
        Worker(database.sessions, settings, email, worker_id=f"p7-10-worker-{index}")
        for index in range(2)
    ]
    generated_a = Worker(database.sessions, settings, email)
    generated_b = Worker(database.sessions, settings, email)
    assert generated_a.worker_id != generated_b.worker_id
    assert generated_a.worker_id.startswith("p7-10-test:")

    async def drain(worker: Worker) -> None:
        while await worker.run_once():
            pass

    await asyncio.gather(*(drain(worker) for worker in workers))
    async with database.sessions() as session:
        succeeded = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.status == JobStatus.SUCCEEDED)
            )
            or 0
        )
        poison_row = await session.get(BackgroundJob, poison.id)
    assert succeeded == 100
    assert len(email.intents) == len(set(email.intents)) == 100
    assert poison_row is not None and poison_row.status == JobStatus.DEAD
    assert poison_row.payload_encrypted is None


@pytest.mark.integration
async def test_expired_lease_reclaims_and_fences_stale_worker(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    async with database.sessions.begin() as session:
        session.add(_email_job(settings))
    async with database.sessions.begin() as session:
        original = await claim_job(session, worker_id="worker-a", lease_seconds=10)
    assert original is not None
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == original.id)
            .values(lease_expires_at=utcnow() - timedelta(seconds=1))
        )
    async with database.sessions.begin() as session:
        assert not await renew_lease(
            session,
            job_id=original.id,
            worker_id="worker-a",
            lease_token=original.lease_token,
            lease_seconds=10,
        )
    async with database.sessions.begin() as session:
        reclaimed = await claim_job(session, worker_id="worker-b", lease_seconds=10)
    assert reclaimed is not None and reclaimed.lease_token != original.lease_token
    async with database.sessions.begin() as session:
        assert not await complete_job(
            session, job=original, worker_id="worker-a", provider_message_id="stale"
        )
        assert not await fail_job(
            session,
            job=original,
            worker_id="worker-a",
            summary="stale",
            permanent=False,
        )
        assert await complete_job(
            session, job=reclaimed, worker_id="worker-b", provider_message_id="current"
        )


@pytest.mark.integration
async def test_retry_schedule_uses_persisted_attempt_limit(
    worker_context: tuple[Database, Settings],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    database, settings = worker_context
    job = _email_job(settings, max_attempts=2)
    async with database.sessions.begin() as session:
        session.add(job)
    monkeypatch.setattr("scale_model_collection.jobs.random.uniform", lambda _a, _b: 1.0)
    worker = Worker(
        database.sessions,
        settings.model_copy(update={"worker_max_attempts": 6}),
        TransientEmailService(),
        worker_id="retry-worker",
    )
    caplog.set_level("INFO", logger="scale_model_collection.worker")
    before = utcnow()
    assert await worker.run_once()
    async with database.sessions.begin() as session:
        row = await session.get(BackgroundJob, job.id)
        assert row is not None and row.status == JobStatus.RETRY_WAIT
        assert 59 <= (row.run_after - before).total_seconds() <= 62
        row.run_after = utcnow() - timedelta(seconds=1)
    assert await worker.run_once()
    async with database.sessions() as session:
        row = await session.get(BackgroundJob, job.id)
    assert row is not None and row.status == JobStatus.DEAD
    assert row.attempts == 2 and row.payload_encrypted is None
    events = [getattr(record, "event", None) for record in caplog.records]
    assert "job.claimed" in events
    assert "job.started" in events
    assert "job.retry_scheduled" in events
    assert "job.dead" in events
    assert all("temporary provider failure" not in record.getMessage() for record in caplog.records)


@pytest.mark.integration
@pytest.mark.parametrize("corrupt_payload", [b"not-a-valid-encrypted-payload", None])
async def test_corrupt_encrypted_payload_is_redacted_and_terminal(
    worker_context: tuple[Database, Settings],
    corrupt_payload: bytes | None,
) -> None:
    database, settings = worker_context
    job = _email_job(settings)
    job.payload_encrypted = corrupt_payload
    async with database.sessions.begin() as session:
        session.add(job)
    worker = Worker(
        database.sessions,
        settings,
        RecordingEmailService(),
        worker_id="corrupt-payload-worker",
    )
    assert await worker.run_once()
    async with database.sessions() as session:
        row = await session.get(BackgroundJob, job.id)
    assert row is not None and row.status == JobStatus.DEAD
    assert row.attempts == 1 and row.payload_encrypted is None
    assert row.last_error_summary == "invalid encrypted job payload"


@pytest.mark.integration
async def test_long_handler_renews_lease_before_expiry(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    job_row = _email_job(settings)
    async with database.sessions.begin() as session:
        session.add(job_row)
    worker = Worker(
        database.sessions,
        settings,
        RecordingEmailService(),
        worker_id="renewal-worker",
    )
    async with database.sessions.begin() as session:
        job = await claim_job(session, worker_id=worker.worker_id, lease_seconds=10)
    assert job is not None
    async with database.sessions() as session:
        initial_expiry = await session.scalar(
            select(BackgroundJob.lease_expires_at).where(BackgroundJob.id == job.id)
        )

    async def slow_operation() -> str:
        await asyncio.sleep(3.6)
        return "renewed"

    assert await worker._with_lease_renewal(job, slow_operation()) == "renewed"
    async with database.sessions() as session:
        renewed_expiry = await session.scalar(
            select(BackgroundJob.lease_expires_at).where(BackgroundJob.id == job.id)
        )
    assert initial_expiry is not None and renewed_expiry is not None
    assert renewed_expiry > initial_expiry


@pytest.mark.integration
async def test_worker_heartbeat_status_and_graceful_drain(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    first, second = _email_job(settings), _email_job(settings)
    async with database.sessions.begin() as session:
        session.add_all([first, second])
    email = BlockingEmailService()
    worker = Worker(
        database.sessions,
        settings,
        email,
        worker_id="p7-10-graceful-worker",
    )
    stop = asyncio.Event()
    task = asyncio.create_task(worker.run_forever(stop))
    await asyncio.wait_for(email.started.wait(), timeout=3)
    stop.set()
    await asyncio.sleep(0.05)
    async with database.sessions() as session:
        heartbeat = await session.get(WorkerInstance, worker.worker_id)
    assert heartbeat is not None and heartbeat.state == WorkerState.DRAINING
    assert not task.done()
    email.release.set()
    await asyncio.wait_for(task, timeout=3)
    async with database.sessions() as session:
        heartbeat = await session.get(WorkerInstance, worker.worker_id)
        remaining = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.status == JobStatus.QUEUED)
            )
            or 0
        )
    assert heartbeat is not None and heartbeat.state == WorkerState.STOPPED
    assert heartbeat.stopped_at is not None
    assert remaining == 1


@pytest.mark.integration
async def test_worker_availability_distinguishes_aggregate_and_instance_state(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    none = await worker_availability(database.sessions, stale_seconds=settings.worker_stale_seconds)
    stale_at = utcnow() - timedelta(seconds=settings.worker_stale_seconds + 1)
    async with database.sessions.begin() as session:
        session.add_all(
            [
                WorkerInstance(
                    worker_id="stale-a",
                    state=WorkerState.RUNNING,
                    started_at=stale_at,
                    last_heartbeat_at=stale_at,
                ),
                WorkerInstance(
                    worker_id="fresh-b",
                    state=WorkerState.RUNNING,
                    started_at=utcnow(),
                    last_heartbeat_at=utcnow(),
                ),
                WorkerInstance(
                    worker_id="stopped-d",
                    state=WorkerState.STOPPED,
                    started_at=utcnow(),
                    last_heartbeat_at=utcnow(),
                    stopped_at=utcnow(),
                ),
                WorkerInstance(
                    worker_id="draining-c",
                    state=WorkerState.DRAINING,
                    started_at=utcnow(),
                    last_heartbeat_at=utcnow(),
                ),
            ]
        )

    aggregate = await worker_availability(
        database.sessions, stale_seconds=settings.worker_stale_seconds
    )
    stale = await worker_availability(
        database.sessions, stale_seconds=settings.worker_stale_seconds, worker_id="stale-a"
    )
    draining = await worker_availability(
        database.sessions, stale_seconds=settings.worker_stale_seconds, worker_id="draining-c"
    )
    replacement = await worker_availability(
        database.sessions, stale_seconds=settings.worker_stale_seconds, worker_id="fresh-b"
    )
    stopped = await worker_availability(
        database.sessions, stale_seconds=settings.worker_stale_seconds, worker_id="stopped-d"
    )

    assert none == {"scope": "aggregate", "status": "unavailable"}
    assert aggregate == {"scope": "aggregate", "status": "available"}
    assert stale == {"scope": "instance", "status": "unavailable"}
    assert draining == {"scope": "instance", "status": "unavailable"}
    assert replacement == {"scope": "instance", "status": "available"}
    assert stopped == {"scope": "instance", "status": "unavailable"}


@pytest.mark.integration
async def test_polling_loop_recovers_after_transient_database_failure(
    worker_context: tuple[Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, settings = worker_context
    worker = Worker(
        database.sessions,
        settings,
        RecordingEmailService(),
        worker_id="database-recovery-worker",
    )
    stop = asyncio.Event()
    attempts = 0

    async def flaky_poll() -> bool:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError("synthetic database restart")
        stop.set()
        return False

    monkeypatch.setattr(worker, "run_once", flaky_poll)
    await asyncio.wait_for(worker.run_forever(stop), timeout=3)
    assert attempts == 2
    async with database.sessions() as session:
        row = await session.get(WorkerInstance, worker.worker_id)
    assert row is not None and row.state == WorkerState.STOPPED


@pytest.mark.integration
async def test_operator_visibility_is_bounded_and_payload_free(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    dead = _email_job(settings, max_attempts=1, kind="unsupported-p7-10-kind")
    async with database.sessions.begin() as session:
        session.add(dead)
    worker = Worker(
        database.sessions,
        settings,
        RecordingEmailService(),
        worker_id="dead-job-worker",
    )
    assert await worker.run_once()
    stale_at = utcnow() - timedelta(seconds=10)
    async with database.sessions.begin() as session:
        session.add(
            WorkerInstance(
                worker_id="stale-worker",
                started_at=stale_at,
                last_heartbeat_at=stale_at,
                state=WorkerState.RUNNING,
            )
        )
    status = await queue_status(database.sessions, stale_seconds=3)
    failures = await failed_jobs(database.sessions, limit=10)
    assert status["jobs"]["dead"] == 1  # type: ignore[index]
    assert status["workers"] == {"healthy": 0, "stale": 1, "stopped": 0}
    assert failures[0]["id"] == str(dead.id)
    assert "payload_encrypted" not in failures[0]
    assert "lease_token" not in failures[0]


@pytest.mark.integration
async def test_terminal_history_retention_never_prunes_active_work(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    old = utcnow() - timedelta(days=100)
    succeeded = _email_job(settings)
    succeeded.status = JobStatus.SUCCEEDED
    succeeded.payload_encrypted = None
    succeeded.completed_at = old
    dead = _email_job(settings)
    dead.status = JobStatus.DEAD
    dead.payload_encrypted = None
    dead.completed_at = old
    queued = _email_job(settings)
    async with database.sessions.begin() as session:
        session.add_all(
            [
                succeeded,
                dead,
                queued,
                WorkerInstance(
                    worker_id="old-stopped-worker",
                    started_at=old,
                    last_heartbeat_at=old,
                    state=WorkerState.STOPPED,
                    stopped_at=old,
                ),
            ]
        )
    async with database.sessions.begin() as session:
        await prune_operational_history(session, settings=settings)
    async with database.sessions() as session:
        assert await session.get(BackgroundJob, succeeded.id) is None
        assert await session.get(BackgroundJob, dead.id) is None
        assert await session.get(BackgroundJob, queued.id) is not None
        assert await session.get(WorkerInstance, "old-stopped-worker") is None


@pytest.mark.integration
async def test_operational_maintenance_invokes_bounded_message_evidence_purge(
    worker_context: tuple[Database, Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database, settings = worker_context
    observed: dict[str, object] = {}

    async def fake_purge(
        session: object,
        *,
        batch_size: int,
        now: datetime,
    ) -> int:
        observed.update(session=session, batch_size=batch_size, now=now)
        return 2

    monkeypatch.setattr(
        "scale_model_collection.jobs.purge_due_direct_message_report_evidence",
        fake_purge,
    )
    async with database.sessions.begin() as session:
        await prune_operational_history(session, settings=settings)

    assert observed["batch_size"] == 500
    assert isinstance(observed["now"], datetime)


async def _wait_for_process_worker(database: Database, prefix: str) -> WorkerInstance:
    # The release builder is deliberately CPU-constrained and may need more than
    # three seconds to import the worker module while the full suite is active.
    # Keep this a bounded startup wait; the assertions below still verify the
    # graceful-stop and hard-kill semantics themselves.
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 15
    while loop.time() < deadline:
        async with database.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(WorkerInstance).where(WorkerInstance.worker_id.startswith(prefix))
                    )
                )
                .scalars()
                .one_or_none()
            )
        if row is not None:
            return row
        await asyncio.sleep(0.1)
    raise AssertionError("worker process did not register a heartbeat")


@pytest.mark.integration
async def test_real_worker_process_sigterm_and_hard_kill_are_visible(
    worker_context: tuple[Database, Settings],
) -> None:
    database, _settings = worker_context
    environment = os.environ.copy()
    environment.update(
        {
            "SMC_DATABASE_URL": isolated_database_url(),
            "SMC_ENVIRONMENT": "test",
            "SMC_PROCESS_ROLE": "worker",
            "SMC_WORKER_POLL_SECONDS": "0.05",
            "SMC_WORKER_HEARTBEAT_SECONDS": "1",
            "SMC_WORKER_STALE_SECONDS": "5",
            "SMC_WORKER_SHUTDOWN_GRACE_SECONDS": "5",
        }
    )

    environment["SMC_WORKER_ID"] = "p7-10-sigterm"
    graceful = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "scale_model_collection.worker",
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    graceful_row = await _wait_for_process_worker(database, "p7-10-sigterm:")
    graceful.send_signal(signal.SIGTERM)
    assert await asyncio.wait_for(graceful.wait(), timeout=8) == 0
    async with database.sessions() as session:
        graceful_row = await session.get(WorkerInstance, graceful_row.worker_id)
    assert graceful_row is not None and graceful_row.state == WorkerState.STOPPED

    environment["SMC_WORKER_ID"] = "p7-10-hard-kill"
    killed = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "scale_model_collection.worker",
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    killed_row = await _wait_for_process_worker(database, "p7-10-hard-kill:")
    killed.kill()
    assert await asyncio.wait_for(killed.wait(), timeout=5) < 0
    async with database.sessions.begin() as session:
        await session.execute(
            update(WorkerInstance)
            .where(WorkerInstance.worker_id == killed_row.worker_id)
            .values(last_heartbeat_at=utcnow() - timedelta(seconds=10))
        )
    status = await queue_status(database.sessions, stale_seconds=5)
    assert status["workers"] == {"healthy": 0, "stale": 1, "stopped": 1}


async def test_scoped_worker_only_claims_selected_jobs(
    worker_context: tuple[Database, Settings],
) -> None:
    database, settings = worker_context
    other = _email_job(settings, kind="send_password_reset_email")
    verification = _email_job(settings)
    async with database.sessions.begin() as session:
        session.add_all([other, verification])
    worker = Worker(database.sessions, settings, RecordingEmailService())
    assert not await worker.run_once(only_kinds=frozenset())
    assert await worker.run_once(only_kinds=frozenset({"send_verification_email"}))
    assert not await worker.run_once(only_kinds=frozenset({"send_verification_email"}))
    async with database.sessions() as session:
        pending = await session.get(BackgroundJob, other.id)
        assert pending and pending.attempts == 0
    assert await worker.run_once()
