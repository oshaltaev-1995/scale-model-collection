"""R7G.1 RED coverage for authority, batch recovery and effect fencing."""

from __future__ import annotations

import asyncio
import hashlib
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError
from tests.destructive_safety import isolated_database_url
from tests.integration.test_p2_3a_migration import _alembic
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7f_review import (
    _authenticated_client,
    _processed_candidate,
    _role_user,
)
from tests.integration.test_r7g_recovery import (
    ObservedMemoryStorage,
    _fixture,
    _make_due,
    _manifest,
    _reject_and_finish_parent,
)

from scale_model_collection import storage as storage_module
from scale_model_collection.auth import AuthenticatedContext
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    JobStatus,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7CompensationTarget,
    R7OperationActor,
    R7RollbackEvent,
)
from scale_model_collection.r7_recovery import (
    R7RecoveryError,
    R7RecoveryService,
    r7_schema_rollback_preflight,
)
from scale_model_collection.r7_recovery_cli import build_parser
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration
ORIGIN = "http://testserver"
StorageVersionMismatch = getattr(storage_module, "StorageVersionMismatch", RuntimeError)


@dataclass(frozen=True)
class VersionedObject:
    body: bytes
    etag: str
    version_id: str | None


async def _owner_context(database, owner_id):  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        stored_session = await session.scalar(
            select(Session)
            .where(Session.user_id == owner_id, Session.revoked_at.is_(None))
            .order_by(Session.created_at.desc())
        )
        assert owner is not None and stored_session is not None
        return AuthenticatedContext(owner, stored_session, "test-session-token")


async def _authorize(
    database,
    service: R7RecoveryService,
    manifest: dict[str, object],
    owner_id,
    *,
    action: str = "execute",
    prior_event_map=None,
    nonce: UUID | None = None,
    extended_batch_authorized: bool = False,
):  # type: ignore[no-untyped-def]
    nonce = nonce or uuid4()
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=await _owner_context(database, owner_id),
        action=action,
        nonce=nonce,
        prior_event_map=prior_event_map,
        extended_batch_authorized=extended_batch_authorized,
    )
    return await service.authorize(
        manifest,
        owner_user_id=owner_id,
        authorization_kind=action,
        owner_grant_id=grant.grant_id,
        nonce=nonce,
    )


def test_operator_cli_has_no_owner_impersonation_authorize_command() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(
            [
                "authorize",
                "--manifest",
                "synthetic.json",
                "--owner-user-id",
                str(uuid4()),
                "--apply",
                "--confirm",
                "AUTHORIZE EXACT R7 RECOVERY",
            ]
        )


async def test_operator_uuid_is_not_owner_authenticated_consent(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)

    with pytest.raises(R7RecoveryError, match="owner_authenticated_grant_required"):
        await service.authorize(manifest, owner_user_id=fixture.owner_id)

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7OperationActor)) > 0
        assert (
            await session.scalar(select(func.count()).select_from(R7CompensationAuthorization)) == 0
        )


async def _authority_counts(database) -> tuple[int, int, int, int, int]:  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        grant_table = await session.scalar(
            text("SELECT to_regclass('public.r7_owner_recovery_grants')")
        )
        grant_count = (
            int(await session.scalar(text("SELECT count(*) FROM r7_owner_recovery_grants")) or 0)
            if grant_table is not None
            else 0
        )
        return (
            grant_count,
            int(
                await session.scalar(select(func.count()).select_from(R7CompensationAuthorization))
                or 0
            ),
            int(await session.scalar(select(func.count()).select_from(R7CleanupEvent)) or 0),
            int(await session.scalar(select(func.count()).select_from(R7RollbackEvent)) or 0),
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.kind.in_(("r7_exact_cleanup", "r7_exact_rollback")))
                )
                or 0
            ),
        )


