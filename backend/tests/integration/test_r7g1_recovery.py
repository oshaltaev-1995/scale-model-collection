"""R7G.1 RED coverage for authority, batch recovery and effect fencing."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7f_review import _processed_candidate
from tests.integration.test_r7g_recovery import (
    ObservedMemoryStorage,
    _fixture,
    _make_due,
    _manifest,
    _reject_and_finish_parent,
)

from scale_model_collection.jobs import Worker
from scale_model_collection.models import BackgroundJob, JobStatus, User
from scale_model_collection.r7_models import (
    R7CompensationAuthorization,
    R7OperationActor,
)
from scale_model_collection.r7_recovery import R7RecoveryError, R7RecoveryService
from scale_model_collection.r7_recovery_cli import build_parser
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration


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
    initial = await service.authorize(manifest, owner_user_id=first.owner_id)
    assert len(initial) == 2
    for event in initial:
        await service.request_cancellation(
            event_id=event.event_id,
            event_kind=event.event_kind,
            owner_user_id=first.owner_id,
            idempotency_key=uuid4(),
        )
    worker = Worker(
        r7_database.sessions,
        first.settings,
        NullEmail(),
        storage,
        worker_id="r7g1-batch-red-worker",
    )
    assert await worker.run_once() is True
    assert await worker.run_once() is True

    resumed_manifest = {**manifest, "idempotency_key": str(uuid4())}
    resumed = await service.authorize(
        resumed_manifest,
        owner_user_id=first.owner_id,
        # The R7G API has one global prior and therefore cannot represent this mapping.
        resumes_event_id=initial[0].event_id,
        authorization_kind="resume",
    )
    assert len(resumed) == 2
    assert {row.event_id for row in resumed}.isdisjoint({row.event_id for row in initial})


async def test_cancellation_replay_creates_no_extra_actor_or_row(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await service.authorize(manifest, owner_user_id=fixture.owner_id))[0]
    key = uuid4()
    first = await service.request_cancellation(
        event_id=event.event_id,
        event_kind=event.event_kind,
        owner_user_id=fixture.owner_id,
        idempotency_key=key,
    )
    async with r7_database.sessions() as session:
        actor_count = int(
            await session.scalar(select(func.count()).select_from(R7OperationActor)) or 0
        )
        authorization_count = int(
            await session.scalar(select(func.count()).select_from(R7CompensationAuthorization)) or 0
        )

    replay = await service.request_cancellation(
        event_id=event.event_id,
        event_kind=event.event_kind,
        owner_user_id=fixture.owner_id,
        idempotency_key=key,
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


async def test_expired_lease_cannot_reach_storage_effect(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await service.authorize(manifest, owner_user_id=fixture.owner_id))[0]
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


async def test_authorized_target_set_rejects_late_direct_sql_insert(r7_database) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await service.authorize(manifest, owner_user_id=fixture.owner_id))[0]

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
    event = (await service.authorize(manifest, owner_user_id=fixture.owner_id))[0]

    with pytest.raises(DBAPIError):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO r7_compensation_authorizations (
                        cleanup_event_id, rollback_event_id, owner_user_id,
                        authorization_kind, idempotency_key, manifest_version,
                        manifest_fingerprint, facts_fingerprint, authorization_reference,
                        id, schema_version, created_by_actor_id, audit_correlation_id
                    )
                    SELECT cleanup_event_id, rollback_event_id, owner_user_id,
                           'extended_attempt', :new_id, manifest_version,
                           manifest_fingerprint, :forged, authorization_reference,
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

    async def exhaust(event) -> None:  # type: ignore[no-untyped-def]
        for attempt in range(3):
            assert await worker.run_once() is True
            if attempt < 2:
                await _make_due(r7_database, event.background_job_id)

    first = (await service.authorize(manifest, owner_user_id=fixture.owner_id))[0]
    await exhaust(first)
    extended = (
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            resumes_event_id=first.event_id,
            authorization_kind="extended_attempt",
        )
    )[0]
    await exhaust(extended)

    with pytest.raises(R7RecoveryError, match="recovery_attempts_exhausted"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            resumes_event_id=extended.event_id,
            authorization_kind="extended_attempt",
        )
