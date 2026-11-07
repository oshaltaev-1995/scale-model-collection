"""R7G.3 RED regressions for commit authority, manifests and exact storage versions."""

from __future__ import annotations

import asyncio
from contextlib import AbstractAsyncContextManager
from types import TracebackType
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7g1_recovery import _authority_counts, _owner_context
from tests.integration.test_r7g2_recovery import _two_subject_operation
from tests.integration.test_r7g_recovery import _authorize, _fixture

from scale_model_collection.jobs import Worker
from scale_model_collection.models import CatalogueItem, Session, User
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7OwnerRecoveryGrant,
)
from scale_model_collection.r7_recovery import R7RecoveryError, R7RecoveryService
from scale_model_collection.security import encrypt_job_payload
from scale_model_collection.storage import (
    S3ObjectStorage,
    StorageAtomicDeleteUnsupported,
    StorageNotFound,
    StorageVersionMismatch,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration


class _CommitBarrier(AbstractAsyncContextManager[AsyncSession]):
    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        ready: asyncio.Event,
        release: asyncio.Event,
    ) -> None:
        self._factory = factory
        self._ready = ready
        self._release = release
        self._session: AsyncSession | None = None
        self._transaction: AbstractAsyncContextManager[AsyncSession] | None = None

    async def __aenter__(self) -> AsyncSession:
        self._session = self._factory()
        self._transaction = self._session.begin()
        await self._transaction.__aenter__()
        return self._session

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None:
        assert self._session is not None and self._transaction is not None
        try:
            if exc_type is None:
                self._ready.set()
                await self._release.wait()
            return await self._transaction.__aexit__(exc_type, exc, traceback)
        finally:
            await self._session.close()


class _BarrierSessions:
    """Pause one service transaction after its body and before COMMIT."""

    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        ready: asyncio.Event,
        release: asyncio.Event,
    ) -> None:
        self._factory = factory
        self._ready = ready
        self._release = release

    def __call__(self) -> AsyncSession:
        return self._factory()

    def begin(self) -> _CommitBarrier:
        return _CommitBarrier(self._factory, self._ready, self._release)


class _RawAuthorityPathService(R7RecoveryService):
    """Model a direct-SQL consumer which does not take application authority locks."""

    async def _current_grant_owner(  # type: ignore[override]
        self,
        session: AsyncSession,
        grant: R7OwnerRecoveryGrant,
    ) -> User:
        stored_session = await session.get(Session, grant.issued_session_id)
        owner = await session.get(User, grant.owner_user_id)
        assert stored_session is not None and owner is not None
        return owner


async def _wait_for_postgresql_blocker(
    engine: Any,
    *,
    backend_pid: int,
    competing_task: asyncio.Task[None],
) -> bool:
    """Observe a real PostgreSQL lock wait, never infer it from a fixed sleep."""

    for _ in range(200):
        if competing_task.done():
            return False
        async with engine.connect() as connection:
            blockers = await connection.scalar(
                text("SELECT cardinality(pg_blocking_pids(:backend_pid))"),
                {"backend_pid": backend_pid},
            )
        if blockers:
            return True
        await asyncio.sleep(0.01)
    return False


_AUTHORITY_MUTATIONS: dict[str, str] = {
    "revoked_session": "UPDATE sessions SET revoked_at = clock_timestamp() WHERE id = :row_id",
    "idle_expired": (
        "UPDATE sessions SET idle_expires_at = clock_timestamp() - interval '1 second' "
        "WHERE id = :row_id"
    ),
    "absolute_expired": (
        "UPDATE sessions SET absolute_expires_at = clock_timestamp() - interval '1 second' "
        "WHERE id = :row_id"
    ),
    "owner_role_removed": "UPDATE users SET is_owner_admin = false WHERE id = :row_id",
    "inactive_owner": "UPDATE users SET status = 'disabled' WHERE id = :row_id",
    "deleted_owner": "UPDATE users SET deleted_at = clock_timestamp() WHERE id = :row_id",
}


