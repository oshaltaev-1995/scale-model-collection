"""R7G.2 RED regressions for current facts, grant use and effect fences."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7f_review import _processed_candidate
from tests.integration.test_r7g1_recovery import (
    _authority_counts,
    _authorize,
    _owner_context,
)
from tests.integration.test_r7g_recovery import (
    ObservedMemoryStorage,
    _fixture,
    _manifest,
    _reject_and_finish_parent,
)

from scale_model_collection import r7_recovery as recovery_module
from scale_model_collection.auth import AuthenticatedContext
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    JobStatus,
    Session,
)
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7CompensationAuthorization,
    R7OwnerRecoveryGrant,
)
from scale_model_collection.r7_recovery import R7RecoveryError, R7RecoveryService
from scale_model_collection.security import utcnow
from scale_model_collection.storage import S3ObjectStorage, StorageError

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration


async def test_non_versioned_s3_never_deletes_a_post_seal_replacement() -> None:
    class BarrierS3Storage(S3ObjectStorage):
        def __init__(self) -> None:
            self._bucket = "r7g2-test"  # noqa: S105 - synthetic non-secret bucket name
            self.current = b"authorized-bytes"
            self.deleted = False

        async def _call(self, method: str, **kwargs):  # type: ignore[no-untyped-def]
            del kwargs
            if method == "copy_object":
                self.current = b"replacement-after-copy"
                return {"CopyObjectResult": {"ETag": "authorized-etag"}}
            if method == "delete_object":
                self.deleted = True
                self.current = b""
                return {}
            raise AssertionError(method)

    storage = BarrierS3Storage()
    with pytest.raises(StorageError):
        await storage.delete_if_version(
            key="r7g2/exact-object.webp",
            etag="authorized-etag",
            version_id=None,
        )
    assert storage.current == b"authorized-bytes"
    assert storage.deleted is False


async def _fresh_owner_context(database, owner_id: UUID) -> AuthenticatedContext:  # type: ignore[no-untyped-def]
    now = utcnow()
    stored = Session(
        user_id=owner_id,
        token_hash=uuid4().bytes + uuid4().bytes,
        csrf_hash=uuid4().bytes + uuid4().bytes,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=2),
    )
    async with database.sessions.begin() as session:
        session.add(stored)
    async with database.sessions() as session:
        owner = await session.get(recovery_module.User, owner_id)
        assert owner is not None
        return AuthenticatedContext(owner, stored, "r7g2-fresh-session-token")


async def _two_subject_manifest(database):  # type: ignore[no-untyped-def]
    storage = ObservedMemoryStorage()
    first = await _processed_candidate(database, storage=storage)
    await _reject_and_finish_parent(database, first)
    second = await _processed_candidate(
        database,
        storage=storage,
        settings=first.settings,
        owner_id=first.owner_id,
    )
    await _reject_and_finish_parent(database, second)
    first_manifest = await _manifest(database, first)
    second_manifest = await _manifest(database, second)
    manifest = {
        **first_manifest,
        "idempotency_key": str(uuid4()),
        "subjects": [first_manifest["subjects"][0], second_manifest["subjects"][0]],  # type: ignore[index]
    }
    service = R7RecoveryService(database.sessions, storage, first.settings)
    return first, second, storage, service, manifest


async def _two_subject_operation(database):  # type: ignore[no-untyped-def]
    first, second, storage, service, manifest = await _two_subject_manifest(database)
    initial = await _authorize(database, service, manifest, first.owner_id)
    async with database.sessions() as session:
        initial_by_registration = {}
        for result in initial:
            event = await session.get(R7CleanupEvent, result.event_id)
            assert event is not None
            initial_by_registration[event.candidate_registration_id] = result
    return first, second, storage, service, manifest, initial, initial_by_registration


async def _update_evidence_row(
    database,
    *,
    table: str,
    statement: str,
    parameters: dict[str, object],
) -> None:  # type: ignore[no-untyped-def]
    """Model an independently changed sealed fact without weakening production triggers."""

    async with database.engine.begin() as connection:
        await connection.execute(text(f"ALTER TABLE {table} DISABLE TRIGGER USER"))  # noqa: S608
        await connection.execute(text(statement), parameters)
        await connection.execute(text(f"ALTER TABLE {table} ENABLE TRIGGER USER"))  # noqa: S608


@pytest.mark.parametrize(
    "changed_fact",
    [
        "item_facts",
        "item_merge",
        "job_state",
        "subject_identity",
        "registration_state",
        "packet",
        "source_reference",
        "rights",
        "technical_qa",
        "factual_qa",
        "external_result",
        "media_ownership",
        "product_effect",
    ],
)
async def test_resume_revalidates_each_current_safety_fact_before_new_authority(
    r7_database,
    changed_fact: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    initial = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    context = await _owner_context(r7_database, fixture.owner_id)
    await service.cancel_authenticated(
        event_id=initial.event_id,
        event_kind=initial.event_kind,
        authenticated_owner=context,
        idempotency_key=uuid4(),
        nonce=uuid4(),
    )
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id=f"r7g2-current-{changed_fact}",
    )
    assert await worker.run_once() is True

    if changed_fact == "item_facts":
        async with r7_database.sessions.begin() as session:
            item = await session.get(CatalogueItem, fixture.item_id, with_for_update=True)
            assert item is not None
            item.name = "Changed after prior recovery authorization"
    elif changed_fact == "item_merge":
        async with r7_database.sessions.begin() as session:
            item = await session.get(CatalogueItem, fixture.item_id, with_for_update=True)
            assert item is not None
            survivor = CatalogueItem(
                manufacturer_id=item.manufacturer_id,
                name=f"Synthetic survivor {uuid4()}",
                normalized_name=f"synthetic-survivor-{uuid4()}",
                editorial_state="draft",
            )
            session.add(survivor)
            await session.flush([survivor])
            item.merged_into_id = survivor.id
            item.merged_at = await session.scalar(select(func.clock_timestamp()))
    elif changed_fact == "job_state":
        await _update_evidence_row(
            r7_database,
            table="r7_media_recovery_jobs",
            statement="UPDATE r7_media_recovery_jobs SET state = 'running' WHERE id = :row_id",
            parameters={"row_id": fixture.job_id},
        )
    elif changed_fact == "subject_identity":
        await _update_evidence_row(
            r7_database,
            table="r7_subject_identity_versions",
            statement=(
                "UPDATE r7_subject_identity_versions SET normalized_identity = "
                "normalized_identity || ' changed' WHERE id = :row_id"
            ),
            parameters={"row_id": fixture.subject_id},
        )
    elif changed_fact == "registration_state":
        await _update_evidence_row(
            r7_database,
            table="r7_candidate_registration_operations",
            statement=(
                "UPDATE r7_candidate_registration_operations SET state = 'cleanup_required', "
                "catalogue_media_id = NULL WHERE id = :row_id"
            ),
            parameters={"row_id": fixture.registration_id},
        )
    elif changed_fact == "packet":
        await _update_evidence_row(
            r7_database,
            table="r7_generation_packets",
            statement=(
                "UPDATE r7_generation_packets SET packet_checksum = digest('changed', 'sha256') "
                "WHERE id = :row_id"
            ),
            parameters={"row_id": fixture.packet_id},
        )
    elif changed_fact == "source_reference":
        await _update_evidence_row(
            r7_database,
            table="r7_source_reference_versions",
            statement=(
                "UPDATE r7_source_reference_versions SET reference_record_checksum = "
                "digest('changed', 'sha256') WHERE id = ("
                "SELECT source_reference_version_id FROM r7_generation_packet_references "
                "WHERE packet_id = :packet_id ORDER BY ordinal LIMIT 1)"
            ),
            parameters={"packet_id": fixture.packet_id},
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
            parameters={"packet_id": fixture.packet_id},
        )
    elif changed_fact == "technical_qa":
        await _update_evidence_row(
            r7_database,
            table="r7_technical_qa_results",
            statement="UPDATE r7_technical_qa_results SET outcome = 'fail' WHERE id = :row_id",
            parameters={"row_id": fixture.technical_id},
        )
    elif changed_fact == "factual_qa":
        await _update_evidence_row(
            r7_database,
            table="r7_factual_visual_qa_results",
            statement=(
                "UPDATE r7_factual_visual_qa_results SET outcome = 'fail' WHERE id = :row_id"
            ),
            parameters={"row_id": fixture.factual_id},
        )
    elif changed_fact == "external_result":
        await _update_evidence_row(
            r7_database,
            table="r7_external_result_receipts",
            statement="UPDATE r7_external_result_receipts SET state = 'failed' WHERE id = :row_id",
            parameters={"row_id": fixture.result_id},
        )
    elif changed_fact == "media_ownership":
        await _update_evidence_row(
            r7_database,
            table="catalogue_media",
            statement=(
                "UPDATE catalogue_media SET original_storage_key = original_storage_key || "
                "'-changed' WHERE id = :row_id"
            ),
            parameters={"row_id": fixture.media_id},
        )
    else:
        async with r7_database.sessions.begin() as session:
            media = await session.get(CatalogueMedia, fixture.media_id)
            assert media is not None and media.content_sha256 is not None
            session.add(
                CatalogueItemMediaSelection(
                    catalogue_item_id=fixture.item_id,
                    catalogue_media_id=fixture.media_id,
                    content_sha256=media.content_sha256,
                    selection_fingerprint=b"p" * 32,
                    source="factory",
                    selected_by_user_id=fixture.owner_id,
                )
            )

    baseline = await _authority_counts(r7_database)
    before_objects = dict(storage.objects)
    storage.clear_observations()
    with pytest.raises(R7RecoveryError):
        await service.issue_owner_grant(
            manifest,
            authenticated_owner=context,
            action="resume",
            nonce=uuid4(),
            prior_event_map={fixture.registration_id: initial.event_id},
        )
    assert await _authority_counts(r7_database) == baseline
    assert storage.objects == before_objects
    assert storage.mutations == []


async def test_resume_keeps_original_manifest_and_selects_only_explicit_prior(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    (
        first,
        _second,
        _storage,
        service,
        manifest,
        initial,
        initial_by_registration,
    ) = await _two_subject_operation(r7_database)
    first_initial = initial_by_registration[first.registration_id]
    await service.cancel_authenticated(
        event_id=first_initial.event_id,
        event_kind=first_initial.event_kind,
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        idempotency_key=uuid4(),
        nonce=uuid4(),
    )
    worker = Worker(
        r7_database.sessions,
        first.settings,
        NullEmail(),
        _storage,
        worker_id="r7g2-original-manifest-worker",
    )
    assert await worker.run_once() is True
    assert await worker.run_once() is True

    nonce = uuid4()
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        action="resume",
        nonce=nonce,
        prior_event_map={first.registration_id: first_initial.event_id},
    )
    assert grant.subject_count == 1
    resumed = await service.authorize(
        manifest,
        owner_user_id=first.owner_id,
        authorization_kind="resume",
        owner_grant_id=grant.grant_id,
        nonce=nonce,
    )
    assert len(resumed) == 1
    assert resumed[0].event_id not in {result.event_id for result in initial}


async def test_multi_subject_resume_revalidates_current_facts_atomically(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    (
        first,
        second,
        _storage,
        service,
        manifest,
        initial,
        initial_by_registration,
    ) = await _two_subject_operation(r7_database)
    context = await _owner_context(r7_database, first.owner_id)
    for result in initial:
        await service.cancel_authenticated(
            event_id=result.event_id,
            event_kind=result.event_kind,
            authenticated_owner=context,
            idempotency_key=uuid4(),
            nonce=uuid4(),
        )
    worker = Worker(
        r7_database.sessions,
        first.settings,
        NullEmail(),
        _storage,
        worker_id="r7g2-stale-facts-worker",
    )
    assert await worker.run_once() is True
    assert await worker.run_once() is True
    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, second.item_id, with_for_update=True)
        assert item is not None
        item.name = "changed-after-prior-authorization"
    baseline = await _authority_counts(r7_database)
    with pytest.raises(R7RecoveryError, match="item_facts_stale|manifest_facts_stale"):
        await service.issue_owner_grant(
            manifest,
            authenticated_owner=context,
            action="resume",
            nonce=uuid4(),
            prior_event_map={
                first.registration_id: initial_by_registration[first.registration_id].event_id,
                second.registration_id: initial_by_registration[second.registration_id].event_id,
            },
        )
    assert await _authority_counts(r7_database) == baseline


async def test_invalidated_unconsumed_grant_can_be_reissued_but_not_reused(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    old_context = await _owner_context(r7_database, fixture.owner_id)
    old_nonce = uuid4()
    old_grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=old_context,
        action="execute",
        nonce=old_nonce,
    )
    async with r7_database.sessions.begin() as session:
        stored = await session.get(Session, old_context.session.id, with_for_update=True)
        assert stored is not None
        stored.revoked_at = await session.scalar(select(func.clock_timestamp()))
    fresh_context = await _fresh_owner_context(r7_database, fixture.owner_id)
    fresh_nonce = uuid4()
    fresh_grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=fresh_context,
        action="execute",
        nonce=fresh_nonce,
    )
    assert fresh_grant.grant_id != old_grant.grant_id
    with pytest.raises(R7RecoveryError, match="owner_grant_stale"):
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            owner_grant_id=old_grant.grant_id,
            nonce=old_nonce,
        )
    authorized = await service.authorize(
        manifest,
        owner_user_id=fixture.owner_id,
        owner_grant_id=fresh_grant.grant_id,
        nonce=fresh_nonce,
    )
    assert len(authorized) == 1


async def test_direct_sql_cannot_consume_grant_without_exact_authorization_set(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=uuid4(),
    )
    async with r7_database.sessions.begin() as session:
        stored_session = await session.get(Session, context.session.id, with_for_update=True)
        assert stored_session is not None
        stored_session.revoked_at = await session.scalar(select(func.clock_timestamp()))
    with pytest.raises(DBAPIError):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE r7_owner_recovery_grants SET state = 'consumed', "
                    "consumed_at = clock_timestamp(), result_fingerprint = digest('forged', 'sha256') "
                    "WHERE id = :grant_id"
                ),
                {"grant_id": grant.grant_id},
            )
    async with r7_database.sessions() as session:
        stored = await session.get(R7OwnerRecoveryGrant, grant.grant_id)
        assert stored is not None and stored.state == "issued"
        assert (
            await session.scalar(select(func.count()).select_from(R7CompensationAuthorization)) == 0
        )


@pytest.mark.parametrize(
    "invalidity",
    [
        "revoked_session",
        "idle_expired",
        "absolute_expired",
        "grant_expired",
        "inactive_owner",
        "deleted_owner",
        "owner_role_removed",
    ],
)
async def test_postgresql_revalidates_session_grant_and_owner_on_consumption(
    r7_database,
    invalidity: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=uuid4(),
    )
    async with r7_database.sessions.begin() as session:
        database_now = await session.scalar(select(func.clock_timestamp()))
        assert database_now is not None
        stored_session = await session.get(Session, context.session.id, with_for_update=True)
        owner = await session.get(recovery_module.User, fixture.owner_id, with_for_update=True)
        assert stored_session is not None and owner is not None
        if invalidity == "revoked_session":
            stored_session.revoked_at = database_now
        elif invalidity == "idle_expired":
            stored_session.idle_expires_at = database_now - timedelta(seconds=1)
        elif invalidity == "absolute_expired":
            stored_session.absolute_expires_at = database_now - timedelta(seconds=1)
        elif invalidity == "inactive_owner":
            owner.status = "disabled"
        elif invalidity == "deleted_owner":
            owner.deleted_at = database_now
        elif invalidity == "owner_role_removed":
            owner.is_owner_admin = False
    if invalidity == "grant_expired":
        await _update_evidence_row(
            r7_database,
            table="r7_owner_recovery_grants",
            statement=(
                "UPDATE r7_owner_recovery_grants SET expires_at = clock_timestamp() - "
                "interval '1 second' WHERE id = :row_id"
            ),
            parameters={"row_id": grant.grant_id},
        )
    with pytest.raises(DBAPIError, match="Owner recovery grant transition is invalid"):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE r7_owner_recovery_grants SET state = 'consumed', "
                    "consumed_at = clock_timestamp(), "
                    "result_fingerprint = digest('forged', 'sha256') WHERE id = :grant_id"
                ),
                {"grant_id": grant.grant_id},
            )


async def test_direct_sql_rejects_partial_multi_subject_grant_consumption(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    first, _second, _storage, service, manifest = await _two_subject_manifest(r7_database)
    nonce = uuid4()
    grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=await _owner_context(r7_database, first.owner_id),
        action="execute",
        nonce=nonce,
    )
    assert grant.subject_count == 2
    with pytest.raises(DBAPIError, match="authorization set is incomplete"):
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE r7_owner_recovery_grants SET state = 'consumed', "
                    "consumed_at = clock_timestamp(), "
                    "result_fingerprint = "
                    "r7_owner_grant_result_fingerprint(id, result_identity_map) "
                    "WHERE id = :grant_id"
                ),
                {"grant_id": grant.grant_id},
            )


async def test_direct_sql_rejects_authorization_while_exact_grant_is_issued(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    context = await _owner_context(r7_database, fixture.owner_id)
    first_nonce, second_nonce = uuid4(), uuid4()
    first_grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=first_nonce,
    )
    issued_grant = await service.issue_owner_grant(
        manifest,
        authenticated_owner=context,
        action="execute",
        nonce=second_nonce,
    )
    authorized = (
        await service.authorize(
            manifest,
            owner_user_id=fixture.owner_id,
            authorization_kind="execute",
            owner_grant_id=first_grant.grant_id,
            nonce=first_nonce,
        )
    )[0]
    async with r7_database.sessions() as session:
        issued = await session.get(R7OwnerRecoveryGrant, issued_grant.grant_id)
        assert issued is not None and issued.state == "issued"
    with pytest.raises(DBAPIError, match="compensation authorization is invalid"):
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
                        authorization_reference, id, schema_version, created_by_actor_id,
                        audit_correlation_id
                    )
                    SELECT cleanup_event_id, rollback_event_id, owner_user_id,
                           authorization_kind, :issued_grant_id, prior_event_id,
                           :new_id, manifest_version, manifest_fingerprint,
                           facts_fingerprint, target_manifest_fingerprint,
                           processor_compatibility_fingerprint, subject_facts_fingerprint,
                           chain_id, chain_attempt_offset, chain_attempt_limit,
                           authorization_reference, :new_id, schema_version,
                           :issued_actor_id, :issued_correlation_id
                      FROM r7_compensation_authorizations WHERE id = :authorization_id
                    """
                ),
                {
                    "authorization_id": authorized.authorization_id,
                    "issued_actor_id": issued.owner_actor_id,
                    "issued_correlation_id": issued.audit_correlation_id,
                    "issued_grant_id": issued.id,
                    "new_id": uuid4(),
                },
            )