async def test_owner_grant_api_enforces_role_scope_and_exact_replay(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    ordinary_id = await _role_user(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    wrong_owner_id = await _role_user(r7_database, owner=True)
    app = create_app(settings=fixture.settings, database=r7_database, storage=storage)
    nonce = uuid4()
    payload = {
        "manifest": manifest,
        "action": "execute",
        "nonce": str(nonce),
        "prior_event_map": {},
        "confirm_extended_batch": False,
    }
    baseline = await _authority_counts(r7_database)
    async with AsyncExitStack() as stack:
        guest = await stack.enter_async_context(
            AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
        )
        ordinary, ordinary_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=ordinary_id,
        )
        reviewer, reviewer_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=reviewer_id,
        )
        wrong_owner, wrong_owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=wrong_owner_id,
        )
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )

        path = "/api/v1/catalogue/review/r7-recovery/grants"
        assert (await guest.post(path, json=payload)).status_code == 401
        assert (
            await ordinary.post(path, headers=ordinary_headers, json=payload)
        ).status_code == 403
        assert (
            await reviewer.post(path, headers=reviewer_headers, json=payload)
        ).status_code == 403
        assert (
            await wrong_owner.post(path, headers=wrong_owner_headers, json=payload)
        ).status_code == 403
        assert await _authority_counts(r7_database) == baseline

        issued = await owner.post(path, headers=owner_headers, json=payload)
        assert issued.status_code == 200, issued.text
        replay = await owner.post(path, headers=owner_headers, json=payload)
        assert replay.status_code == 200, replay.text
        assert replay.json()["grant_id"] == issued.json()["grant_id"]
        assert replay.json()["replayed"] is True

        changed_subject = dict(manifest["subjects"][0])  # type: ignore[index]
        changed_subject["expected_qa_fingerprint"] = "ab" * 32
        changed = await owner.post(
            path,
            headers=owner_headers,
            json={**payload, "manifest": {**manifest, "subjects": [changed_subject]}},
        )
        assert changed.status_code in {409, 422}

    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    grant_id = UUID(issued.json()["grant_id"])
    with pytest.raises(R7RecoveryError, match="owner_grant_stale"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=grant_id,
            nonce=uuid4(),
        )
    first = await service.authorize(
        manifest,
        owner_user_id=fixture.owner_id,
        authorization_kind="execute",
        owner_grant_id=grant_id,
        nonce=nonce,
    )
    replayed = await service.authorize(
        manifest,
        owner_user_id=fixture.owner_id,
        authorization_kind="execute",
        owner_grant_id=grant_id,
        nonce=nonce,
    )
    assert replayed[0].event_id == first[0].event_id
    assert replayed[0].authorization_id == first[0].authorization_id
    assert replayed[0].background_job_id == first[0].background_job_id
    assert replayed[0].replayed is True
    assert await _authority_counts(r7_database) == (1, 1, 1, 0, 1)


