"""R7G.3 RED regressions for commit authority, manifests and exact storage versions."""

from __future__ import annotations

import asyncio
import json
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
from tests.integration.test_r7g2_recovery import _two_subject_operation, _update_evidence_row
from tests.integration.test_r7g_recovery import _authorize, _fixture

from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    Session,
    User,
)
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7OwnerRecoveryGrant,
)
from scale_model_collection.r7_recovery import R7RecoveryError, R7RecoveryService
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
    print(f"R7G3_TRACE A_FIRST body-ready invalidity={invalidity}")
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
        print(f"R7G3_TRACE A_FIRST revocation-blocked invalidity={invalidity}")
    finally:
        release.set()
    result = await asyncio.wait_for(consume_task, timeout=10)
    print(f"R7G3_TRACE A_FIRST authority-committed invalidity={invalidity}")
    await asyncio.wait_for(revocation_task, timeout=10)
    print(f"R7G3_TRACE A_FIRST revocation-committed invalidity={invalidity}")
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
    print(f"R7G3_TRACE B_FIRST authority-change-committed invalidity={invalidity}")
    baseline = await _authority_counts(r7_database)
    with pytest.raises((R7RecoveryError, DBAPIError)):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    print(f"R7G3_TRACE B_FIRST consumption-rejected invalidity={invalidity}")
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
    baseline = await _authority_counts(r7_database)
    # Allow the real transaction to reach the barrier before expiry, even on a busy runner.
    # The barrier below still holds COMMIT until PostgreSQL observes the exact deadline.
    async with r7_database.engine.begin() as connection:
        if expiry == "grant":
            await connection.execute(
                text(
                    "ALTER TABLE r7_owner_recovery_grants DISABLE TRIGGER "
                    "trg_r7_owner_grant_transition"
                )
            )
            deadline = await connection.scalar(
                text(
                    "UPDATE r7_owner_recovery_grants SET expires_at = "
                    "clock_timestamp() + interval '6 seconds' WHERE id = :row_id "
                    "RETURNING expires_at"
                ),
                {"row_id": grant.grant_id},
            )
        else:
            column = "idle_expires_at" if expiry == "idle" else "absolute_expires_at"
            deadline = await connection.scalar(
                text(
                    f"UPDATE sessions SET {column} = clock_timestamp() + interval '6 seconds' "  # noqa: S608
                    f"WHERE id = :row_id RETURNING {column}"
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
    assert deadline is not None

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
    body_ready = asyncio.create_task(ready.wait())
    try:
        completed, _ = await asyncio.wait(
            {body_ready, task}, timeout=10, return_when=asyncio.FIRST_COMPLETED
        )
        if task in completed:
            await task  # Preserve any setup/validation failure instead of masking it as a timeout.
            pytest.fail("Authorization completed before the precommit barrier")
        assert body_ready in completed, "Authorization did not reach the precommit barrier"
        async with r7_database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT clock_timestamp()")) < deadline
            print(f"R7G3_TRACE EXPIRY body-ready expiry={expiry}")
            await connection.execute(
                text(
                    "SELECT pg_sleep(GREATEST("
                    "EXTRACT(EPOCH FROM (CAST(:deadline AS timestamptz) - clock_timestamp())), 0)"
                    " + 0.05)"
                ),
                {"deadline": deadline},
            )
            assert await connection.scalar(text("SELECT clock_timestamp()")) >= deadline
        release.set()
        with pytest.raises((R7RecoveryError, DBAPIError)):
            await asyncio.wait_for(task, timeout=10)
    finally:
        body_ready.cancel()
        task.cancel()
        await asyncio.gather(body_ready, task, return_exceptions=True)
    print(f"R7G3_TRACE EXPIRY commit-rejected expiry={expiry}")
    assert await _authority_counts(r7_database) == baseline


@pytest.mark.parametrize(
    "changed_fact",
    (
        "item_facts",
        "lineage",
        "media_ownership",
        "product_effect",
        "rights",
        "qa",
        "cleanup_state",
    ),
)
async def test_resume_revalidates_completed_unselected_subject_from_original_manifest(
    r7_database: Any,
    changed_fact: str,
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

    if changed_fact == "item_facts":
        async with r7_database.sessions.begin() as session:
            item = await session.get(
                CatalogueItem,
                unselected_fixture.item_id,
                with_for_update=True,
            )
            assert item is not None
            item.name = "Stale unselected original-manifest subject"
    elif changed_fact == "lineage":
        await _update_evidence_row(
            r7_database,
            table="r7_subject_identity_versions",
            statement=(
                "UPDATE r7_subject_identity_versions SET normalized_identity = "
                "normalized_identity || ' stale' WHERE id = :row_id"
            ),
            parameters={"row_id": unselected_fixture.subject_id},
        )
    elif changed_fact == "media_ownership":
        await _update_evidence_row(
            r7_database,
            table="catalogue_media",
            statement=(
                "UPDATE catalogue_media SET original_storage_key = original_storage_key || "
                "'-stale' WHERE id = :row_id"
            ),
            parameters={"row_id": unselected_fixture.media_id},
        )
    elif changed_fact == "product_effect":
        async with r7_database.sessions.begin() as session:
            media = await session.get(CatalogueMedia, unselected_fixture.media_id)
            assert media is not None and media.content_sha256 is not None
            session.add(
                CatalogueItemMediaSelection(
                    catalogue_item_id=unselected_fixture.item_id,
                    catalogue_media_id=unselected_fixture.media_id,
                    content_sha256=media.content_sha256,
                    selection_fingerprint=b"g" * 32,
                    source="factory",
                    selected_by_user_id=first.owner_id,
                )
            )
    elif changed_fact == "rights":
        await _update_evidence_row(
            r7_database,
            table="r7_rights_dispositions",
            statement=(
                "UPDATE r7_rights_dispositions SET disposition = 'forbidden' WHERE id = ("
                "SELECT rights_disposition_id FROM r7_generation_packet_references "
                "WHERE packet_id = :packet_id ORDER BY ordinal LIMIT 1)"
            ),
            parameters={"packet_id": unselected_fixture.packet_id},
        )
    elif changed_fact == "qa":
        await _update_evidence_row(
            r7_database,
            table="r7_technical_qa_results",
            statement="UPDATE r7_technical_qa_results SET outcome = 'fail' WHERE id = :row_id",
            parameters={"row_id": unselected_fixture.technical_id},
        )
    else:
        await _update_evidence_row(
            r7_database,
            table="catalogue_media",
            statement="UPDATE catalogue_media SET objects_deleted_at = NULL WHERE id = :row_id",
            parameters={"row_id": unselected_fixture.media_id},
        )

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


async def _reseal_result_contract(connection: Any, *, grant_id: Any) -> None:
    """Recompute every public seal so deferred linkage, not a stale hash, rejects forgery."""

    await connection.execute(
        text(
            "UPDATE r7_owner_recovery_grants SET result_reference = "
            "r7_owner_grant_result_reference(id, result_identity_map) WHERE id = :row_id"
        ),
        {"row_id": grant_id},
    )
    await connection.execute(
        text(
            "UPDATE r7_owner_recovery_grants SET result_fingerprint = "
            "r7_owner_grant_result_fingerprint(id, result_identity_map), "
            "grant_fingerprint = r7_owner_grant_fingerprint("
            "owner_user_id, action, manifest_fingerprint, graph_fingerprint, "
            "nonce_fingerprint, authorization_reference, prior_event_map, "
            "expected_event_map, target_manifest_map, result_identity_map, "
            "result_reference, subject_count, extended_batch_authorized) "
            "WHERE id = :row_id"
        ),
        {"row_id": grant_id},
    )


@pytest.mark.parametrize(
    "forgery",
    (
        "result_fingerprint",
        "authorization_id",
        "event_identifier",
        "action_map",
        "registration_map",
        "background_job_id",
        "background_job_kind",
        "payload_authorization",
        "payload_grant",
        "payload_manifest",
        "payload_registration",
        "payload_result_reference",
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
    elif forgery in {
        "background_job_id",
        "background_job_kind",
        "payload_authorization",
        "payload_grant",
        "payload_manifest",
        "payload_registration",
        "payload_result_reference",
    }:
        disabled_triggers.append(("background_jobs", "trg_r7_background_authority_immutable"))
    if forgery.startswith("payload_") or forgery == "background_job_id":
        disabled_triggers.append(
            ("r7_compensation_authorizations", "trg_r7_comp_authorization_immutable")
        )
    if forgery == "extra_background":
        disabled_triggers.append(("background_jobs", "trg_r7_background_authority_insert"))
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
                    elif forgery in {"event_identifier", "action_map", "registration_map"}:
                        result_map = await connection.scalar(
                            text(
                                "SELECT result_identity_map FROM r7_owner_recovery_grants "
                                "WHERE id = :row_id"
                            ),
                            {"row_id": grant_id},
                        )
                        assert isinstance(result_map, dict) and len(result_map) == 1
                        registration_id, result_entry = next(iter(result_map.items()))
                        assert isinstance(result_entry, dict)
                        if forgery == "event_identifier":
                            result_entry["event_id"] = str(uuid4())
                        elif forgery == "action_map":
                            await connection.execute(
                                text(
                                    "UPDATE r7_owner_recovery_grants SET action = 'resume' "
                                    "WHERE id = :row_id"
                                ),
                                {"row_id": grant_id},
                            )
                        else:
                            result_map = {str(uuid4()): result_entry}
                        if forgery != "action_map":
                            await connection.execute(
                                text(
                                    "UPDATE r7_owner_recovery_grants SET result_identity_map = "
                                    "CAST(:result_map AS jsonb) WHERE id = :row_id"
                                ),
                                {
                                    "result_map": json.dumps(result_map),
                                    "row_id": grant_id,
                                },
                            )
                        await _reseal_result_contract(connection, grant_id=grant_id)
                    elif forgery in {
                        "background_job_id",
                        "background_job_kind",
                        "payload_authorization",
                        "payload_grant",
                        "payload_manifest",
                        "payload_registration",
                        "payload_result_reference",
                    }:
                        if forgery == "background_job_id":
                            await connection.execute(
                                text("UPDATE background_jobs SET id = :forged WHERE id = :row_id"),
                                {"forged": uuid4(), "row_id": result.background_job_id},
                            )
                        elif forgery == "background_job_kind":
                            await connection.execute(
                                text(
                                    "UPDATE background_jobs SET kind = 'r7_exact_rollback' "
                                    "WHERE id = :row_id"
                                ),
                                {"row_id": result.background_job_id},
                            )
                        else:
                            authority_payload = await connection.scalar(
                                text(
                                    "SELECT r7_authority_payload FROM background_jobs "
                                    "WHERE id = :row_id"
                                ),
                                {"row_id": result.background_job_id},
                            )
                            assert isinstance(authority_payload, dict)
                            field = forgery.removeprefix("payload_")
                            if field == "manifest":
                                field = "manifest_fingerprint"
                                authority_payload[field] = (b"m" * 32).hex()
                            elif field == "registration":
                                field = "registration_id"
                                authority_payload[field] = str(uuid4())
                            elif field == "result_reference":
                                authority_payload[field] = (b"r" * 32).hex()
                            else:
                                field = f"{field}_id"
                                authority_payload[field] = str(uuid4())
                            await connection.execute(
                                text(
                                    "UPDATE background_jobs SET r7_authority_payload = "
                                    "CAST(:payload AS jsonb) "
                                    "WHERE id = :row_id"
                                ),
                                {
                                    "payload": json.dumps(authority_payload),
                                    "row_id": result.background_job_id,
                                },
                            )
                            payload_fingerprint = await connection.scalar(
                                text(
                                    "SELECT r7_background_authority_payload_fingerprint("
                                    "CAST(:payload AS jsonb))"
                                ),
                                {"payload": json.dumps(authority_payload)},
                            )
                            await connection.execute(
                                text(
                                    "UPDATE r7_compensation_authorizations SET "
                                    "background_payload_fingerprint = :fingerprint "
                                    "WHERE id = :row_id"
                                ),
                                {
                                    "fingerprint": payload_fingerprint,
                                    "row_id": result.authorization_id,
                                },
                            )
                            await connection.execute(
                                text(
                                    "UPDATE r7_owner_recovery_grants SET result_identity_map = "
                                    "jsonb_set(result_identity_map, "
                                    "ARRAY[(SELECT key FROM jsonb_each(result_identity_map) "
                                    "LIMIT 1), 'background_payload_fingerprint'], "
                                    "to_jsonb(encode(:fingerprint, 'hex'))) WHERE id = :row_id"
                                ),
                                {"fingerprint": payload_fingerprint, "row_id": grant_id},
                            )
                            await _reseal_result_contract(connection, grant_id=grant_id)
                    else:
                        authority_payload = await connection.scalar(
                            text(
                                "SELECT r7_authority_payload FROM background_jobs "
                                "WHERE id = :row_id"
                            ),
                            {"row_id": result.background_job_id},
                        )
                        assert isinstance(authority_payload, dict)
                        extra_id = uuid4()
                        authority_payload["background_job_id"] = str(extra_id)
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
                                "authority_payload": json.dumps(authority_payload),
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


async def test_enabled_delete_rejects_newer_version_already_at_exact_key() -> None:
    storage = _VersionContractStorage(status="Enabled", current_versions=["v1", "newer"])
    with pytest.raises(StorageVersionMismatch):
        await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v1")
    assert storage.current_versions == ["newer"]


async def test_enabled_delete_rejects_concurrent_replacement_at_exact_key() -> None:
    class ConcurrentReplacementStorage(_VersionContractStorage):
        async def _call(self, method: str, **kwargs: object) -> object:
            response = await super()._call(method, **kwargs)
            if method == "delete_object":
                self.current_versions.append("concurrent-replacement")
            return response

    storage = ConcurrentReplacementStorage(status="Enabled", current_versions=["v1"])
    with pytest.raises(StorageVersionMismatch):
        await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v1")
    assert storage.current_versions == ["concurrent-replacement"]


async def test_enabled_single_immutable_version_deletes_and_verifies_absence() -> None:
    storage = _VersionContractStorage(status="Enabled", current_versions=["v1"])
    await storage.delete_if_version(key="exact.webp", etag='"etag"', version_id="v1")
    assert storage.current_versions == []
    assert [method for method, _ in storage.calls] == [
        "get_bucket_versioning",
        "delete_object",
        "head_object",
    ]