async def test_worker_rejects_authorization_if_its_grant_is_not_consumed(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    authorized = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions() as session:
        authorization = await session.get(R7CompensationAuthorization, authorized.authorization_id)
        assert authorization is not None
        grant_id = authorization.owner_grant_id
    await _update_evidence_row(
        r7_database,
        table="r7_owner_recovery_grants",
        statement=(
            "UPDATE r7_owner_recovery_grants SET state = 'issued', consumed_at = NULL, "
            "result_fingerprint = NULL WHERE id = :row_id"
        ),
        parameters={"row_id": grant_id},
    )
    before = dict(storage.objects)
    storage.clear_observations()
    worker = Worker(
        r7_database.sessions,
        fixture.settings,
        NullEmail(),
        storage,
        worker_id="r7g2-issued-grant-worker",
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        background = await session.get(BackgroundJob, authorized.background_job_id)
        assert background is not None and background.status == JobStatus.DEAD
        assert background.last_error_summary == "recovery_grant_not_consumed"
    assert storage.objects == before
    assert storage.mutations == []


async def test_database_clock_fences_expired_lease_when_app_clock_is_behind(
    r7_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    token = uuid4()
    async with r7_database.sessions.begin() as session:
        db_now = await session.scalar(select(func.clock_timestamp()))
        assert db_now is not None
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == event.background_job_id)
            .values(
                status=JobStatus.RUNNING,
                lease_owner="r7g2-db-clock-worker",
                lease_token=token,
                lease_expires_at=db_now - timedelta(seconds=1),
            )
        )
    monkeypatch.setattr(
        recovery_module,
        "utcnow",
        lambda: db_now - timedelta(hours=1),
        raising=False,
    )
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
            worker_id="r7g2-db-clock-worker",
            lease_token=token,
        )
    assert storage.objects == before
    assert storage.mutations == []