@pytest.mark.parametrize("invalidity", tuple(_AUTHORITY_MUTATIONS))
async def test_authority_lock_linearizes_revocation_after_consumption(
    r7_database: Any,
    invalidity: str,
) -> None:
    """If consumption owns authority locks first, a competing change must wait."""

    fixture, storage, manifest = await _fixture(r7_database)
    issue_service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    nonce = uuid4()
    grant = await issue_service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=nonce,
    )
    ready, release = asyncio.Event(), asyncio.Event()
    service = _RawAuthorityPathService(
        _BarrierSessions(r7_database.sessions, ready, release),  # type: ignore[arg-type]
        storage,
        fixture.settings,
    )
    consume_task = asyncio.create_task(
        service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    )
    await asyncio.wait_for(ready.wait(), timeout=10)
    pid_ready: asyncio.Future[int] = asyncio.get_running_loop().create_future()
    row_id = (
        context.session.id
        if "session" in invalidity or "expired" in invalidity
        else fixture.owner_id
    )

    async def revoke() -> None:
        async with r7_database.engine.connect() as connection:
            async with connection.begin():
                backend_pid = int(await connection.scalar(text("SELECT pg_backend_pid()")))
                pid_ready.set_result(backend_pid)
                await connection.execute(
                    text(_AUTHORITY_MUTATIONS[invalidity]),
                    {"row_id": row_id},
                )

    revocation_task = asyncio.create_task(revoke())
    backend_pid = await asyncio.wait_for(pid_ready, timeout=10)
    try:
        assert await _wait_for_postgresql_blocker(
            r7_database.engine,
            backend_pid=backend_pid,
            competing_task=revocation_task,
        )
    finally:
        release.set()
    result = await asyncio.wait_for(consume_task, timeout=10)
    await asyncio.wait_for(revocation_task, timeout=10)
    assert len(result) == 1


@pytest.mark.parametrize("invalidity", tuple(_AUTHORITY_MUTATIONS))
async def test_authority_change_committed_first_rejects_complete_consumption(
    r7_database: Any,
    invalidity: str,
) -> None:
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    nonce = uuid4()
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=nonce,
    )
    row_id = (
        context.session.id
        if "session" in invalidity or "expired" in invalidity
        else fixture.owner_id
    )
    async with r7_database.engine.begin() as connection:
        await connection.execute(text(_AUTHORITY_MUTATIONS[invalidity]), {"row_id": row_id})
    baseline = await _authority_counts(r7_database)
    with pytest.raises((R7RecoveryError, DBAPIError)):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    assert await _authority_counts(r7_database) == baseline


@pytest.mark.parametrize("expiry", ("grant", "idle", "absolute"))
async def test_database_time_expiry_between_validation_and_commit_rolls_back_everything(
    r7_database: Any,
    expiry: str,
) -> None:
    fixture, storage, manifest = await _fixture(r7_database)
    issue_service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    nonce = uuid4()
    grant = await issue_service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=nonce,
    )
    async with r7_database.engine.begin() as connection:
        if expiry == "grant":
            await connection.execute(
                text(
                    "ALTER TABLE r7_owner_recovery_grants DISABLE TRIGGER "
                    "trg_r7_owner_grant_transition"
                )
            )
            await connection.execute(
                text(
                    "UPDATE r7_owner_recovery_grants SET expires_at = "
                    "clock_timestamp() + interval '1 second' WHERE id = :row_id"
                ),
                {"row_id": grant.grant_id},
            )
        else:
            column = "idle_expires_at" if expiry == "idle" else "absolute_expires_at"
            await connection.execute(
                text(
                    f"UPDATE sessions SET {column} = clock_timestamp() + interval '1 second' "  # noqa: S608
                    "WHERE id = :row_id"
                ),
                {"row_id": context.session.id},
            )
    if expiry == "grant":
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    "ALTER TABLE r7_owner_recovery_grants ENABLE TRIGGER "
                    "trg_r7_owner_grant_transition"
                )
            )

    baseline = await _authority_counts(r7_database)
    ready, release = asyncio.Event(), asyncio.Event()
    service = R7RecoveryService(
        _BarrierSessions(r7_database.sessions, ready, release),  # type: ignore[arg-type]
        storage,
        fixture.settings,
    )
    task = asyncio.create_task(
        service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    )
    await asyncio.wait_for(ready.wait(), timeout=10)
    async with r7_database.engine.connect() as connection:
        await connection.execute(text("SELECT pg_sleep(1.1)"))
    release.set()
    with pytest.raises((R7RecoveryError, DBAPIError)):
        await asyncio.wait_for(task, timeout=10)
    assert await _authority_counts(r7_database) == baseline