@pytest.mark.parametrize("invalid_owner", ["role", "inactive", "deleted", "revoked_session"])
async def test_owner_grant_revalidates_current_owner_and_session(
    r7_database,
    invalid_owner: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    async with r7_database.sessions.begin() as session:
        owner = await session.get(User, fixture.owner_id, with_for_update=True)
        stored_session = await session.get(Session, context.session.id, with_for_update=True)
        assert owner is not None and stored_session is not None
        if invalid_owner == "role":
            owner.is_owner_admin = False
        elif invalid_owner == "inactive":
            owner.status = UserStatus.DISABLED
        elif invalid_owner == "deleted":
            owner.deleted_at = utcnow()
        else:
            stored_session.revoked_at = utcnow()

    baseline = await _authority_counts(r7_database)
    with pytest.raises(R7RecoveryError, match="owner_authenticated_grant_required"):
        await service.issue_owner_grant(
            manifest,
            authenticated_owner=context,
            action="execute",
            nonce=uuid4(),
        )
    assert await _authority_counts(r7_database) == baseline
    assert storage.mutations == []


async def test_issued_grant_expires_and_revocation_blocks_consumption(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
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
    from scale_model_collection import r7_recovery as recovery_module

    real_now = utcnow()
    monkeypatch.setattr(recovery_module, "utcnow", lambda: real_now + timedelta(minutes=11))
    with pytest.raises(R7RecoveryError, match="owner_grant_stale"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    assert await _authority_counts(r7_database) == (1, 0, 0, 0, 0)

    monkeypatch.setattr(recovery_module, "utcnow", utcnow)
    async with r7_database.sessions.begin() as session:
        stored_session = await session.get(Session, context.session.id, with_for_update=True)
        assert stored_session is not None
        stored_session.revoked_at = utcnow()
    with pytest.raises(R7RecoveryError, match="owner_grant_stale"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=grant.grant_id,
            nonce=nonce,
        )
    assert await _authority_counts(r7_database) == (1, 0, 0, 0, 0)


async def test_eleven_subjects_require_exact_extended_batch_grant(r7_database) -> None:  # type: ignore[no-untyped-def]
    storage = ObservedMemoryStorage()
    subjects: list[object] = []
    first = await _processed_candidate(r7_database, storage=storage)
    await _reject_and_finish_parent(r7_database, first)
    first_manifest = await _manifest(r7_database, first)
    subjects.append(first_manifest["subjects"][0])  # type: ignore[index]
    for _index in range(10):
        fixture = await _processed_candidate(
            r7_database,
            storage=storage,
            settings=first.settings,
            owner_id=first.owner_id,
        )
        await _reject_and_finish_parent(r7_database, fixture)
        item_manifest = await _manifest(r7_database, fixture)
        subjects.append(item_manifest["subjects"][0])  # type: ignore[index]
    manifest = {
        **first_manifest,
        "idempotency_key": str(uuid4()),
        "extended_batch_authorization_reference": "owner-r7g1-extended-batch-v1",
        "subjects": subjects,
    }
    service = R7RecoveryService(r7_database.sessions, storage, first.settings)
    context = await _owner_context(r7_database, first.owner_id)
    nonce = uuid4()
    with pytest.raises(R7RecoveryError, match="extended_batch_authorization_required"):
        await service.issue_owner_grant(
            manifest,
            authenticated_owner=context,
            action="execute",
            nonce=nonce,
            extended_batch_authorized=False,
        )
    assert await _authority_counts(r7_database) == (0, 0, 0, 0, 0)

    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=nonce,
        extended_batch_authorized=True,
    )
    assert grant.subject_count == 11
    authorized = await service.authorize(
        manifest,
        owner_user_id=first.owner_id,
        authorization_kind="execute",
        owner_grant_id=grant.grant_id,
        nonce=nonce,
    )
    assert len(authorized) == 11
    assert len({row.event_id for row in authorized}) == 11
    assert await _authority_counts(r7_database) == (1, 11, 11, 0, 11)


async def test_multi_subject_resume_is_scoped_to_each_exact_prior(r7_database) -> None:  # type: ignore[no-untyped-def]
    storage = ObservedMemoryStorage()
    first = await _processed_candidate(r7_database, storage=storage)
    await _reject_and_finish_parent(r7_database, first)
    second = await _processed_candidate(
        r7_database,
        storage=storage,
        settings=first.settings,
        owner_id=first.owner_id,
    )
    await _reject_and_finish_parent(r7_database, second)
    first_manifest = await _manifest(r7_database, first)
    second_manifest = await _manifest(r7_database, second)
    manifest = {
        **first_manifest,
        "idempotency_key": str(uuid4()),
        "subjects": [first_manifest["subjects"][0], second_manifest["subjects"][0]],  # type: ignore[index]
    }
    service = R7RecoveryService(r7_database.sessions, storage, first.settings)
    initial = await _authorize(r7_database, service, manifest, first.owner_id)
    assert len(initial) == 2
    prior_event_map = {}
    async with r7_database.sessions() as session:
        for result in initial:
            model = R7CleanupEvent if result.event_kind == "cleanup" else R7RollbackEvent
            stored_event = await session.get(model, result.event_id)
            assert stored_event is not None
            prior_event_map[stored_event.candidate_registration_id] = stored_event.id
    cancelled_event_id = prior_event_map[first.registration_id]
    completed_event_id = prior_event_map[second.registration_id]
    cancellation_key = uuid4()
    await service.cancel_authenticated(
        event_id=cancelled_event_id,
        event_kind="cleanup",
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        idempotency_key=cancellation_key,
        nonce=cancellation_key,
    )
    pending_plan = await service.dry_run(manifest)
    assert pending_plan.would_resume == 2
    assert pending_plan.would_create == pending_plan.would_block == pending_plan.would_clean == 0
    worker = Worker(
        r7_database.sessions,
        first.settings,
        NullEmail(),
        storage,
        worker_id="r7g1-batch-red-worker",
    )
    assert await worker.run_once() is True
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        cancelled = await session.get(R7CleanupEvent, cancelled_event_id)
        completed = await session.get(R7CleanupEvent, completed_event_id)
        assert cancelled is not None and cancelled.state == "cancelled"
        assert completed is not None and completed.state == "completed"
    terminal_plan = await service.dry_run(manifest)
    assert terminal_plan.would_clean == 2

    with pytest.raises(R7RecoveryError, match="recovery_attempts_exhausted"):
        await _authorize(
            r7_database,
            service,
            {
                **manifest,
                "idempotency_key": str(uuid4()),
                "subjects": [
                    next(
                        subject
                        for subject in manifest["subjects"]  # type: ignore[union-attr]
                        if UUID(str(subject["candidate_registration_id"])) == first.registration_id
                    )
                ],
            },
            first.owner_id,
            action="extended_attempt",
            prior_event_map={first.registration_id: cancelled_event_id},
        )

    subjects_by_registration = {
        UUID(str(subject["candidate_registration_id"])): subject
        for subject in manifest["subjects"]  # type: ignore[union-attr]
    }
    resumed_manifest = {
        **manifest,
        "idempotency_key": str(uuid4()),
        "subjects": [subjects_by_registration[first.registration_id]],
    }
    resume_nonce = uuid4()
    resumed = await _authorize(
        r7_database,
        service,
        resumed_manifest,
        first.owner_id,
        action="resume",
        prior_event_map={first.registration_id: cancelled_event_id},
        nonce=resume_nonce,
    )
    assert len(resumed) == 1
    assert resumed[0].event_id not in {row.event_id for row in initial}
    replayed = await _authorize(
        r7_database,
        service,
        resumed_manifest,
        first.owner_id,
        action="resume",
        prior_event_map={first.registration_id: cancelled_event_id},
        nonce=resume_nonce,
    )
    assert replayed[0].event_id == resumed[0].event_id
    assert replayed[0].replayed is True

    with pytest.raises(R7RecoveryError, match="resume_authorization_invalid"):
        await _authorize(
            r7_database,
            service,
            {**resumed_manifest, "idempotency_key": str(uuid4())},
            first.owner_id,
            action="resume",
            prior_event_map={first.registration_id: completed_event_id},
        )
    conflicting_manifest = {**resumed_manifest, "idempotency_key": str(uuid4())}
    conflict_nonce = uuid4()
    grant = await service.issue_owner_grant(
        conflicting_manifest,
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        action="resume",
        nonce=conflict_nonce,
        prior_event_map={first.registration_id: cancelled_event_id},
    )
    with pytest.raises(R7RecoveryError, match="resume_authorization_conflict"):
        await service.authorize(
            conflicting_manifest,
            owner_user_id=first.owner_id,
            authorization_kind="resume",
            owner_grant_id=grant.grant_id,
            nonce=conflict_nonce,
        )


async def test_cancellation_replay_creates_no_extra_actor_or_row(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    key = uuid4()
    nonce = uuid4()
    context = await _owner_context(r7_database, fixture.owner_id)
    first = await service.cancel_authenticated(
        event_id=event.event_id,
        event_kind=event.event_kind,
        authenticated_owner=context,
        idempotency_key=key,
        nonce=nonce,
    )
    async with r7_database.sessions() as session:
        actor_count = int(
            await session.scalar(select(func.count()).select_from(R7OperationActor)) or 0
        )
        authorization_count = int(
            await session.scalar(select(func.count()).select_from(R7CompensationAuthorization)) or 0
        )

    replay = await service.cancel_authenticated(
        event_id=event.event_id,
        event_kind=event.event_kind,
        authenticated_owner=context,
        idempotency_key=key,
        nonce=nonce,
    )
    assert replay == first
    async with r7_database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(R7OperationActor)) == actor_count
        )
        assert (
            await session.scalar(select(func.count()).select_from(R7CompensationAuthorization))
            == authorization_count
        )
    with pytest.raises(R7RecoveryError, match="cancellation_replay_conflict"):
        await service.cancel_authenticated(
            event_id=event.event_id,
            event_kind=event.event_kind,
            authenticated_owner=context,
            idempotency_key=key,
            nonce=uuid4(),
        )

    before = dict(storage.objects)
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g1-cancel-replay-worker",
    )
    assert await worker.run_once() is True
    assert storage.objects == before
    terminal_replay = await service.cancel_authenticated(
        event_id=event.event_id,
        event_kind=event.event_kind,
        authenticated_owner=context,
        idempotency_key=key,
        nonce=nonce,
    )
    assert terminal_replay == first
    with pytest.raises(R7RecoveryError, match="cancellation_replay_conflict"):
        await service.cancel_authenticated(
            event_id=event.event_id,
            event_kind=event.event_kind,
            authenticated_owner=context,
            idempotency_key=uuid4(),
            nonce=uuid4(),
        )