@pytest.mark.parametrize("terminal_state", ["completed", "partial", "failed", "cancelled"])
async def test_first_new_cancellation_against_terminal_work_creates_nothing(
    r7_database,
    terminal_state: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    async with r7_database.sessions.begin() as session:
        stored = await session.get(R7CleanupEvent, event.event_id, with_for_update=True)
        assert stored is not None
        await session.execute(text("ALTER TABLE r7_cleanup_events DISABLE TRIGGER USER"))
        stored.state = terminal_state
        if terminal_state in {"completed", "partial", "failed"}:
            stored.residual_count = 0 if terminal_state == "completed" else 1
            stored.result_fingerprint = b"r" * 32
        if terminal_state in {"partial", "failed"}:
            stored.failure_code = "recovery_attempts_exhausted"
        await session.flush()
        await session.execute(text("ALTER TABLE r7_cleanup_events ENABLE TRIGGER USER"))
    baseline = await _authority_counts(r7_database)
    with pytest.raises(R7RecoveryError, match="cancellation_state_conflict"):
        await service.cancel_authenticated(
            event_id=event.event_id,
            event_kind=event.event_kind,
            authenticated_owner=await _owner_context(r7_database, fixture.owner_id),
            idempotency_key=uuid4(),
            nonce=uuid4(),
        )
    assert await _authority_counts(r7_database) == baseline


async def test_postgresql_rejects_new_cancellation_authority_after_terminalization(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture, storage, manifest = await _fixture(r7_database)
    service = R7RecoveryService(r7_database.sessions, storage, fixture.settings)
    event = (await _authorize(r7_database, service, manifest, fixture.owner_id))[0]
    await service.cancel_authenticated(
        event_id=event.event_id,
        event_kind=event.event_kind,
        authenticated_owner=await _owner_context(r7_database, fixture.owner_id),
        idempotency_key=uuid4(),
        nonce=uuid4(),
    )
    await _update_evidence_row(
        r7_database,
        table="r7_cleanup_events",
        statement=(
            "UPDATE r7_cleanup_events SET state = 'completed', residual_count = 0, "
            "result_fingerprint = digest('terminal', 'sha256') WHERE id = :row_id"
        ),
        parameters={"row_id": event.event_id},
    )
    async with r7_database.sessions() as session:
        cancellation_id = await session.scalar(
            select(R7CompensationAuthorization.id).where(
                R7CompensationAuthorization.cleanup_event_id == event.event_id,
                R7CompensationAuthorization.authorization_kind == "cancel",
            )
        )
        assert cancellation_id is not None
    with pytest.raises(DBAPIError, match="cancellation authorization parity is invalid"):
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
                        authorization_reference, id, schema_version, created_by_actor_id,
                        audit_correlation_id
                    )
                    SELECT cleanup_event_id, rollback_event_id, owner_user_id,
                           authorization_kind, owner_grant_id, prior_event_id,
                           :new_id, manifest_version, manifest_fingerprint,
                           facts_fingerprint, target_manifest_fingerprint,
                           processor_compatibility_fingerprint, subject_facts_fingerprint,
                           chain_id, chain_attempt_offset, chain_attempt_limit,
                           authorization_reference, :new_id, schema_version,
                           created_by_actor_id, audit_correlation_id
                      FROM r7_compensation_authorizations WHERE id = :authorization_id
                    """
                ),
                {"authorization_id": cancellation_id, "new_id": uuid4()},
            )