async def test_resume_revalidates_completed_unselected_subject_from_original_manifest(
    r7_database: Any,
) -> None:
    (
        first,
        second,
        storage,
        service,
        manifest,
        initial,
        initial_by_registration,
    ) = await _two_subject_operation(r7_database)
    worker = Worker(
        r7_database.sessions,
        first.settings,
        NullEmail(),
        storage,
        worker_id="r7g3-original-manifest-worker",
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        rows = tuple(
            await session.scalars(
                select(R7CleanupEvent).where(
                    R7CleanupEvent.id.in_([result.event_id for result in initial])
                )
            )
        )
    completed = next(row for row in rows if row.state in {"completed", "partial", "failed"})
    selected = next(row for row in rows if row.state == "planned")
    fixture_by_registration = {
        first.registration_id: first,
        second.registration_id: second,
    }
    unselected_fixture = fixture_by_registration[completed.candidate_registration_id]
    selected_fixture = fixture_by_registration[selected.candidate_registration_id]
    selected_initial = initial_by_registration[selected_fixture.registration_id]
    await service.cancel_authenticated(
        event_id=selected_initial.event_id,
        event_kind=selected_initial.event_kind,
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        idempotency_key=uuid4(),
        nonce=uuid4(),
    )
    assert await worker.run_once() is True

    async with r7_database.sessions.begin() as session:
        item = await session.get(
            CatalogueItem,
            unselected_fixture.item_id,
            with_for_update=True,
        )
        assert item is not None
        item.name = "Stale unselected original-manifest subject"

    baseline = await _authority_counts(r7_database)
    with pytest.raises(R7RecoveryError):
        await service.issue_owner_grant(
            manifest,
            authenticated_owner=await _owner_context(r7_database, first.owner_id),
            action="resume",
            nonce=uuid4(),
            prior_event_map={selected_fixture.registration_id: selected_initial.event_id},
        )
    assert await _authority_counts(r7_database) == baseline
    assert {result.event_id for result in initial}


async def _trigger_exists(connection: Any, *, table: str, trigger: str) -> bool:
    value = await connection.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE c.relname = :table AND t.tgname = :trigger AND NOT t.tgisinternal)"
        ),
        {"table": table, "trigger": trigger},
    )
    return bool(value)


async def _set_trigger(
    connection: Any,
    *,
    table: str,
    trigger: str,
    enabled: bool,
) -> None:
    if await _trigger_exists(connection, table=table, trigger=trigger):
        action = "ENABLE" if enabled else "DISABLE"
        await connection.execute(text(f"ALTER TABLE {table} {action} TRIGGER {trigger}"))  # noqa: S608


async def _set_trigger_committed(
    engine: Any,
    *,
    table: str,
    trigger: str,
    enabled: bool,
) -> None:
    async with engine.begin() as connection:
        await _set_trigger(
            connection,
            table=table,
            trigger=trigger,
            enabled=enabled,
        )


