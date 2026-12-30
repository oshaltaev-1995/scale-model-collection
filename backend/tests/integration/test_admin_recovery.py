"""P7.15 purpose-built operator recovery coverage against isolated PostgreSQL."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url

from scale_model_collection import admin_recovery
from scale_model_collection.admin_recovery import (
    RecoveryRefusedError,
    RecoveryTargetError,
    UserSelector,
    change_invitation,
    change_role,
    clean_operator_label,
    clean_reason,
    inspect_account,
    inspect_job,
    recover_account_email,
    requeue_dead_email_job,
    revoke_restriction,
    revoke_sessions,
)
from scale_model_collection.auth import create_session, issue_verification
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    ClosedAlphaInvitation,
    Collection,
    CommunityPostingRestriction,
    EmailVerificationToken,
    JobStatus,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

TABLES = (
    "closed_alpha_invitations, audit_events, background_jobs, password_reset_tokens, "
    "email_verification_tokens, sessions, "
    "community_posting_restrictions, collections, users"
)


@pytest.fixture
async def recovery_context() -> AsyncIterator[tuple[Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl("https://example.invalid"),
        worker_id="p7-15-test",
    )
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    yield database, settings
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    await database.dispose()


async def _user(
    database: Database,
    *,
    email: str,
    status: UserStatus = UserStatus.ACTIVE,
    verified: bool = True,
    deleted: bool = False,
) -> User:
    user_id, collection_id = uuid4(), uuid4()
    user = User(
        id=user_id,
        default_collection_id=collection_id,
        email=email,
        password_hash="test-only-not-a-real-password-hash",
        email_verified_at=utcnow() if verified else None,
        preferred_locale="en",
        preferred_currency="EUR",
        status=status,
        deleted_at=utcnow() if deleted else None,
    )
    async with database.sessions.begin() as session:
        session.add(user)
        await session.flush()
        session.add(
            Collection(
                id=collection_id,
                owner_user_id=user_id,
                name="Recovery fixture",
                slug=f"recovery-{user_id.hex[:12]}",
                is_default=True,
            )
        )
    return user


async def _mutation_count(database: Database) -> tuple[int, int, int, int]:
    async with database.sessions() as session:
        return (
            int(await session.scalar(select(func.count()).select_from(AuditEvent)) or 0),
            int(await session.scalar(select(func.count()).select_from(BackgroundJob)) or 0),
            int(
                await session.scalar(select(func.count()).select_from(EmailVerificationToken)) or 0
            ),
            int(await session.scalar(select(func.count()).select_from(PasswordResetToken)) or 0),
        )


@pytest.mark.integration
async def test_exact_account_lookup_by_uuid_and_normalized_email_only(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, _ = recovery_context
    user = await _user(database, email="owner@example.com")
    async with database.sessions() as session:
        by_id = await inspect_account(session, selector=UserSelector(user_id=user.id))
        by_email = await inspect_account(
            session, selector=UserSelector(email="  OWNER@EXAMPLE.COM ")
        )
        assert by_id == by_email
        assert by_id["id"] == str(user.id)
        with pytest.raises(RecoveryTargetError):
            await inspect_account(session, selector=UserSelector(email="owner"))
        with pytest.raises(RecoveryTargetError):
            await inspect_account(session, selector=UserSelector(user_id=uuid4()))


@pytest.mark.integration
async def test_session_revocation_dry_run_confirmation_and_atomic_audit(
    recovery_context: tuple[Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, settings = recovery_context
    user = await _user(database, email="sessions@example.com")
    async with database.sessions.begin() as session:
        await create_session(user, session, settings)
        await create_session(user, session, settings)
    before = await _mutation_count(database)
    async with database.sessions.begin() as session:
        result = await revoke_sessions(
            session,
            selector=UserSelector(user_id=user.id),
            operator_label="operator.one",
            reason="Account owner reported a possible session compromise",
            dry_run=True,
            confirmation=None,
        )
    assert result["status"] == "eligible" and result["count"] == 2
    assert await _mutation_count(database) == before
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryTargetError):
            await revoke_sessions(
                session,
                selector=UserSelector(user_id=user.id),
                operator_label="operator.one",
                reason="Account owner reported a possible session compromise",
                dry_run=False,
                confirmation="wrong",
            )

    async def fail_audit(*_args: object, **_kwargs: object) -> AuditEvent:
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(admin_recovery, "_record_audit", fail_audit)
    with pytest.raises(RuntimeError, match="synthetic audit failure"):
        async with database.sessions.begin() as session:
            await revoke_sessions(
                session,
                selector=UserSelector(user_id=user.id),
                operator_label="operator.one",
                reason="Account owner reported a possible session compromise",
                dry_run=False,
                confirmation=f"RECOVER:{user.id}:revoke-sessions",
            )
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count()).select_from(Session).where(Session.revoked_at.is_(None))
                )
                or 0
            )
            == 2
        )
    monkeypatch.undo()
    async with database.sessions.begin() as session:
        result = await revoke_sessions(
            session,
            selector=UserSelector(user_id=user.id),
            operator_label="operator.one",
            reason="Account owner reported a possible session compromise",
            dry_run=False,
            confirmation=f"RECOVER:{user.id}:revoke-sessions",
        )
    assert result["status"] == "completed" and result["count"] == 2
    async with database.sessions() as session:
        sessions = (await session.scalars(select(Session))).all()
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "operator.account.sessions_revoked")
        )
    assert all(row.revoked_at is not None for row in sessions)
    assert event is not None
    assert event.metadata_json["after"] == {"active_session_count": 0}
    assert "token" not in str(event.metadata_json).casefold()


@pytest.mark.integration
async def test_verification_recovery_uses_normal_flow_without_token_disclosure(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="pending@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    async with database.sessions.begin() as session:
        original = await issue_verification(session, user=user, settings=settings)
    counts = await _mutation_count(database)
    async with database.sessions.begin() as session:
        dry = await recover_account_email(
            session,
            selector=UserSelector(email="pending@example.com"),
            kind="verification",
            settings=settings,
            operator_label="operator.one",
            reason="Verification delivery was not received",
            dry_run=True,
            confirmation=None,
        )
    assert dry["status"] == "eligible" and await _mutation_count(database) == counts
    async with database.sessions.begin() as session:
        result = await recover_account_email(
            session,
            selector=UserSelector(user_id=user.id),
            kind="verification",
            settings=settings,
            operator_label="operator.one",
            reason="Verification delivery was not received",
            dry_run=False,
            confirmation=f"RECOVER:{user.id}:resend-verification",
        )
    assert result["job_id"] != str(original.id)
    assert "token" not in str(result).casefold()
    async with database.sessions() as session:
        tokens = (await session.scalars(select(EmailVerificationToken))).all()
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "operator.account.verification_reissued")
        )
    assert len(tokens) == 2
    assert sum(token.invalidated_at is None for token in tokens) == 1
    assert event is not None and "token" not in str(event.metadata_json).casefold()


@pytest.mark.integration
async def test_email_enqueue_failure_rolls_back_token_and_audit(
    recovery_context: tuple[Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="enqueue-failure@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    before = await _mutation_count(database)

    async def fail_issue(*_args: object, **_kwargs: object) -> BackgroundJob:
        raise RuntimeError("synthetic enqueue failure")

    monkeypatch.setattr(admin_recovery, "issue_verification", fail_issue)
    with pytest.raises(RuntimeError, match="synthetic enqueue failure"):
        async with database.sessions.begin() as session:
            await recover_account_email(
                session,
                selector=UserSelector(user_id=user.id),
                kind="verification",
                settings=settings,
                operator_label="operator.one",
                reason="Verification delivery was not received",
                dry_run=False,
                confirmation=f"RECOVER:{user.id}:resend-verification",
            )
    assert await _mutation_count(database) == before


@pytest.mark.integration
async def test_verification_recovery_rejects_verified_and_deleted_accounts(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    verified = await _user(database, email="verified@example.com")
    deleted = await _user(
        database,
        email="deleted@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
        deleted=True,
    )
    for user in (verified, deleted):
        async with database.sessions.begin() as session:
            with pytest.raises(RecoveryRefusedError):
                await recover_account_email(
                    session,
                    selector=UserSelector(user_id=user.id),
                    kind="verification",
                    settings=settings,
                    operator_label="operator.one",
                    reason="Synthetic refusal check",
                    dry_run=True,
                    confirmation=None,
                )


@pytest.mark.integration
async def test_password_reset_recovery_invalidates_previous_and_rejects_unverified(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    active = await _user(database, email="reset@example.com")
    pending = await _user(
        database,
        email="unverified@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    for index in range(2):
        async with database.sessions.begin() as session:
            result = await recover_account_email(
                session,
                selector=UserSelector(user_id=active.id),
                kind="password-reset",
                settings=settings,
                operator_label="operator.one",
                reason=f"Reset email recovery request {index}",
                dry_run=False,
                confirmation=f"RECOVER:{active.id}:initiate-password-reset",
            )
        assert "token" not in str(result).casefold()
    async with database.sessions() as session:
        tokens = (await session.scalars(select(PasswordResetToken))).all()
    assert len(tokens) == 2
    assert sum(token.invalidated_at is None for token in tokens) == 1
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError):
            await recover_account_email(
                session,
                selector=UserSelector(user_id=pending.id),
                kind="password-reset",
                settings=settings,
                operator_label="operator.one",
                reason="Unverified account must be refused",
                dry_run=True,
                confirmation=None,
            )


@pytest.mark.integration
async def test_dead_email_requeue_creates_fresh_lineage_and_preserves_dead_evidence(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="dead-job@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    async with database.sessions.begin() as session:
        dead = await issue_verification(session, user=user, settings=settings)
        dead.status = JobStatus.DEAD
        dead.attempts = dead.max_attempts
        dead.completed_at = utcnow()
        dead.last_error_summary = "provider unavailable"
        dead.payload_encrypted = None
    async with database.sessions.begin() as session:
        dry = await requeue_dead_email_job(
            session,
            job_id=dead.id,
            settings=settings,
            operator_label="operator.one",
            reason="Provider issue was corrected",
            dry_run=True,
            confirmation=None,
        )
    assert dry["status"] == "eligible"
    async with database.sessions.begin() as session:
        result = await requeue_dead_email_job(
            session,
            job_id=dead.id,
            settings=settings,
            operator_label="operator.one",
            reason="Provider issue was corrected",
            dry_run=False,
            confirmation=f"RECOVER:{dead.id}:requeue-email",
        )
    replacement_id = UUID(str(result["replacement_job_id"]))
    async with database.sessions() as session:
        original = await session.get(BackgroundJob, dead.id)
        replacement = await session.get(BackgroundJob, replacement_id)
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "operator.job.requeued")
        )
    assert original is not None and original.status == JobStatus.DEAD
    assert replacement is not None and replacement.status == JobStatus.QUEUED
    assert replacement.attempts == 0 and replacement.max_attempts == settings.worker_max_attempts
    assert event is not None
    assert event.metadata_json["after"]["replacement_job_id"] == str(replacement_id)  # type: ignore[index]
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="already"):
            await requeue_dead_email_job(
                session,
                job_id=dead.id,
                settings=settings,
                operator_label="operator.two",
                reason="Duplicate recovery must be rejected",
                dry_run=False,
                confirmation=f"RECOVER:{dead.id}:requeue-email",
            )


@pytest.mark.integration
async def test_running_and_corrupt_jobs_cannot_be_force_requeued(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="job-refusal@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    async with database.sessions.begin() as session:
        running = await issue_verification(session, user=user, settings=settings)
        running.status = JobStatus.RUNNING
        running.lease_owner = "current-worker"
        running.lease_token = uuid4()
        running.lease_expires_at = utcnow() + timedelta(minutes=5)
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="only terminal"):
            await requeue_dead_email_job(
                session,
                job_id=running.id,
                settings=settings,
                operator_label="operator.one",
                reason="Running job must remain fenced",
                dry_run=True,
                confirmation=None,
            )
    async with database.sessions.begin() as session:
        current = await session.get(BackgroundJob, running.id)
        assert current is not None
        current.lease_expires_at = utcnow() - timedelta(seconds=1)
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="only terminal"):
            await requeue_dead_email_job(
                session,
                job_id=running.id,
                settings=settings,
                operator_label="operator.one",
                reason="Expired leases must use normal reclaim",
                dry_run=True,
                confirmation=None,
            )
    async with database.sessions.begin() as session:
        current = await session.get(BackgroundJob, running.id)
        assert current is not None
        current.status = JobStatus.DEAD
        current.completed_at = utcnow()
        current.last_error_summary = "invalid encrypted job payload"
        current.lease_owner = None
        current.lease_token = None
        current.lease_expires_at = None
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="corrupt"):
            await requeue_dead_email_job(
                session,
                job_id=running.id,
                settings=settings,
                operator_label="operator.one",
                reason="Corrupt payload must remain terminal",
                dry_run=True,
                confirmation=None,
            )


@pytest.mark.integration
async def test_role_repair_is_explicit_independent_and_audited(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, _ = recovery_context
    user = await _user(database, email="roles@example.com")
    async with database.sessions.begin() as session:
        await change_role(
            session,
            selector=UserSelector(user_id=user.id),
            role="closed_alpha_participant",
            grant=True,
            operator_label="operator.roles",
            reason="Approved participant access",
            dry_run=False,
            confirmation=f"RECOVER:{user.id}:grant-closed-alpha-participant",
        )
    async with database.sessions() as session:
        current = await session.get(User, user.id)
        events = (
            await session.scalars(
                select(AuditEvent).where(AuditEvent.resource_type == "role_assignment")
            )
        ).all()
    assert current is not None
    assert current.closed_alpha_participant and not current.can_administer_site
    assert [event.action for event in events] == ["operator.role.closed_alpha_participant_granted"]


@pytest.mark.parametrize("operation", ["grant", "revoke"])
def test_operator_cannot_assign_a_standalone_moderation_role(
    operation: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        admin_recovery._parser().parse_args(["roles", operation, "--role", "community_moderator"])
    assert exc.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


@pytest.mark.integration
async def test_owner_assignment_is_verified_explicit_atomic_and_audited(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, _ = recovery_context
    unverified = await _user(database, email="unverified-owner@example.com", verified=False)
    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="email-verified"):
            await change_role(
                session,
                selector=UserSelector(user_id=unverified.id),
                role="owner_admin",
                grant=True,
                operator_label="operator.owner",
                reason="Rejected unverified Owner assignment",
                dry_run=False,
                confirmation=f"RECOVER:{unverified.id}:grant-owner-admin",
            )

    owner = await _user(database, email="verified-owner@example.com")
    async with database.sessions.begin() as session:
        await change_role(
            session,
            selector=UserSelector(user_id=owner.id),
            role="owner_admin",
            grant=True,
            operator_label="operator.owner",
            reason="Owner identity verified out of band",
            dry_run=False,
            confirmation=f"RECOVER:{owner.id}:grant-owner-admin",
        )
    async with database.sessions() as session:
        current = await session.get(User, owner.id)
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "operator.role.owner_admin_granted")
        )
    assert current is not None and event is not None
    assert current.is_owner_admin
    assert current.closed_alpha_participant
    assert not current.is_catalogue_reviewer
    assert current.can_administer_site


@pytest.mark.integration
async def test_last_active_owner_cannot_be_revoked(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, _ = recovery_context
    owner = await _user(database, email="only-owner@example.com")
    async with database.sessions.begin() as session:
        current = await session.get(User, owner.id)
        assert current is not None
        current.is_owner_admin = True

    async with database.sessions.begin() as session:
        with pytest.raises(RecoveryRefusedError, match="last active Owner/Admin"):
            await change_role(
                session,
                selector=UserSelector(user_id=owner.id),
                role="owner_admin",
                grant=False,
                operator_label="operator.owner",
                reason="Must retain one active owner",
                dry_run=False,
                confirmation=f"RECOVER:{owner.id}:revoke-owner-admin",
            )

    second = await _user(database, email="second-owner@example.com")
    async with database.sessions.begin() as session:
        other = await session.get(User, second.id)
        assert other is not None
        other.is_owner_admin = True
    async with database.sessions.begin() as session:
        result = await change_role(
            session,
            selector=UserSelector(user_id=owner.id),
            role="owner_admin",
            grant=False,
            operator_label="operator.owner",
            reason="A second verified owner remains active",
            dry_run=False,
            confirmation=f"RECOVER:{owner.id}:revoke-owner-admin",
        )
    assert result["action"] == "revoke-owner-admin"


@pytest.mark.integration
async def test_invitation_allowlist_is_pseudonymized_explicit_and_audited(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    email = "controlled-alpha@example.com"
    async with database.sessions.begin() as session:
        eligible = await change_invitation(
            session,
            email=email,
            settings=settings,
            grant=True,
            operator_label="operator.alpha",
            reason="Controlled Closed Alpha account",
            dry_run=True,
            confirmation=None,
        )
    invitation_id = eligible["target_id"]
    async with database.sessions.begin() as session:
        completed = await change_invitation(
            session,
            email=email,
            settings=settings,
            grant=True,
            operator_label="operator.alpha",
            reason="Controlled Closed Alpha account",
            dry_run=False,
            confirmation=f"RECOVER:{invitation_id}:grant-closed-alpha-invitation",
        )
    async with database.sessions() as session:
        invitation = await session.scalar(select(ClosedAlphaInvitation))
        event = await session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "operator.closed_alpha.invitation_granted"
            )
        )
    assert completed["status"] == "completed"
    assert invitation is not None and event is not None
    assert invitation.email_digest != email
    assert email not in str(event.metadata_json)


@pytest.mark.integration
async def test_active_restriction_revoke_preserves_record_and_audits(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, _ = recovery_context
    user = await _user(database, email="restricted@example.com")
    restriction = CommunityPostingRestriction(
        id=uuid4(),
        user_id=user.id,
        imposed_by_user_id=None,
        source_discussion_report_id=None,
        reason="Synthetic active restriction",
        starts_at=utcnow(),
        expires_at=utcnow() + timedelta(days=1),
    )
    async with database.sessions.begin() as session:
        session.add(restriction)
    async with database.sessions.begin() as session:
        result = await revoke_restriction(
            session,
            restriction_id=restriction.id,
            operator_label="operator.moderation",
            reason="Restriction was imposed in error",
            dry_run=False,
            confirmation=f"RECOVER:{restriction.id}:revoke-restriction",
        )
    assert result["status"] == "completed"
    async with database.sessions() as session:
        current = await session.get(CommunityPostingRestriction, restriction.id)
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "operator.restriction.revoked")
        )
    assert current is not None and current.revoked_at is not None
    assert current.revoked_by_user_id is None
    assert event is not None and event.metadata_json["before"] == {"active": True}


@pytest.mark.integration
async def test_concurrent_dead_job_recovery_creates_one_replacement(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="concurrent@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    async with database.sessions.begin() as session:
        dead = await issue_verification(session, user=user, settings=settings)
        dead.status = JobStatus.DEAD
        dead.completed_at = utcnow()
        dead.last_error_summary = "provider unavailable"
        dead.payload_encrypted = None

    async def recover(operator: str) -> object:
        try:
            async with database.sessions.begin() as session:
                return await requeue_dead_email_job(
                    session,
                    job_id=dead.id,
                    settings=settings,
                    operator_label=operator,
                    reason="Concurrent recovery safety test",
                    dry_run=False,
                    confirmation=f"RECOVER:{dead.id}:requeue-email",
                )
        except RecoveryRefusedError as exc:
            return exc

    outcomes = await asyncio.gather(recover("operator.one"), recover("operator.two"))
    assert sum(isinstance(outcome, dict) for outcome in outcomes) == 1
    assert sum(isinstance(outcome, RecoveryRefusedError) for outcome in outcomes) == 1


def test_operator_and_reason_validation_reject_injection_and_log_forging() -> None:
    assert clean_operator_label("operator.one") == "operator.one"
    assert clean_reason("  Approved recovery  ") == "Approved recovery"
    for operator in ("operator;rm", "operator\nforged", "", "а" * 65):
        with pytest.raises(RecoveryTargetError):
            clean_operator_label(operator)
    for reason in ("", "line\nforged", "x" * 501, "bad\u0000reason"):
        with pytest.raises(RecoveryTargetError):
            clean_reason(reason)


@pytest.mark.integration
async def test_safe_job_inspection_never_returns_payload_or_lease_token(
    recovery_context: tuple[Database, Settings],
) -> None:
    database, settings = recovery_context
    user = await _user(
        database,
        email="inspect-job@example.com",
        status=UserStatus.PENDING_VERIFICATION,
        verified=False,
    )
    async with database.sessions.begin() as session:
        job = await issue_verification(session, user=user, settings=settings)
    async with database.sessions() as session:
        result = await inspect_job(session, job_id=job.id)
    assert set(result) == {"attempts", "completed_at", "id", "kind", "max_attempts", "status"}
    assert "payload" not in str(result).casefold()
    assert "lease" not in str(result).casefold()
