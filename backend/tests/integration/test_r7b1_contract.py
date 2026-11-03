"""PostgreSQL RED/final contract checks for the R7B.1 corrective closeout."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.database import Database
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7OperationKind,
    canonical_reference_record_checksum,
)
from scale_model_collection.r7_models import (
    R7CleanupEvent,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
)

R7_TABLES = (
    "r7_compensation_targets",
    "r7_compensation_authorizations",
    "r7_rollback_events",
    "r7_reviewer_recommendations",
    "r7_cleanup_events",
    "r7_correction_requests",
    "r7_candidate_registration_operations",
    "r7_technical_qa_results",
    "r7_factual_visual_qa_results",
    "r7_external_result_receipts",
    "r7_render_handoffs",
    "r7_generation_packet_references",
    "r7_rights_dispositions",
    "r7_render_attempts",
    "r7_source_reference_versions",
    "r7_generation_packets",
    "r7_subject_identity_versions",
    "r7_state_transition_audits",
    "r7_media_recovery_jobs",
    "r7_operation_actors",
)


@pytest.fixture
async def r7b1_database() -> AsyncIterator[Database]:
    database = Database(isolated_database_url())
    truncate = text(
        "TRUNCATE "
        + ", ".join(R7_TABLES)
        + ", background_jobs, audit_events, catalogue_illustration_jobs, catalogue_media, "
        "catalogue_items, catalogue_manufacturers, collections, users RESTART IDENTITY CASCADE"
    )
    async with database.engine.begin() as connection:
        await connection.execute(truncate)
    try:
        yield database
    finally:
        async with database.engine.begin() as connection:
            await connection.execute(truncate)
            residual = await connection.scalar(
                text(
                    "SELECT (SELECT count(*) FROM r7_media_recovery_jobs) + "
                    "(SELECT count(*) FROM r7_operation_actors) + "
                    "(SELECT count(*) FROM r7_source_reference_versions)"
                )
            )
            assert residual == 0
        await database.dispose()


async def _owner_and_item(database: Database) -> tuple[UUID, UUID]:
    owner_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_owner_admin, "
                "is_catalogue_reviewer) VALUES "
                "(:owner, :collection, :email, 'hash', 'en', 'EUR', 'active', true, true)"
            ),
            {
                "owner": owner_id,
                "collection": collection_id,
                "email": f"r7b1-owner-{owner_id}@example.test",
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:collection, :owner, 'R7B.1 synthetic', :slug, true)"
            ),
            {"owner": owner_id, "collection": collection_id, "slug": f"r7b1-{owner_id}"},
        )
    async with database.sessions.begin() as session:
        mutations = CatalogueMutationService(session)
        manufacturer = await mutations.create_manufacturer(f"R7B.1 maker {uuid4()}")
        item = await mutations.create_item(
            manufacturer_id=manufacturer.id,
            name=f"R7B.1 synthetic item {uuid4()}",
        )
    return owner_id, item.id


async def _actor(
    database: Database,
    *,
    actor_kind: R7ActorKind,
    authority_kind: R7AuthorityKind,
    operation_kind: R7OperationKind,
    user_id: UUID | None = None,
    identity: str | None = None,
) -> R7OperationActor:
    async with database.sessions.begin() as session:
        actor = R7OperationActor(
            actor_kind=actor_kind,
            authority_kind=authority_kind,
            user_id=user_id,
            non_user_identity=identity,
            operation_kind=operation_kind,
            audit_correlation_id=uuid4(),
        )
        session.add(actor)
        await session.flush([actor])
    return actor


def _job(
    *,
    owner_id: UUID,
    item_id: UUID,
    actor_id: UUID,
    state: str = "draft",
) -> R7MediaRecoveryJob:
    return R7MediaRecoveryJob(
        catalogue_item_id=item_id,
        authorized_owner_user_id=owner_id,
        idempotency_key=uuid4(),
        manifest_version="r7b1-red-v1",
        manifest_fingerprint=b"m" * 32,
        authorization_reference=f"owner-intent:{owner_id}",
        authorization_fingerprint=b"a" * 32,
        expected_item_facts_fingerprint=b"i" * 32,
        attempt_ceiling=3,
        state=state,
        request_fingerprint=b"q" * 32,
        created_by_actor_id=actor_id,
        audit_correlation_id=uuid4(),
    )


@pytest.mark.integration
async def test_r7b1_red_direct_terminal_insert_is_rejected(
    r7b1_database: Database,
) -> None:
    owner_id, item_id = await _owner_and_item(r7b1_database)
    actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )

    with pytest.raises(IntegrityError, match="initial state"):
        async with r7b1_database.sessions.begin() as session:
            session.add(
                _job(owner_id=owner_id, item_id=item_id, actor_id=actor.id, state="completed")
            )
            await session.flush()


@pytest.mark.integration
async def test_r7b1_red_terminal_outcome_fields_are_written_atomically(
    r7b1_database: Database,
) -> None:
    owner_id, item_id = await _owner_and_item(r7b1_database)
    create_actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    recovery_actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.SYSTEM_RECOVERY,
        authority_kind=R7AuthorityKind.SYSTEM_RECOVERY,
        operation_kind=R7OperationKind.CLEANUP_TRANSITION,
        identity="r7-recovery",
    )
    owner_transition_actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    async with r7b1_database.sessions.begin() as session:
        job = _job(owner_id=owner_id, item_id=item_id, actor_id=create_actor.id)
        session.add(job)
        await session.flush([job])
        for version, current, target in (
            (1, "draft", "ready"),
            (2, "ready", "cancel_requested"),
        ):
            await session.execute(
                update(R7MediaRecoveryJob)
                .where(R7MediaRecoveryJob.id == job.id)
                .values(
                    state=target,
                    lock_version=version + 1,
                    last_transition_actor_id=owner_transition_actor.id,
                    last_audit_correlation_id=uuid4(),
                    last_transition_idempotency_key=uuid4(),
                    last_transition_fingerprint=bytes([version]) * 32,
                    last_transition_from_state=current,
                    last_transition_at=datetime.now(UTC),
                )
            )
        cleanup = R7CleanupEvent(
            job_id=job.id,
            candidate_registration_id=None,
            idempotency_key=uuid4(),
            target_manifest_fingerprint=b"t" * 32,
            target_count=1,
            reason_code="red_contract",
            state="planned",
            request_fingerprint=b"r" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=recovery_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(cleanup)
        await session.flush([cleanup])

        await session.execute(
            update(R7CleanupEvent)
            .where(R7CleanupEvent.id == cleanup.id)
            .values(
                state="executing",
                lock_version=2,
                last_transition_actor_id=recovery_actor.id,
                last_audit_correlation_id=uuid4(),
                last_transition_idempotency_key=uuid4(),
                last_transition_fingerprint=b"1" * 32,
                last_transition_from_state="planned",
                last_transition_at=datetime.now(UTC),
            )
        )
        await session.execute(
            update(R7CleanupEvent)
            .where(R7CleanupEvent.id == cleanup.id)
            .values(
                state="completed",
                lock_version=3,
                result_fingerprint=b"o" * 32,
                residual_count=0,
                last_transition_actor_id=recovery_actor.id,
                last_audit_correlation_id=uuid4(),
                last_transition_idempotency_key=uuid4(),
                last_transition_fingerprint=b"2" * 32,
                last_transition_from_state="executing",
                last_transition_at=datetime.now(UTC),
            )
        )
        persisted = await session.get(R7CleanupEvent, cleanup.id)
        assert persisted is not None
        await session.refresh(persisted)
        assert persisted.state == "completed"
        assert persisted.result_fingerprint == b"o" * 32
        assert persisted.residual_count == 0


@pytest.mark.integration
async def test_r7b1_red_cross_job_subject_reference_is_rejected(
    r7b1_database: Database,
) -> None:
    owner_id, first_item_id = await _owner_and_item(r7b1_database)
    async with r7b1_database.sessions.begin() as session:
        mutations = CatalogueMutationService(session)
        manufacturer = await mutations.create_manufacturer(f"R7B.1 second maker {uuid4()}")
        second_item = await mutations.create_item(
            manufacturer_id=manufacturer.id,
            name=f"R7B.1 second item {uuid4()}",
        )
    create_actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SUBJECT_RECORD,
        user_id=owner_id,
    )
    source_actor = await _actor(
        r7b1_database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SOURCE_REFERENCE_RECORD,
        user_id=owner_id,
    )
    async with r7b1_database.sessions.begin() as session:
        first_job = _job(owner_id=owner_id, item_id=first_item_id, actor_id=create_actor.id)
        second_job = _job(owner_id=owner_id, item_id=second_item.id, actor_id=create_actor.id)
        session.add_all([first_job, second_job])
        await session.flush([first_job, second_job])
        subject = R7SubjectIdentityVersion(
            job_id=first_job.id,
            catalogue_item_id=first_item_id,
            version_number=1,
            normalized_identity="first subject",
            granularity="exact_modification",
            facts_fingerprint=b"f" * 32,
            identity_fingerprint=b"i" * 32,
            identity_json={"name": "first subject"},
            created_by_actor_id=actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])

        with pytest.raises(IntegrityError, match="lineage"):
            session.add(
                R7SourceReferenceVersion(
                    job_id=second_job.id,
                    subject_identity_version_id=subject.id,
                    reference_key="cross-job",
                    version_number=1,
                    source_identifier="https://example.test/Model",
                    source_type="url",
                    source_role="visual_verification_only",
                    author_publisher="Synthetic archive",
                    accessed_on=date(2026, 11, 1),
                    rights_metadata_json={"disposition": "allowed"},
                    restrictions_json=[],
                    reference_record_checksum=canonical_reference_record_checksum(
                        source_identifier="https://example.test/Model",
                        source_type="url",
                        source_role="visual_verification_only",
                        author_publisher="Synthetic archive",
                        accessed_on="2026-11-01",
                        rights_metadata={"disposition": "allowed"},
                        restrictions=[],
                        version=1,
                    ),
                    retained_asset_checksum=None,
                    retained_asset_allowed=False,
                    created_by_actor_id=source_actor.id,
                    audit_correlation_id=uuid4(),
                )
            )
            await session.flush()