@pytest.mark.parametrize(
    "forgery",
    (
        "result_fingerprint",
        "authorization_id",
        "background_job_id",
        "background_job_kind",
        "background_payload",
        "extra_background",
    ),
)
async def test_deferred_result_set_rejects_complete_looking_forgery(
    r7_database: Any,
    forgery: str,
) -> None:
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    result = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions() as session:
        authorization = await session.get(R7CompensationAuthorization, result.authorization_id)
        assert authorization is not None
        grant_id = authorization.owner_grant_id

    disabled_triggers = [
        ("r7_owner_recovery_grants", "trg_r7_owner_grant_transition"),
    ]
    if forgery == "authorization_id":
        disabled_triggers.append(
            ("r7_compensation_authorizations", "trg_r7_comp_authorization_immutable")
        )
    elif forgery in {"background_job_id", "background_job_kind", "background_payload"}:
        disabled_triggers.append(("background_jobs", "trg_r7_background_authority_immutable"))
    for table, trigger in disabled_triggers:
        await _set_trigger_committed(
            r7_database.engine,
            table=table,
            trigger=trigger,
            enabled=False,
        )

    try:
        async with r7_database.engine.connect() as connection:
            transaction = await connection.begin()
            try:
                with pytest.raises(DBAPIError):
                    if forgery == "result_fingerprint":
                        await connection.execute(
                            text(
                                "UPDATE r7_owner_recovery_grants SET result_fingerprint = "
                                "digest('forged-r7g3-result', 'sha256') WHERE id = :row_id"
                            ),
                            {"row_id": grant_id},
                        )
                    elif forgery == "authorization_id":
                        await connection.execute(
                            text(
                                "UPDATE r7_compensation_authorizations SET id = :forged "
                                "WHERE id = :row_id"
                            ),
                            {"forged": uuid4(), "row_id": result.authorization_id},
                        )
                    elif forgery in {
                        "background_job_id",
                        "background_job_kind",
                        "background_payload",
                    }:
                        if forgery == "background_job_id":
                            await connection.execute(
                                text("UPDATE background_jobs SET id = :forged WHERE id = :row_id"),
                                {"forged": uuid4(), "row_id": result.background_job_id},
                            )
                        elif forgery == "background_job_kind":
                            await connection.execute(
                                text(
                                    "UPDATE background_jobs SET kind = 'send_email' "
                                    "WHERE id = :row_id"
                                ),
                                {"row_id": result.background_job_id},
                            )
                        else:
                            forged = encrypt_job_payload(
                                {
                                    "authorization_id": str(uuid4()),
                                    "event_id": str(uuid4()),
                                    "event_kind": "cleanup",
                                    "grant_id": str(uuid4()),
                                    "manifest_fingerprint": (b"x" * 32).hex(),
                                },
                                job_id=str(result.background_job_id),
                                settings=fixture.settings,
                            )
                            await connection.execute(
                                text(
                                    "UPDATE background_jobs SET payload_encrypted = :payload "
                                    "WHERE id = :row_id"
                                ),
                                {"payload": forged, "row_id": result.background_job_id},
                            )
                    else:
                        has_authority_payload = bool(
                            await connection.scalar(
                                text(
                                    "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
                                    "WHERE table_name = 'background_jobs' "
                                    "AND column_name = 'r7_authority_payload')"
                                )
                            )
                        )
                        extra_id = uuid4()
                        if has_authority_payload:
                            await connection.execute(
                                text(
                                    "INSERT INTO background_jobs (id, kind, payload_encrypted, "
                                    "r7_authority_payload, idempotency_key, status, attempts, "
                                    "max_attempts, run_after) VALUES (:id, 'r7_exact_cleanup', "
                                    "NULL, CAST(:authority_payload AS jsonb), :key, 'queued', "
                                    "0, 1, clock_timestamp())"
                                ),
                                {
                                    "id": extra_id,
                                    "key": f"r7g3-extra:{extra_id}",
                                    "authority_payload": (
                                        '{"version":1,"grant_id":"'
                                        + str(grant_id)
                                        + '","event_id":"'
                                        + str(uuid4())
                                        + '"}'
                                    ),
                                },
                            )
                        else:
                            payload = encrypt_job_payload(
                                {"grant_id": str(grant_id), "event_id": str(uuid4())},
                                job_id=str(extra_id),
                                settings=fixture.settings,
                            )
                            await connection.execute(
                                text(
                                    "INSERT INTO background_jobs (id, kind, payload_encrypted, "
                                    "idempotency_key, status, attempts, max_attempts, run_after) "
                                    "VALUES (:id, 'r7_exact_cleanup', :payload, :key, 'queued', "
                                    "0, 1, clock_timestamp())"
                                ),
                                {
                                    "id": extra_id,
                                    "payload": payload,
                                    "key": f"r7g3-extra:{extra_id}",
                                },
                            )

                    await connection.execute(
                        text(
                            "UPDATE r7_owner_recovery_grants SET result_fingerprint = "
                            "result_fingerprint WHERE id = :row_id"
                        ),
                        {"row_id": grant_id},
                    )
                    await connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            finally:
                await transaction.rollback()
    finally:
        for table, trigger in reversed(disabled_triggers):
            await _set_trigger_committed(
                r7_database.engine,
                table=table,
                trigger=trigger,
                enabled=True,
            )