async def test_expired_lease_cannot_reach_storage_effect(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    lease_token = uuid4()
    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == event.background_job_id)
            .values(
                status=JobStatus.RUNNING,
                lease_owner="expired-r7g1-worker",
                lease_token=lease_token,
                lease_expires_at=utcnow() - timedelta(seconds=1),
            )
        )
    storage.clear_observations()

    with pytest.raises(R7RecoveryError, match="recovery_lease_lost"):
        await service.execute(
            background_job_id=event.background_job_id,
            event_id=event.event_id,
            event_kind=event.event_kind,
            authorization_id=event.authorization_id,
            expected_manifest_fingerprint=bytes.fromhex(
                (await service.dry_run(manifest)).manifest_fingerprint
            ),
            worker_id="expired-r7g1-worker",
            lease_token=lease_token,
        )
    assert storage.mutations == []


async def test_reclaimed_lease_rejects_old_owner_and_token(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    expected_manifest = bytes.fromhex((await service.dry_run(manifest)).manifest_fingerprint)
    old_token = uuid4()
    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == event.background_job_id)
            .values(
                status=JobStatus.RUNNING,
                lease_owner="reclaimed-r7g1-worker",
                lease_token=uuid4(),
                lease_expires_at=utcnow() + timedelta(minutes=1),
            )
        )
    storage.clear_observations()
    with pytest.raises(R7RecoveryError, match="recovery_lease_lost"):
        await service.execute(
            background_job_id=event.background_job_id,
            event_id=event.event_id,
            event_kind=event.event_kind,
            authorization_id=event.authorization_id,
            expected_manifest_fingerprint=expected_manifest,
            worker_id="old-r7g1-worker",
            lease_token=old_token,
        )
    assert storage.reads == []
    assert storage.mutations == []


