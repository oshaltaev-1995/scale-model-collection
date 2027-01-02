"""PostgreSQL/storage integration for deterministic R7G exact-target recovery."""

from __future__ import annotations

import hashlib
import importlib
import os
from contextlib import AsyncExitStack
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.test_p2_3a_migration import _alembic
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _transition
from tests.integration.test_r7c_candidate_registration import _r7c_graph
from tests.integration.test_r7f_review import (
    _authenticated_client,
    _processed_candidate,
)
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.auth import AuthenticatedContext
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker, claim_job
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    JobStatus,
    Session,
    User,
)
from scale_model_collection.r7_media_recovery import (
    R7CompensationState,
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7CompensationTarget,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RollbackEvent,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_recovery import (
    R7G_CLEANUP_JOB_KIND,
    R7RecoveryError,
    R7RecoveryService,
    canonical_dry_run_plan_bytes,
    processor_compatibility_fingerprint,
    r7_schema_rollback_preflight,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import (
    S3ObjectStorage,
    StorageError,
    StorageNotFound,
    StorageVersionMismatch,
    VersionedObject,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

ORIGIN = "http://testserver"


async def test_r7g_database_checks_match_running_processor(r7_database: Database) -> None:
    expected = f"decode('{processor_compatibility_fingerprint().hex()}', 'hex')"
    async with r7_database.sessions() as session:
        for signature in (
            "r7_validate_compensation_target_insert()",
            "r7_validate_compensation_authorization_insert()",
        ):
            definition = await session.scalar(
                text("SELECT pg_get_functiondef(CAST(:signature AS regprocedure))"),
                {"signature": signature},
            )
            assert definition and definition.count(expected) == 1, signature


class ObservedMemoryStorage(MemoryStorage):
    def __init__(self) -> None:
        super().__init__()
        self.reads: list[str] = []
        self.mutations: list[tuple[str, str]] = []
        self.fail_after_delete_count = 0
        self.fail_before_delete = False

    async def get(self, *, key: str) -> bytes:
        self.reads.append(key)
        return await super().get(key=key)

    async def get_versioned(self, *, key: str) -> VersionedObject:
        body = await self.get(key=key)
        return VersionedObject(
            body=body,
            etag=hashlib.sha256(body).hexdigest(),
            version_id=None,
        )

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        self.mutations.append(("put", key))
        await super().put(key=key, body=body, content_type=content_type)

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        self.mutations.append(("copy", destination_key))
        await super().copy(source_key=source_key, destination_key=destination_key)

    async def delete(self, *, key: str) -> None:
        self.mutations.append(("delete", key))
        if self.fail_before_delete:
            raise StorageError("synthetic exact delete outage")
        await super().delete(key=key)
        if self.fail_after_delete_count > 0:
            self.fail_after_delete_count -= 1
            raise StorageError("synthetic crash after exact delete")

    async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
        del version_id
        current = self.objects.get(key)
        if current is None:
            raise StorageNotFound("object does not exist")
        if hashlib.sha256(current).hexdigest() != etag:
            raise StorageVersionMismatch("object changed before conditional delete")
        await self.delete(key=key)

    def clear_observations(self) -> None:
        self.reads.clear()
        self.mutations.clear()


async def _reject_and_finish_parent(database, fixture: SimpleNamespace) -> None:  # type: ignore[no-untyped-def]
    app = create_app(settings=fixture.settings, database=database, storage=fixture.storage)
    async with AsyncExitStack() as stack:
        owner, headers = await _authenticated_client(
            stack,
            app=app,
            database=database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        detail = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert detail.status_code == 200, detail.text
        rejected = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/reject",
            headers=headers,
            json={
                "review_fingerprint": detail.json()["review_fingerprint"],
                "reason": "R7G exact cleanup synthetic rejection.",
            },
        )
        assert rejected.status_code == 200, rejected.text

    async with database.sessions.begin() as session:
        actor = await session.scalar(
            select(R7OperationActor).where(
                R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                R7OperationActor.non_user_identity == "r7-orchestrator",
            )
        )
        job = await session.get(R7MediaRecoveryJob, fixture.job_id)
        assert actor is not None and job is not None and job.state == R7JobState.RUNNING
        await R7FoundationRepository().transition(
            session,
            actor=actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.RUNNING,
                target=R7JobState.COMPLETED,
                version=job.lock_version,
                authorization_reference=job.authorization_reference,
            ),
        )


async def _manifest(
    database,
    fixture: SimpleNamespace,
    *,
    key: UUID | None = None,
    operation_kind: str = "cleanup_rejected_candidate",
    committed_boundary: str = "database_and_storage",
) -> dict[str, object]:  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        registration = await session.get(R7CandidateRegistrationOperation, fixture.registration_id)
        job = await session.get(R7MediaRecoveryJob, fixture.job_id)
        identity = await session.get(R7SubjectIdentityVersion, fixture.subject_id)
        packet = await session.get(R7GenerationPacket, fixture.packet_id)
        assert registration is not None and job is not None
        assert identity is not None and packet is not None
        return {
            "version": "r7g-manifest-v1",
            "idempotency_key": str(key or uuid4()),
            "owner_user_id": str(fixture.owner_id),
            "owner_authorization_reference": job.authorization_reference,
            "extended_batch_authorization_reference": None,
            "attempt_ceiling": 3,
            "timeout_policy": "bounded-15m-v1",
            "recovery_intent": "exact-recorded-objects-v1",
            "subjects": [
                {
                    "subject_key": identity.normalized_identity,
                    "catalogue_item_id": str(fixture.item_id),
                    "job_id": str(fixture.job_id),
                    "subject_identity_version_id": str(fixture.subject_id),
                    "candidate_registration_id": str(fixture.registration_id),
                    "expected_item_facts_fingerprint": (
                        registration.expected_item_facts_fingerprint.hex()
                    ),
                    "expected_packet_fingerprint": packet.packet_checksum.hex(),
                    "expected_rights_fingerprint": registration.rights_set_fingerprint.hex(),
                    "expected_qa_fingerprint": registration.qa_set_fingerprint.hex(),
                    "expected_result_fingerprint": registration.expected_output_checksum.hex(),
                    "operation_kind": operation_kind,
                    "committed_boundary": committed_boundary,
                }
            ],
        }


async def _fixture(database) -> tuple[SimpleNamespace, ObservedMemoryStorage, dict[str, object]]:  # type: ignore[no-untyped-def]
    storage = ObservedMemoryStorage()
    fixture = await _processed_candidate(database, storage=storage)
    await _reject_and_finish_parent(database, fixture)
    manifest = await _manifest(database, fixture)
    storage.clear_observations()
    return fixture, storage, manifest


async def _r7g_counts(database) -> tuple[int, int, int, int]:  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        return (
            int(await session.scalar(select(func.count()).select_from(R7CleanupEvent)) or 0),
            int(await session.scalar(select(func.count()).select_from(R7CompensationTarget)) or 0),
            int(
                await session.scalar(select(func.count()).select_from(R7CompensationAuthorization))
                or 0
            ),
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.kind == R7G_CLEANUP_JOB_KIND)
                )
                or 0
            ),
        )