class _VersionContractStorage(S3ObjectStorage):
    def __init__(self, *, status: str | None, current_versions: list[str]) -> None:
        self._bucket = "r7g3-version-contract-test"  # noqa: S105 - synthetic bucket
        self.status = status
        self.current_versions = list(current_versions)
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def _call(self, method: str, **kwargs: object) -> object:
        self.calls.append((method, kwargs))
        if method == "get_bucket_versioning":
            return {"Status": self.status} if self.status is not None else {}
        if method == "delete_object":
            version_id = str(kwargs.get("VersionId", ""))
            if version_id in self.current_versions:
                self.current_versions.remove(version_id)
            return {"VersionId": version_id}
        if method == "head_object":
            if not self.current_versions:
                raise StorageNotFound("object does not exist")
            return {"VersionId": self.current_versions[-1], "ETag": '"current"'}
        raise AssertionError(method)


@pytest.mark.parametrize("version_id", (None, "", "null", "NULL", " Null "))
async def test_missing_or_null_version_identifier_never_deletes(version_id: str | None) -> None:
    storage = _VersionContractStorage(status="Enabled", current_versions=["v1"])
    with pytest.raises(StorageAtomicDeleteUnsupported):
        await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id=version_id)
    assert storage.current_versions == ["v1"]
    assert all(method != "delete_object" for method, _ in storage.calls)


@pytest.mark.parametrize("status", (None, "Suspended", "Disabled"))
async def test_non_enabled_versioning_preserves_exact_object(status: str | None) -> None:
    storage = _VersionContractStorage(status=status, current_versions=["v1"])
    with pytest.raises(StorageAtomicDeleteUnsupported):
        await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v1")
    assert storage.current_versions == ["v1"]
    assert all(method != "delete_object" for method, _ in storage.calls)


async def test_enabled_exact_version_delete_requires_empty_exact_key_postcondition() -> None:
    storage = _VersionContractStorage(status="Enabled", current_versions=["older", "v2"])
    with pytest.raises(StorageVersionMismatch):
        await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v2")
    assert storage.current_versions == ["older"]
    assert [method for method, _ in storage.calls] == [
        "get_bucket_versioning",
        "delete_object",
        "head_object",
    ]


async def test_enabled_single_immutable_version_deletes_and_verifies_absence() -> None:
    storage = _VersionContractStorage(status="Enabled", current_versions=["v1"])
    await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v1")
    assert storage.current_versions == []
    assert [method for method, _ in storage.calls] == [
        "get_bucket_versioning",
        "delete_object",
        "head_object",
    ]