async def test_lease_expiring_during_versioned_read_prevents_delete(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    clock = {"now": utcnow()}

    class LeaseExpiringStorage(ObservedMemoryStorage):
        async def get_versioned(self, *, key: str) -> VersionedObject:
            body = await self.get(key=key)
            clock["now"] = clock["now"] + timedelta(minutes=2)
            return VersionedObject(
                body=body,
                etag=hashlib.sha256(body).hexdigest(),
                version_id=None,
            )

        async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
            del etag, version_id
            await self.delete(key=key)

    storage = LeaseExpiringStorage()
    fixture = await _processed_candidate(r7_database, storage=storage)
    await _reject_and_finish_parent(r7_database, fixture)
    manifest = await _manifest(r7_database, fixture)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    lease_token = uuid4()
    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == event.background_job_id)
            .values(
                status=JobStatus.RUNNING,
                lease_owner="renewal-loss-r7g1-worker",
                lease_token=lease_token,
                lease_expires_at=clock["now"] + timedelta(minutes=1),
            )
        )
    from scale_model_collection import r7_recovery as recovery_module

    monkeypatch.setattr(recovery_module, "utcnow", lambda: clock["now"])
    before = dict(storage.objects)
    storage.clear_observations()
    with pytest.raises(R7RecoveryError, match="recovery_lease_lost"):
        await service.execute(
            background_job_id=event.background_job_id,
            event_id=event.event_id,
            event_kind=event.event_kind,
            authorization_id=event.authorization_id,
            expected_manifest_fingerprint=bytes.fromhex(
                (await service.dry_run(manifest)).manifest_fingerprint
            ),
            worker_id="renewal-loss-r7g1-worker",
            lease_token=lease_token,
        )
    assert storage.objects == before
    assert not any(operation == "delete" for operation, _key in storage.mutations)