async def _make_due(database, background_job_id: UUID) -> None:  # type: ignore[no-untyped-def]
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == background_job_id)
            .values(run_after=utcnow() - timedelta(seconds=1))
        )


async def _owner_context(database, owner_id: UUID) -> AuthenticatedContext:  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        stored_session = await session.scalar(
            select(Session)
            .where(Session.user_id == owner_id, Session.revoked_at.is_(None))
            .order_by(Session.created_at.desc())
        )
        assert owner is not None and stored_session is not None
        return AuthenticatedContext(owner, stored_session, "r7g-test-session-token")


async def _authorize(
    database,
    service: R7RecoveryService,
    manifest: dict[str, object],
    owner_id: UUID,
    *,
    action: str = "execute",
    prior_event_map: dict[UUID, UUID] | None = None,
    extended_batch_authorized: bool = False,
):  # type: ignore[no-untyped-def]
    nonce = UUID(str(manifest["idempotency_key"]))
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


async def test_r7g_dry_run_is_deterministic_read_only_and_authorization_replays(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    baseline = await _r7g_counts(r7_database)

    first = await service.dry_run(manifest)
    second = await service.dry_run(manifest)

    assert canonical_dry_run_plan_bytes(first) == canonical_dry_run_plan_bytes(second)
    assert first.aggregate_status == "ready"
    assert first.mutation_authorization is None
    assert await _r7g_counts(r7_database) == baseline == (0, 0, 0, 0)
    assert storage.mutations == []
    assert storage.reads and len(set(storage.reads)) == 4

    authorized = await _authorize(r7_database, service, manifest, fixture.owner_id)
    replay = await _authorize(r7_database, service, manifest, fixture.owner_id)
    assert len(authorized) == 1
    assert replay[0].event_id == authorized[0].event_id
    assert replay[0].background_job_id == authorized[0].background_job_id
    assert replay[0].replayed is True
    assert await _r7g_counts(r7_database) == (1, 4, 1, 1)
    changed_subject = dict(manifest["subjects"][0])  # type: ignore[index]
    changed_subject["expected_qa_fingerprint"] = "ab" * 32
    changed = {**manifest, "subjects": [changed_subject]}
    with pytest.raises(R7RecoveryError, match="manifest_idempotency_conflict"):
        await _authorize(r7_database, service, changed, fixture.owner_id)
    async with r7_database.sessions() as session:
        exact_keys = tuple(
            await session.scalars(
                select(R7CompensationTarget.protected_object_reference)
                .where(R7CompensationTarget.cleanup_event_id == authorized[0].event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )

    storage.objects["unrecorded/r7g-object"] = b"never discover or delete"
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-ordinary-worker",
    )
    assert await worker.run_once() is True
    assert all(key not in storage.objects for key in exact_keys)
    assert storage.objects["unrecorded/r7g-object"] == b"never discover or delete"

    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized[0].event_id)
        media = await session.get(CatalogueMedia, fixture.media_id)
        targets = tuple(
            await session.scalars(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.COMPLETED
        assert media is not None and media.objects_deleted_at is not None
        assert [target.state for target in targets] == ["deleted"] * 4
        registration = await session.get(R7CandidateRegistrationOperation, fixture.registration_id)
        assert registration is not None
        assert registration.state == "registered"

    # Replay remains reconstructible from durable rows after every object is gone.
    after_cleanup = await _authorize(r7_database, service, manifest, fixture.owner_id)
    assert after_cleanup[0].event_id == authorized[0].event_id
    assert after_cleanup[0].state == "completed"
    assert after_cleanup[0].replayed is True
    app = create_app(settings=fixture.settings, database=r7_database, storage=storage)
    async with AsyncExitStack() as stack:
        owner, _headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        history = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert history.status_code == 200, history.text
        assert history.json()["actionable"] is False
        assert history.json()["review_fingerprint"] is None
        assert history.json()["owner_decision"]["outcome"] == "rejected"


async def test_r7g_partial_exact_reconciliation_keeps_changed_and_unknown_objects(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions() as session:
        targets = tuple(
            await session.scalars(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.cleanup_event_id == authorized.event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
    missing_key = targets[0].protected_object_reference
    changed_key = targets[1].protected_object_reference
    storage.objects.pop(missing_key)
    original_changed = storage.objects[changed_key]
    storage.objects[changed_key] = bytes([original_changed[0] ^ 1]) + original_changed[1:]
    storage.objects["unrecorded/residual"] = b"not a manifest target"

    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-partial-worker",
    )
    assert await worker.run_once() is True

    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized.event_id)
        media = await session.get(CatalogueMedia, fixture.media_id)
        outcomes = tuple(
            await session.scalars(
                select(R7CompensationTarget)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.PARTIAL
        assert event.residual_count == 1
        assert [target.state for target in outcomes] == [
            "already_absent",
            "residual",
            "deleted",
            "deleted",
        ]
        assert media is not None and media.objects_deleted_at is None
    assert changed_key in storage.objects
    assert storage.objects["unrecorded/residual"] == b"not a manifest target"


async def test_r7g_crash_after_delete_restarts_at_committed_target_boundary(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    storage.fail_after_delete_count = 1
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-crash-worker",
    )

    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        background = await session.get(BackgroundJob, authorized.background_job_id)
        event = await session.get(R7CleanupEvent, authorized.event_id)
        first_target = await session.scalar(
            select(R7CompensationTarget)
            .where(R7CompensationTarget.cleanup_event_id == event.id)
            .order_by(R7CompensationTarget.ordinal)
            .limit(1)
        )
        assert background is not None and background.status == JobStatus.RETRY_WAIT
        assert event is not None and event.state == R7CompensationState.EXECUTING
        assert first_target is not None and first_target.state == "deleting"
        assert first_target.protected_object_reference not in storage.objects

    await _make_due(r7_database, authorized.background_job_id)
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized.event_id)
        outcomes = tuple(
            await session.scalars(
                select(R7CompensationTarget.state)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.COMPLETED
        assert outcomes == ("already_absent", "deleted", "deleted", "deleted")


async def test_r7g_database_failure_after_storage_delete_resumes_from_durable_target(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    original_set_target_outcome = R7RecoveryService._set_target_outcome
    failed_once = False

    async def fail_first_deleted_outcome(self, session, target, actor, **kwargs):  # type: ignore[no-untyped-def]
        nonlocal failed_once
        if kwargs.get("state") == "deleted" and not failed_once:
            failed_once = True
            raise RuntimeError("synthetic database outcome failure after exact storage delete")
        return await original_set_target_outcome(self, session, target, actor, **kwargs)

    monkeypatch.setattr(R7RecoveryService, "_set_target_outcome", fail_first_deleted_outcome)
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-db-boundary-worker",
    )

    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        background = await session.get(BackgroundJob, authorized.background_job_id)
        event = await session.get(R7CleanupEvent, authorized.event_id)
        first_target = await session.scalar(
            select(R7CompensationTarget)
            .where(R7CompensationTarget.cleanup_event_id == event.id)
            .order_by(R7CompensationTarget.ordinal)
            .limit(1)
        )
        assert background is not None and background.status == JobStatus.RETRY_WAIT
        assert event is not None and event.state == R7CompensationState.EXECUTING
        assert first_target is not None and first_target.state == "deleting"
        assert first_target.protected_object_reference not in storage.objects

    monkeypatch.setattr(R7RecoveryService, "_set_target_outcome", original_set_target_outcome)
    await _make_due(r7_database, authorized.background_job_id)
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized.event_id)
        outcomes = tuple(
            await session.scalars(
                select(R7CompensationTarget.state)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.COMPLETED
        assert outcomes == ("already_absent", "deleted", "deleted", "deleted")


async def test_r7g_cancellation_and_fresh_resume_authorization(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    first = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    original_objects = dict(storage.objects)
    cancellation_key = uuid4()
    await service.cancel_authenticated(
        event_id=first.event_id,
        event_kind="cleanup",
        authenticated_owner=await _owner_context(r7_database, fixture.owner_id),
        idempotency_key=cancellation_key,
        nonce=cancellation_key,
    )
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-cancel-worker",
    )
    assert await worker.run_once() is True
    assert storage.objects == original_objects

    resumed = (
        await _authorize(
            r7_database,
            service,
            manifest,
            fixture.owner_id,
            action="resume",
            prior_event_map={fixture.registration_id: first.event_id},
        )
    )[0]
    assert resumed.event_id != first.event_id
    assert resumed.replayed is False
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        first_event = await session.get(R7CleanupEvent, first.event_id)
        resumed_event = await session.get(R7CleanupEvent, resumed.event_id)
        resumed_job = await session.get(BackgroundJob, resumed.background_job_id)
        assert first_event is not None and first_event.state == R7CompensationState.CANCELLED
        assert resumed_event is not None and resumed_event.state == R7CompensationState.COMPLETED, (
            resumed_job.last_error_summary if resumed_job is not None else "missing background job"
        )
        assert resumed_event.resumes_cleanup_event_id == first.event_id


async def test_r7g_attempt_ceiling_requires_separate_extended_authorization(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    first = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    storage.fail_before_delete = True
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-ceiling-worker",
    )
    for attempt in range(3):
        assert await worker.run_once() is True
        if attempt < 2:
            await _make_due(r7_database, first.background_job_id)

    async with r7_database.sessions() as session:
        background = await session.get(BackgroundJob, first.background_job_id)
        event = await session.get(R7CleanupEvent, first.event_id)
        assert background is not None and background.status == JobStatus.DEAD
        assert background.attempts == background.max_attempts == 3
        assert event is not None and event.state == R7CompensationState.FAILED
    assert await worker.run_once() is False

    storage.fail_before_delete = False
    extended = (
        await _authorize(
            r7_database,
            service,
            manifest,
            fixture.owner_id,
            action="extended_attempt",
            prior_event_map={fixture.registration_id: first.event_id},
        )
    )[0]
    assert extended.event_id != first.event_id
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, extended.event_id)
        background = await session.get(BackgroundJob, extended.background_job_id)
        assert event is not None and event.state == R7CompensationState.COMPLETED, (
            background.last_error_summary if background is not None else "missing background job"
        )


async def test_r7g_current_product_effect_and_revoked_owner_fail_closed(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions.begin() as session:
        media = await session.get(CatalogueMedia, fixture.media_id)
        assert media is not None and media.content_sha256 is not None
        session.add(
            CatalogueItemMediaSelection(
                catalogue_item_id=fixture.item_id,
                catalogue_media_id=fixture.media_id,
                content_sha256=media.content_sha256,
                selection_fingerprint=b"s" * 32,
                source="factory",
                selected_by_user_id=fixture.owner_id,
            )
        )
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-current-worker",
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized.event_id)
        states = tuple(
            await session.scalars(
                select(R7CompensationTarget.state)
                .where(R7CompensationTarget.cleanup_event_id == event.id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.PARTIAL
        assert states == ("blocked_current",) * 4
    assert storage.objects

    # A stale caller cannot create or cancel compensation after current Owner authority is gone.
    fixture2, storage2, manifest2 = await _fixture(r7_database)
    service2 = R7RecoveryService(r7_database.sessions, storage2, fixture2.settings)
    planned = await service2.dry_run(manifest2)
    assert planned.aggregate_status == "ready"
    async with r7_database.sessions.begin() as session:
        owner = await session.get(User, fixture2.owner_id, with_for_update=True)
        assert owner is not None
        owner.is_owner_admin = False
    with pytest.raises(R7RecoveryError, match="owner_authenticated_grant_required"):
        await _authorize(r7_database, service2, manifest2, fixture2.owner_id)


async def test_r7g_processor_mismatch_preserves_every_exact_object(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    before = dict(storage.objects)
    monkeypatch.setattr(
        "scale_model_collection.r7_recovery.processor_compatibility_fingerprint",
        lambda **_kwargs: b"x" * 32,
    )
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g-processor-mismatch-worker",
    )

    assert await worker.run_once() is True

    assert storage.objects == before
    async with r7_database.sessions() as session:
        event = await session.get(R7CleanupEvent, authorized.event_id)
        outcomes = tuple(
            await session.scalars(
                select(R7CompensationTarget.outcome_code)
                .where(R7CompensationTarget.cleanup_event_id == authorized.event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
        assert event is not None and event.state == R7CompensationState.PARTIAL
        assert outcomes == ("processor_compatibility_mismatch",) * 4


async def test_r7g_two_workers_cannot_claim_or_execute_one_target_twice(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions.begin() as session:
        first = await claim_job(session, worker_id="r7g-worker-a", lease_seconds=30)
    async with r7_database.sessions.begin() as session:
        second = await claim_job(session, worker_id="r7g-worker-b", lease_seconds=30)
    assert first is not None and first.id == authorized.background_job_id
    assert second is None
    with pytest.raises(R7RecoveryError, match="recovery_lease_lost"):
        await service.execute(
            background_job_id=first.id,
            event_id=authorized.event_id,
            event_kind="cleanup",
            authorization_id=authorized.authorization_id,
            expected_manifest_fingerprint=bytes.fromhex(
                (await service.dry_run(manifest)).manifest_fingerprint
            ),
            worker_id="r7g-worker-b",
            lease_token=uuid4(),
        )
    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(R7CompensationTarget)
                .where(
                    R7CompensationTarget.cleanup_event_id == authorized.event_id,
                    R7CompensationTarget.state != "planned",
                )
            )
            == 0
        )


async def test_r7g_schema_rollback_preflight_distinguishes_empty_and_data_bearing(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    async with r7_database.sessions() as session:
        empty = await r7_schema_rollback_preflight(session)
    assert empty.safe_below_0075 is True
    assert empty.reason_codes == ()

    await _processed_candidate(r7_database)
    async with r7_database.sessions() as session:
        populated = await r7_schema_rollback_preflight(session)
    assert populated.safe_below_0075 is False
    assert "registration_v2_rows_present" in populated.reason_codes
    assert "attribution_v2_evidence_present" in populated.reason_codes
    assert "retained_r7_objects_present" in populated.reason_codes


async def test_r7g_data_bearing_0076_downgrade_fails_closed(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    await _authorize(r7_database, service, manifest, fixture.owner_id)

    downgrade = await _alembic(isolated_database_url(), "downgrade", "20261103_0075")

    assert downgrade.returncode != 0
    assert "data-bearing downgrade requires a compatible forward fix" in downgrade.stderr
    current = await _alembic(isolated_database_url(), "current")
    assert current.returncode == 0
    assert current.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT


async def test_r7g_rollback_compensates_only_exact_uncommitted_registration_objects(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    api = importlib.import_module("scale_model_collection.r7_candidate_registration")
    storage = ObservedMemoryStorage()
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7g-rollback-worker",
        worker_lease_seconds=10,
    )
    graph = await _r7c_graph(r7_database, api, storage)

    async def invalidate_after_copy(name: str) -> None:
        if name != "after_storage_copy":
            return
        storage.fail_before_delete = True
        async with r7_database.sessions.begin() as session:
            item = await session.get(CatalogueItem, graph.item_id, with_for_update=True)
            assert item is not None
            item.name = "R7G synthetic stale registration"

    registration_service = api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        settings,
        checkpoint=invalidate_after_copy,
    )
    with pytest.raises(api.R7CandidateRegistrationError, match="item_facts_stale"):
        await registration_service.register(graph.command)
    storage.fail_before_delete = False

    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, graph.item_id, with_for_update=True)
        registration = await session.scalar(
            select(R7CandidateRegistrationOperation).where(
                R7CandidateRegistrationOperation.idempotency_key == graph.command.idempotency_key
            )
        )
        actor = await session.scalar(
            select(R7OperationActor).where(
                R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                R7OperationActor.non_user_identity == "r7-orchestrator",
            )
        )
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert item is not None and registration is not None
        assert registration.state == "cleanup_required"
        assert registration.catalogue_media_id is None
        assert actor is not None and job is not None
        item.name = graph.original_item_name
        await R7FoundationRepository().transition(
            session,
            actor=actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.RUNNING,
                target=R7JobState.FAILED,
                version=job.lock_version,
                authorization_reference=job.authorization_reference,
                failure_code="synthetic_registration_invalidated",
            ),
        )
        registration_id = registration.id

    fixture = SimpleNamespace(
        owner_id=graph.owner_id,
        item_id=graph.item_id,
        job_id=graph.job_id,
        subject_id=graph.subject_id,
        packet_id=graph.packet_id,
        registration_id=registration_id,
    )
    manifest = await _manifest(
        r7_database,
        fixture,
        operation_kind="rollback_uncommitted_registration",
        committed_boundary="database_and_storage",
    )
    storage.clear_observations()
    service = R7RecoveryService(r7_database.sessions, storage, settings)
    plan = await service.dry_run(manifest)
    assert plan.aggregate_status == "ready"
    assert plan.subjects[0].target_count == 2
    app = create_app(settings=settings, database=r7_database, storage=storage)
    async with AsyncExitStack() as stack:
        await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=settings,
            user_id=graph.owner_id,
        )
        authorized = (await _authorize(r7_database, service, manifest, graph.owner_id))[0]
    assert authorized.event_kind == "rollback"
    storage.objects["unrecorded/rollback"] = b"must remain"

    worker = Worker(
        r7_database.sessions,
        settings,
        NullEmail(),
        storage,
        worker_id="r7g-rollback-worker",
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        event = await session.get(R7RollbackEvent, authorized.event_id)
        operation = await session.get(R7CandidateRegistrationOperation, registration_id)
        assert event is not None and event.state == R7CompensationState.COMPLETED
        assert event.committed_boundary == "database_and_storage"
        assert operation is not None and operation.state == "cleanup_required"
        assert operation.failure_code == "item_facts_stale"
    assert graph.temp_key not in storage.objects
    assert storage.objects["unrecorded/rollback"] == b"must remain"


async def test_r7g_real_garage_exact_cleanup_and_no_broad_discovery(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    class PostCopyReplacementStorage(S3ObjectStorage):
        copy_calls = 0
        barrier_key: str | None = None

        async def _call(self, method: str, **kwargs):  # type: ignore[no-untyped-def]
            response = await super()._call(method, **kwargs)
            if method == "copy_object" and kwargs.get("Key") == self.barrier_key:
                self.copy_calls += 1
                await super()._call(
                    "put_object",
                    Bucket=kwargs["Bucket"],
                    Key=kwargs["Key"],
                    Body=b"replacement-after-successful-copy",
                    ContentType="image/jpeg",
                    CacheControl="private, no-store, max-age=0",
                )
            return response

    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure isolated Garage for R7G exact-key proof")
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id=f"r7g-garage-worker-{uuid4()}",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=SecretStr(access_key),
        s3_secret_key=SecretStr(secret_key),
        s3_manage_bucket=True,
    )
    storage = PostCopyReplacementStorage(settings)
    await storage.ensure_bucket(allowed_origin=ORIGIN)
    post_copy_key = f"r7g-post-copy-fence/{uuid4()}"
    storage.barrier_key = post_copy_key
    post_copy_bytes = b"r7g-post-copy-original"
    await storage.put(key=post_copy_key, body=post_copy_bytes, content_type="image/jpeg")
    post_copy_inspected = await storage.get_versioned(key=post_copy_key)
    with pytest.raises(StorageError):
        await storage.delete_if_version(
            key=post_copy_key,
            etag=post_copy_inspected.etag,
            version_id=post_copy_inspected.version_id,
        )
    assert storage.copy_calls == 0
    assert await storage.get(key=post_copy_key) == post_copy_bytes
    storage.barrier_key = None
    conditional_key = f"r7g-version-fence/{uuid4()}"
    original_conditional_bytes = b"r7g-version-fence-original"
    replacement_conditional_bytes = b"r7g-version-fence-replacement"
    await storage.put(
        key=conditional_key,
        body=original_conditional_bytes,
        content_type="image/jpeg",
    )
    inspected = await storage.get_versioned(key=conditional_key)
    await storage.put(
        key=conditional_key,
        body=replacement_conditional_bytes,
        content_type="image/jpeg",
    )
    with pytest.raises(StorageError):
        await storage.delete_if_version(
            key=conditional_key,
            etag=inspected.etag,
            version_id=inspected.version_id,
        )
    assert storage.copy_calls == 0
    assert await storage.get(key=conditional_key) == replacement_conditional_bytes
    fixture = await _processed_candidate(r7_database, storage=storage, settings=settings)
    await _reject_and_finish_parent(r7_database, fixture)
    manifest = await _manifest(r7_database, fixture)
    service = R7RecoveryService(r7_database.sessions, storage, settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions() as session:
        exact_keys = tuple(
            await session.scalars(
                select(R7CompensationTarget.protected_object_reference)
                .where(R7CompensationTarget.cleanup_event_id == authorized.event_id)
                .order_by(R7CompensationTarget.ordinal)
            )
        )
    unknown_key = f"r7g-unrecorded/{uuid4()}"
    graphical_bytes = fixture.body
    await storage.put(key=unknown_key, body=graphical_bytes, content_type="image/jpeg")
    try:
        worker = Worker(
            r7_database.sessions,
            settings,
            NullEmail(),
            storage,
            worker_id="r7g-real-garage-worker",
        )
        assert await worker.run_once() is True
        async with r7_database.sessions() as session:
            event = await session.get(R7CleanupEvent, authorized.event_id)
            outcomes = tuple(
                await session.scalars(
                    select(R7CompensationTarget.outcome_code)
                    .where(R7CompensationTarget.cleanup_event_id == authorized.event_id)
                    .order_by(R7CompensationTarget.ordinal)
                )
            )
            assert event is not None and event.state == R7CompensationState.PARTIAL
            assert outcomes == ("atomic_delete_unavailable",) * len(exact_keys)
        for key in exact_keys:
            assert await storage.get(key=key)
        assert await storage.get(key=unknown_key) == graphical_bytes
    finally:
        await storage.delete(key=post_copy_key)
        await storage.delete(key=conditional_key)
        await storage.delete(key=unknown_key)
        for key in exact_keys:
            await storage.delete(key=key)