async def test_object_changed_after_inspection_is_retained_by_version_fence(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    class ChangingStorage(ObservedMemoryStorage):
        changed_key: str | None = None

        async def get_versioned(self, *, key: str) -> VersionedObject:
            body = await self.get(key=key)
            etag = hashlib.sha256(body).hexdigest()
            if self.changed_key is None:
                self.changed_key = key
                self.objects[key] = b"changed-after-inspection"
            return VersionedObject(body=body, etag=etag, version_id=None)

        async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
            del version_id
            current = self.objects.get(key)
            if current is None or hashlib.sha256(current).hexdigest() != etag:
                raise StorageVersionMismatch("synthetic version mismatch")
            await self.delete(key=key)

    storage = ChangingStorage()
    fixture = await _processed_candidate(r7_database, storage=storage)
    await _reject_and_finish_parent(r7_database, fixture)
    manifest = await _manifest(r7_database, fixture)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    storage.clear_observations()
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g1-version-fence-worker",
    )
    assert await worker.run_once() is True
    assert storage.changed_key is not None
    assert storage.objects[storage.changed_key] == b"changed-after-inspection"
    async with r7_database.sessions() as session:
        stored_event = await session.get(R7CleanupEvent, event.event_id)
        outcomes = tuple(
            await session.scalars(
                select(R7CompensationTarget.outcome_code)
                .where(R7CompensationTarget.cleanup_event_id == event.event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert stored_event is not None and stored_event.state == "partial"
        assert "object_version_changed" in outcomes


async def test_cancellation_after_effect_linearization_records_deleted_target(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    read_started = asyncio.Event()
    allow_delete = asyncio.Event()

    class BarrierStorage(ObservedMemoryStorage):
        async def get_versioned(self, *, key: str) -> VersionedObject:
            body = await self.get(key=key)
            if not read_started.is_set():
                read_started.set()
                await allow_delete.wait()
            return VersionedObject(
                body=body,
                etag=hashlib.sha256(body).hexdigest(),
                version_id=None,
            )

        async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
            del etag, version_id
            await self.delete(key=key)

    storage = BarrierStorage()
    fixture = await _processed_candidate(r7_database, storage=storage)
    await _reject_and_finish_parent(r7_database, fixture)
    manifest = await _manifest(r7_database, fixture)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    lease_token = uuid4()
    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == event.background_job_id)
            .values(
                status=JobStatus.RUNNING,
                lease_owner="r7g1-linearization-worker",
                lease_token=lease_token,
                lease_expires_at=utcnow() + timedelta(minutes=2),
            )
        )
    execute_task = asyncio.create_task(
        service.execute(
            background_job_id=event.background_job_id,
            event_id=event.event_id,
            event_kind=event.event_kind,
            authorization_id=event.authorization_id,
            expected_manifest_fingerprint=bytes.fromhex(
                (await service.dry_run(manifest)).manifest_fingerprint
            ),
            worker_id="r7g1-linearization-worker",
            lease_token=lease_token,
        )
    )
    await read_started.wait()
    cancellation_started = asyncio.Event()
    cancel_key = uuid4()
    owner_context = await _owner_context(r7_database, fixture.owner_id)

    async def cancel() -> UUID:
        cancellation_started.set()
        return await service.cancel_authenticated(
            event_id=event.event_id,
            event_kind=event.event_kind,
            authenticated_owner=owner_context,
            idempotency_key=cancel_key,
            nonce=cancel_key,
        )

    cancellation_task = asyncio.create_task(cancel())
    await cancellation_started.wait()
    await asyncio.sleep(0)
    assert not cancellation_task.done()
    allow_delete.set()
    await cancellation_task
    result = await execute_task
    assert result.state == "cancelled"
    async with r7_database.sessions() as session:
        targets = tuple(
            await session.scalars(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.cleanup_event_id == event.event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        stored_event = await session.get(R7CleanupEvent, event.event_id)
        assert stored_event is not None and stored_event.state == "cancelled"
        assert targets[0].state == "deleted"
        assert targets[0].deleted_at is not None
        assert all(target.state in {"deleted", "cancelled"} for target in targets)


async def test_authorized_target_set_rejects_late_direct_sql_insert(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]

    with pytest.raises(DBAPIError):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO r7_compensation_targets (
                        cleanup_event_id, rollback_event_id, job_id,
                        candidate_registration_id, catalogue_media_id, ordinal, target_kind,
                        protected_object_reference, expected_checksum, expected_byte_size,
                        expected_media_type, processor_compatibility_fingerprint,
                        ownership_fingerprint, intended_action, target_fingerprint, state,
                        outcome_code, observed_fingerprint, attempt_count, last_attempt_at,
                        last_transition_actor_id, last_audit_correlation_id,
                        last_transition_at, deleted_at, id, schema_version,
                        created_by_actor_id, audit_correlation_id
                    )
                    SELECT cleanup_event_id, rollback_event_id, job_id,
                           candidate_registration_id, catalogue_media_id, 99, target_kind,
                           protected_object_reference || '-forged', expected_checksum,
                           expected_byte_size, expected_media_type,
                           processor_compatibility_fingerprint, :forged, intended_action,
                           :forged, state, outcome_code, observed_fingerprint, attempt_count,
                           last_attempt_at, last_transition_actor_id,
                           last_audit_correlation_id, last_transition_at, deleted_at,
                           :new_id, schema_version, created_by_actor_id, audit_correlation_id
                      FROM r7_compensation_targets
                     WHERE cleanup_event_id = :event_id
                     ORDER BY ordinal
                     LIMIT 1
                    """
                ),
                {"event_id": event.event_id, "forged": b"f" * 32, "new_id": uuid4()},
            )


async def test_postgresql_rejects_wrong_authorization_kind_and_forged_facts(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]

    with pytest.raises(DBAPIError):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO r7_compensation_authorizations (
                        cleanup_event_id, rollback_event_id, owner_user_id,
                        authorization_kind, owner_grant_id, prior_event_id,
                        idempotency_key, manifest_version, manifest_fingerprint,
                        facts_fingerprint, target_manifest_fingerprint,
                        processor_compatibility_fingerprint, subject_facts_fingerprint,
                        chain_id, chain_attempt_offset, chain_attempt_limit,
                        authorization_reference,
                        id, schema_version, created_by_actor_id, audit_correlation_id
                    )
                    SELECT cleanup_event_id, rollback_event_id, owner_user_id,
                           'extended_attempt', owner_grant_id, prior_event_id,
                           :new_id, manifest_version, manifest_fingerprint,
                           :forged, target_manifest_fingerprint,
                           processor_compatibility_fingerprint, subject_facts_fingerprint,
                           chain_id, chain_attempt_offset, chain_attempt_limit,
                           authorization_reference,
                           :new_id, schema_version, created_by_actor_id, audit_correlation_id
                      FROM r7_compensation_authorizations
                     WHERE id = :authorization_id
                    """
                ),
                {
                    "authorization_id": event.authorization_id,
                    "forged": b"f" * 32,
                    "new_id": uuid4(),
                },
            )


async def test_postgresql_rejects_target_event_authorization_and_grant_tampering(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions() as session:
        authorization = await session.get(R7CompensationAuthorization, event.authorization_id)
        target_id = await session.scalar(
            select(R7CompensationTarget.id)
            .where(R7CompensationTarget.cleanup_event_id == event.event_id)
            .order_by(R7CompensationTarget.ordinal)
        )
        assert authorization is not None and target_id is not None
        grant_id = authorization.owner_grant_id

    statements = (
        (
            "UPDATE r7_compensation_targets SET protected_object_reference = "
            "protected_object_reference || '-changed' WHERE id = :row_id",
            {"row_id": target_id},
        ),
        (
            "UPDATE r7_compensation_targets SET processor_compatibility_fingerprint = :forged "
            "WHERE id = :row_id",
            {"row_id": target_id, "forged": b"p" * 32},
        ),
        (
            "UPDATE r7_cleanup_events SET target_count = target_count + 1 WHERE id = :row_id",
            {"row_id": event.event_id},
        ),
        (
            "DELETE FROM r7_compensation_targets WHERE id = :row_id",
            {"row_id": target_id},
        ),
        (
            "DELETE FROM r7_compensation_authorizations WHERE id = :row_id",
            {"row_id": event.authorization_id},
        ),
        (
            "DELETE FROM r7_owner_recovery_grants WHERE id = :row_id",
            {"row_id": grant_id},
        ),
    )
    for statement, parameters in statements:
        with pytest.raises(DBAPIError):
            async with r7_database.engine.begin() as connection:
                await connection.execute(text(statement), parameters)


async def test_dry_run_uses_one_repeatable_read_only_snapshot(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    original = service._assess_manifest

    async def assess_with_concurrent_change(session, parsed):  # type: ignore[no-untyped-def]
        first = await session.scalar(
            select(User.preferred_locale).where(User.id == fixture.owner_id)
        )
        async with r7_database.sessions.begin() as concurrent:
            await concurrent.execute(
                update(User).where(User.id == fixture.owner_id).values(preferred_locale="ru")
            )
        second = await session.scalar(
            select(User.preferred_locale).where(User.id == fixture.owner_id)
        )
        assert second == first
        return await original(session, parsed)

    monkeypatch.setattr(service, "_assess_manifest", assess_with_concurrent_change)
    await service.dry_run(manifest)


async def test_grant_and_authorization_lock_and_revalidate_exact_graph(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    async with r7_database.sessions() as session:
        item = await session.get(CatalogueItem, fixture.item_id)
        assert item is not None
        original_name = item.name

    async def run_with_locked_assessment(operation, changed_name: str):  # type: ignore[no-untyped-def]
        entered = asyncio.Event()
        release = asyncio.Event()
        update_started = asyncio.Event()
        locking_backend_pid: int | None = None
        original_assess = service._assess_manifest

        async def paused_assessment(session, parsed):  # type: ignore[no-untyped-def]
            nonlocal locking_backend_pid
            result = await original_assess(session, parsed)
            backend_pid = await session.scalar(text("SELECT pg_backend_pid()"))
            assert isinstance(backend_pid, int)
            locking_backend_pid = backend_pid
            entered.set()
            await release.wait()
            return result

        monkeypatch.setattr(service, "_assess_manifest", paused_assessment)
        operation_task = asyncio.create_task(operation())
        entered_task = asyncio.create_task(entered.wait())
        done, _pending = await asyncio.wait(
            {operation_task, entered_task},
            timeout=5,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if operation_task in done:
            entered_task.cancel()
            await operation_task
        if entered_task not in done:
            operation_task.cancel()
            await asyncio.gather(operation_task, return_exceptions=True)
            pytest.fail("authorization did not reach the locked assessment boundary")
        await entered_task
        assert locking_backend_pid is not None
        async with r7_database.sessions() as observer:
            locked_relations = set(
                await observer.scalars(
                    text(
                        "SELECT c.relname FROM pg_locks l "
                        "JOIN pg_class c ON c.oid = l.relation "
                        "WHERE l.pid = :pid AND l.granted AND l.mode = 'RowShareLock'"
                    ),
                    {"pid": locking_backend_pid},
                )
            )
        assert {
            "users",
            "sessions",
            "catalogue_items",
            "r7_media_recovery_jobs",
            "r7_subject_identity_versions",
            "r7_candidate_registration_operations",
            "r7_generation_packets",
            "r7_generation_packet_references",
            "r7_source_reference_versions",
            "r7_rights_dispositions",
            "r7_external_result_receipts",
            "r7_technical_qa_results",
            "r7_factual_visual_qa_results",
        } <= locked_relations

        async def change_item() -> None:
            async with r7_database.sessions.begin() as concurrent:
                update_started.set()
                await concurrent.execute(
                    update(CatalogueItem)
                    .where(CatalogueItem.id == fixture.item_id)
                    .values(name=changed_name)
                )

        update_task = asyncio.create_task(change_item())
        await update_started.wait()
        await asyncio.sleep(0)
        assert not update_task.done()
        release.set()
        result = await operation_task
        await update_task
        monkeypatch.setattr(service, "_assess_manifest", original_assess)
        return result

    first_nonce = uuid4()

    async def issue_first():  # type: ignore[no-untyped-def]
        return await service.issue_owner_grant(
            manifest,
            authenticated_owner=context,
            action="execute",
            nonce=first_nonce,
        )

    stale_grant = await run_with_locked_assessment(issue_first, "R7G1 changed after grant")
    with pytest.raises(R7RecoveryError, match="item_facts_stale|owner_grant_stale"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=stale_grant.grant_id,
            nonce=first_nonce,
        )
    assert await _authority_counts(r7_database) == (1, 0, 0, 0, 0)

    async with r7_database.sessions.begin() as session:
        await session.execute(
            update(CatalogueItem)
            .where(CatalogueItem.id == fixture.item_id)
            .values(name=original_name)
        )
    current_manifest = {**manifest, "idempotency_key": str(uuid4())}
    current_nonce = uuid4()
    current_grant = await service.issue_owner_grant(
        current_manifest,
        authenticated_owner=context,
        action="execute",
        nonce=current_nonce,
    )

    async def consume_current():  # type: ignore[no-untyped-def]
        return await service.authorize(
            current_manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=current_grant.grant_id,
            nonce=current_nonce,
        )

    authorized = await run_with_locked_assessment(
        consume_current, "R7G1 changed only after durable authorization"
    )
    assert len(authorized) == 1
    assert await _authority_counts(r7_database) == (2, 1, 1, 0, 1)


async def test_chain_wide_retry_budget_allows_only_one_bounded_extension(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g1-budget-red-worker",
    )
    storage.fail_before_delete = True

    async def exhaust(event, attempts: int) -> None:  # type: ignore[no-untyped-def]
        for attempt in range(attempts):
            assert await worker.run_once() is True
            if attempt < attempts - 1:
                await _make_due(r7_database, event.background_job_id)

    first = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    await exhaust(first, 3)
    with pytest.raises(R7RecoveryError, match="recovery_attempts_exhausted"):
        await _authorize(
            r7_database,
            service,
            {**manifest, "idempotency_key": str(uuid4())},
            fixture.owner_id,
            action="resume",
            prior_event_map={fixture.registration_id: first.event_id},
        )
    extended_manifest = {**manifest, "idempotency_key": str(uuid4())}
    extended = (
        await _authorize(
            r7_database,
            service,
            extended_manifest,
            fixture.owner_id,
            action="extended_attempt",
            prior_event_map={fixture.registration_id: first.event_id},
        )
    )[0]
    await exhaust(extended, 1)

    with pytest.raises(R7RecoveryError, match="recovery_attempts_exhausted"):
        await _authorize(
            r7_database,
            service,
            {**manifest, "idempotency_key": str(uuid4())},
            fixture.owner_id,
            action="extended_attempt",
            prior_event_map={fixture.registration_id: extended.event_id},
        )


async def test_0076_downgrade_scope_differs_from_mandatory_operator_preflight(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    await _processed_candidate(r7_database)
    async with r7_database.sessions() as session:
        preflight = await r7_schema_rollback_preflight(session)
    assert preflight.safe_below_0075 is False
    assert "registration_v2_rows_present" in preflight.reason_codes
    assert "retained_r7_objects_present" in preflight.reason_codes

    # Migration 0076 itself owns only the R7G closeout schema.  With no grant,
    # authorization, durable target or successor rows it can round-trip while the
    # broader operational preflight still blocks an application rollback below 0075.
    downgrade = await _alembic(isolated_database_url(), "downgrade", "20261103_0075")
    assert downgrade.returncode == 0, downgrade.stderr
    current = await _alembic(isolated_database_url(), "current")
    assert current.returncode == 0
    assert current.stdout.strip() == "20261103_0075"
    upgrade = await _alembic(isolated_database_url(), "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr
    current = await _alembic(isolated_database_url(), "current")
    assert current.returncode == 0
    assert current.stdout.strip() == "20261103_0076 (head)"


@pytest.mark.parametrize("compensation_shape", ["active", "terminal", "resumed"])
async def test_0076_direct_downgrade_blocks_every_r7g_compensation_shape(
    r7_database,
    compensation_shape: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    initial = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]

    if compensation_shape == "terminal":
        worker = Worker(
            r7_database.sessions,
            fixture.settings,
            NullEmail(),
            storage,
            worker_id="r7g1-downgrade-terminal-worker",
        )
        assert await worker.run_once() is True
    elif compensation_shape == "resumed":
        await service.cancel_authenticated(
            event_id=initial.event_id,
            event_kind=initial.event_kind,
            authenticated_owner=await _owner_context(r7_database, fixture.owner_id),
            idempotency_key=uuid4(),
            nonce=uuid4(),
        )
        cancellation_worker = Worker(
            r7_database.sessions,
            fixture.settings,
            NullEmail(),
            storage,
            worker_id="r7g1-downgrade-cancellation-worker",
        )
        assert await cancellation_worker.run_once() is True
        resumed_manifest = {**manifest, "idempotency_key": str(uuid4())}
        resumed = await _authorize(
            r7_database,
            service,
            resumed_manifest,
            fixture.owner_id,
            action="resume",
            prior_event_map={fixture.registration_id: initial.event_id},
        )
        assert len(resumed) == 1

    downgrade = await _alembic(isolated_database_url(), "downgrade", "20261103_0075")
    assert downgrade.returncode != 0
    assert "data-bearing downgrade requires a compatible forward fix" in downgrade.stderr
    current = await _alembic(isolated_database_url(), "current")
    assert current.returncode == 0
    assert current.stdout.strip() == "20261103_0076 (head)"
