"""Purpose-built, host-only operator recovery commands for exceptional failures."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.auth import issue_password_reset, issue_verification
from scale_model_collection.closed_alpha import invitation_email_digest
from scale_model_collection.community_abuse import revoke_posting_restriction
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.email import ModerationNotice
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    ClosedAlphaInvitation,
    CommunityPostingRestriction,
    EmailVerificationToken,
    JobStatus,
    Notification,
    NotificationEmailDelivery,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.moderation_email import enqueue_moderation_email
from scale_model_collection.notification_email import NOTIFICATION_EMAIL_JOB_KIND
from scale_model_collection.security import encrypt_job_payload, normalize_email, utcnow

LOGGER = logging.getLogger("scale_model_collection.admin_recovery")
REASON_MAX_LENGTH = 500
OPERATOR_MAX_LENGTH = 64
_OPERATOR_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,63}\Z")

RecoveryRole = Literal[
    "community_moderator",
    "closed_alpha_participant",
    "owner_admin",
]


class RecoveryRefusedError(RuntimeError):
    """The target exists, but the requested recovery is unsafe or unnecessary."""


class RecoveryTargetError(RuntimeError):
    """The exact target or deterministic confirmation is invalid."""


@dataclass(frozen=True)
class UserSelector:
    user_id: UUID | None = None
    email: str | None = None


def clean_operator_label(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    if not _OPERATOR_PATTERN.fullmatch(normalized):
        raise RecoveryTargetError("operator label is invalid")
    return normalized


def clean_reason(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value).strip()
    if not normalized or len(normalized) > REASON_MAX_LENGTH:
        raise RecoveryTargetError("reason is invalid")
    if any(unicodedata.category(character).startswith("C") for character in normalized):
        raise RecoveryTargetError("reason is invalid")
    return normalized


def require_confirmation(*, supplied: str | None, target_id: UUID, action: str) -> None:
    expected = f"RECOVER:{target_id}:{action}"
    if supplied != expected:
        raise RecoveryTargetError(f"confirmation must equal {expected}")


async def _resolve_user(
    session: AsyncSession, *, selector: UserSelector, lock: bool = False
) -> User:
    if (selector.user_id is None) == (selector.email is None):
        raise RecoveryTargetError("supply exactly one exact user id or email")
    if selector.user_id is not None:
        statement = select(User).where(User.id == selector.user_id)
    else:
        try:
            email = normalize_email(selector.email or "")
        except ValueError as exc:
            raise RecoveryTargetError("email target is invalid") from exc
        statement = select(User).where(User.email == email)
    if lock:
        statement = statement.with_for_update()
    user = await session.scalar(statement)
    if user is None:
        raise RecoveryTargetError("exact user target was not found")
    return user


async def _active_session_count(session: AsyncSession, *, user_id: UUID) -> int:
    now = utcnow()
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Session)
            .where(
                Session.user_id == user_id,
                Session.revoked_at.is_(None),
                Session.idle_expires_at > now,
                Session.absolute_expires_at > now,
            )
        )
        or 0
    )


async def inspect_account(session: AsyncSession, *, selector: UserSelector) -> dict[str, object]:
    user = await _resolve_user(session, selector=selector)
    return {
        "active_sessions": await _active_session_count(session, user_id=user.id),
        "deleted": user.deleted_at is not None,
        "email": user.email,
        "email_verified": user.email_verified_at is not None,
        "id": str(user.id),
        "roles": {
            "community_moderator": user.is_community_moderator,
            "closed_alpha_participant": user.closed_alpha_participant,
            "owner_admin": user.is_owner_admin,
        },
        "status": str(user.status),
    }


async def _record_audit(
    session: AsyncSession,
    *,
    action: str,
    target_type: str,
    target_id: UUID,
    target_user_id: UUID | None,
    operator_label: str,
    reason: str,
    before: dict[str, object],
    after: dict[str, object],
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=None,
        target_user_id=target_user_id,
        action=action,
        resource_type=target_type,
        resource_id=target_id,
        request_id=None,
        metadata_json={
            "operator_label": operator_label,
            "reason": reason,
            "before": before,
            "after": after,
        },
    )
    session.add(event)
    await session.flush()
    return event


def _mutation_result(
    *, action: str, target_id: UUID, dry_run: bool, audit_id: UUID | None, **details: object
) -> dict[str, object]:
    return {
        "action": action,
        "audit_id": str(audit_id) if audit_id else None,
        "dry_run": dry_run,
        "status": "eligible" if dry_run else "completed",
        "target_id": str(target_id),
        **details,
    }


async def revoke_sessions(
    session: AsyncSession,
    *,
    selector: UserSelector,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    user = await _resolve_user(session, selector=selector, lock=not dry_run)
    count = await _active_session_count(session, user_id=user.id)
    if count == 0:
        raise RecoveryRefusedError("account has no active sessions")
    if dry_run:
        return _mutation_result(
            action="revoke-sessions", target_id=user.id, dry_run=True, audit_id=None, count=count
        )
    require_confirmation(supplied=confirmation, target_id=user.id, action="revoke-sessions")
    now = utcnow()
    await session.execute(
        update(Session)
        .where(Session.user_id == user.id, Session.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    event = await _record_audit(
        session,
        action="operator.account.sessions_revoked",
        target_type="user",
        target_id=user.id,
        target_user_id=user.id,
        operator_label=operator_label,
        reason=reason,
        before={"active_session_count": count},
        after={"active_session_count": 0},
    )
    return _mutation_result(
        action="revoke-sessions",
        target_id=user.id,
        dry_run=False,
        audit_id=event.id,
        count=count,
    )


def _require_recoverable_account(user: User, *, verification: bool) -> None:
    if user.deleted_at is not None:
        raise RecoveryRefusedError("deleted accounts cannot be recovered by this tool")
    if verification:
        if user.email_verified_at is not None or user.status != UserStatus.PENDING_VERIFICATION:
            raise RecoveryRefusedError("account is not eligible for verification recovery")
    elif user.status != UserStatus.ACTIVE or user.email_verified_at is None:
        raise RecoveryRefusedError("account is not eligible for password-reset recovery")


async def recover_account_email(
    session: AsyncSession,
    *,
    selector: UserSelector,
    kind: Literal["verification", "password-reset"],
    settings: Settings,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    user = await _resolve_user(session, selector=selector, lock=not dry_run)
    verification = kind == "verification"
    _require_recoverable_account(user, verification=verification)
    action = "resend-verification" if verification else "initiate-password-reset"
    if dry_run:
        return _mutation_result(action=action, target_id=user.id, dry_run=True, audit_id=None)
    require_confirmation(supplied=confirmation, target_id=user.id, action=action)
    job = (
        await issue_verification(session, user=user, settings=settings)
        if verification
        else await issue_password_reset(session, user=user, settings=settings)
    )
    event = await _record_audit(
        session,
        action=(
            "operator.account.verification_reissued"
            if verification
            else "operator.account.password_reset_issued"
        ),
        target_type="user",
        target_id=user.id,
        target_user_id=user.id,
        operator_label=operator_label,
        reason=reason,
        before={"email_verified": user.email_verified_at is not None, "status": str(user.status)},
        after={"durable_email_job_queued": True},
    )
    return _mutation_result(
        action=action,
        target_id=user.id,
        dry_run=False,
        audit_id=event.id,
        job_id=str(job.id),
    )


def _safe_job_state(job: BackgroundJob) -> dict[str, object]:
    return {
        "attempts": job.attempts,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "id": str(job.id),
        "kind": job.kind,
        "max_attempts": job.max_attempts,
        "status": str(job.status),
    }


async def inspect_job(session: AsyncSession, *, job_id: UUID) -> dict[str, object]:
    job = await session.get(BackgroundJob, job_id)
    if job is None:
        raise RecoveryTargetError("exact job target was not found")
    return _safe_job_state(job)


def _idempotency_uuid(job: BackgroundJob, prefix: str) -> UUID:
    expected = f"{prefix}:"
    if not job.idempotency_key.startswith(expected):
        raise RecoveryRefusedError("job intent cannot be reconstructed safely")
    try:
        return UUID(job.idempotency_key.removeprefix(expected))
    except ValueError as exc:
        raise RecoveryRefusedError("job intent cannot be reconstructed safely") from exc


async def _replacement_for_dead_email(
    session: AsyncSession, *, job: BackgroundJob, settings: Settings
) -> tuple[BackgroundJob, UUID | None]:
    if job.last_error_summary == "invalid encrypted job payload":
        raise RecoveryRefusedError("corrupt payload must not be requeued")
    if job.kind == "send_verification_email":
        token_id = _idempotency_uuid(job, "verify")
        verification_token = await session.get(EmailVerificationToken, token_id)
        if verification_token is None:
            raise RecoveryRefusedError("verification intent is no longer reconstructible")
        user = await session.get(User, verification_token.user_id)
        if user is None:
            raise RecoveryRefusedError("verification account no longer exists")
        _require_recoverable_account(user, verification=True)
        return await issue_verification(session, user=user, settings=settings), user.id
    if job.kind == "send_password_reset_email":
        token_id = _idempotency_uuid(job, "reset")
        reset_token = await session.get(PasswordResetToken, token_id)
        if reset_token is None:
            raise RecoveryRefusedError("password-reset intent is no longer reconstructible")
        user = await session.get(User, reset_token.user_id)
        if user is None:
            raise RecoveryRefusedError("password-reset account no longer exists")
        _require_recoverable_account(user, verification=False)
        return await issue_password_reset(session, user=user, settings=settings), user.id
    if job.kind == NOTIFICATION_EMAIL_JOB_KIND:
        notification_id = _idempotency_uuid(job, "notification")
        delivery = await session.scalar(
            select(NotificationEmailDelivery).where(
                NotificationEmailDelivery.notification_id == notification_id
            )
        )
        notification = await session.get(Notification, notification_id)
        if delivery is None or notification is None:
            raise RecoveryRefusedError("notification intent is no longer reconstructible")
        if delivery.sent_at is not None or delivery.suppressed_at is not None:
            raise RecoveryRefusedError("notification delivery is already terminal")
        new_id = uuid4()
        replacement = BackgroundJob(
            id=new_id,
            kind=NOTIFICATION_EMAIL_JOB_KIND,
            payload_encrypted=encrypt_job_payload(
                {"delivery_id": str(delivery.id)}, job_id=str(new_id), settings=settings
            ),
            idempotency_key=f"recovery:{job.id}",
            max_attempts=settings.worker_max_attempts,
            run_after=utcnow(),
        )
        session.add(replacement)
        await session.flush()
        return replacement, notification.recipient_user_id
    raise RecoveryRefusedError("job kind is not eligible for operator requeue")


async def _validate_dead_email_reconstructible(
    session: AsyncSession, *, job: BackgroundJob
) -> UUID | None:
    """Validate a dead email intent without creating tokens, jobs, or deliveries."""
    if job.last_error_summary == "invalid encrypted job payload":
        raise RecoveryRefusedError("corrupt payload must not be requeued")
    if job.kind == "send_verification_email":
        verification_token = await session.get(
            EmailVerificationToken, _idempotency_uuid(job, "verify")
        )
        if verification_token is None:
            raise RecoveryRefusedError("verification intent is no longer reconstructible")
        user = await session.get(User, verification_token.user_id)
        if user is None:
            raise RecoveryRefusedError("verification account no longer exists")
        _require_recoverable_account(user, verification=True)
        return user.id
    if job.kind == "send_password_reset_email":
        reset_token = await session.get(PasswordResetToken, _idempotency_uuid(job, "reset"))
        if reset_token is None:
            raise RecoveryRefusedError("password-reset intent is no longer reconstructible")
        user = await session.get(User, reset_token.user_id)
        if user is None:
            raise RecoveryRefusedError("password-reset account no longer exists")
        _require_recoverable_account(user, verification=False)
        return user.id
    if job.kind == NOTIFICATION_EMAIL_JOB_KIND:
        notification_id = _idempotency_uuid(job, "notification")
        delivery = await session.scalar(
            select(NotificationEmailDelivery).where(
                NotificationEmailDelivery.notification_id == notification_id
            )
        )
        notification = await session.get(Notification, notification_id)
        if delivery is None or notification is None:
            raise RecoveryRefusedError("notification intent is no longer reconstructible")
        if delivery.sent_at is not None or delivery.suppressed_at is not None:
            raise RecoveryRefusedError("notification delivery is already terminal")
        return notification.recipient_user_id
    raise RecoveryRefusedError("job kind is not eligible for operator requeue")


async def requeue_dead_email_job(
    session: AsyncSession,
    *,
    job_id: UUID,
    settings: Settings,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    statement = select(BackgroundJob).where(BackgroundJob.id == job_id)
    if not dry_run:
        statement = statement.with_for_update()
    job = await session.scalar(statement)
    if job is None:
        raise RecoveryTargetError("exact job target was not found")
    if job.status != JobStatus.DEAD:
        raise RecoveryRefusedError("only terminal dead jobs can be requeued")
    if job.kind not in {
        "send_verification_email",
        "send_password_reset_email",
        NOTIFICATION_EMAIL_JOB_KIND,
    }:
        raise RecoveryRefusedError("job kind is not eligible for operator requeue")
    if job.last_error_summary == "invalid encrypted job payload":
        raise RecoveryRefusedError("corrupt payload must not be requeued")
    prior = await session.scalar(
        select(AuditEvent.id).where(
            AuditEvent.action == "operator.job.requeued",
            AuditEvent.resource_type == "background_job",
            AuditEvent.resource_id == job.id,
        )
    )
    if prior is not None:
        raise RecoveryRefusedError("job already has an operator replacement")
    if dry_run:
        await _validate_dead_email_reconstructible(session, job=job)
        return _mutation_result(
            action="requeue-email", target_id=job.id, dry_run=True, audit_id=None, kind=job.kind
        )
    require_confirmation(supplied=confirmation, target_id=job.id, action="requeue-email")
    replacement, target_user_id = await _replacement_for_dead_email(
        session, job=job, settings=settings
    )
    event = await _record_audit(
        session,
        action="operator.job.requeued",
        target_type="background_job",
        target_id=job.id,
        target_user_id=target_user_id,
        operator_label=operator_label,
        reason=reason,
        before=_safe_job_state(job),
        after={
            "attempts": 0,
            "kind": replacement.kind,
            "replacement_job_id": str(replacement.id),
            "status": str(JobStatus.QUEUED),
        },
    )
    return _mutation_result(
        action="requeue-email",
        target_id=job.id,
        dry_run=False,
        audit_id=event.id,
        replacement_job_id=str(replacement.id),
    )


async def revoke_restriction(
    session: AsyncSession,
    *,
    restriction_id: UUID,
    settings: Settings | None = None,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    restriction = await session.scalar(
        select(CommunityPostingRestriction).where(CommunityPostingRestriction.id == restriction_id)
    )
    if restriction is None:
        raise RecoveryTargetError("exact restriction target was not found")
    if restriction.revoked_at is not None or restriction.expires_at <= utcnow():
        raise RecoveryRefusedError("restriction is not currently active")
    if dry_run:
        return _mutation_result(
            action="revoke-restriction",
            target_id=restriction.id,
            dry_run=True,
            audit_id=None,
            user_id=str(restriction.user_id),
        )
    require_confirmation(
        supplied=confirmation, target_id=restriction.id, action="revoke-restriction"
    )
    result = await revoke_posting_restriction(
        session, restriction_id=restriction.id, moderator_user_id=None
    )
    if not result.changed:
        raise RecoveryRefusedError("restriction was already revoked")
    if settings is not None:
        await enqueue_moderation_email(
            session,
            settings,
            recipient_id=restriction.user_id,
            notice=ModerationNotice.REVOKED,
            event_id=restriction.id,
        )
    event = await _record_audit(
        session,
        action="operator.restriction.revoked",
        target_type="community_posting_restriction",
        target_id=restriction.id,
        target_user_id=restriction.user_id,
        operator_label=operator_label,
        reason=reason,
        before={"active": True},
        after={"active": False},
    )
    return _mutation_result(
        action="revoke-restriction",
        target_id=restriction.id,
        dry_run=False,
        audit_id=event.id,
        user_id=str(restriction.user_id),
    )


async def change_role(
    session: AsyncSession,
    *,
    selector: UserSelector,
    role: RecoveryRole,
    grant: bool,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    user = await _resolve_user(session, selector=selector, lock=not dry_run)
    if grant and (user.deleted_at is not None or user.status != UserStatus.ACTIVE):
        raise RecoveryRefusedError("role can be granted only to an active non-deleted account")
    if role == "owner_admin" and grant and user.email_verified_at is None:
        raise RecoveryRefusedError("Owner/Admin requires an email-verified account")
    attribute = {
        "community_moderator": "is_community_moderator",
        "closed_alpha_participant": "closed_alpha_participant",
        "owner_admin": "is_owner_admin",
    }[role]
    before = bool(getattr(user, attribute))
    if before is grant:
        raise RecoveryRefusedError("role already has the requested state")
    if role == "owner_admin" and not grant:
        active_owners = (
            await session.scalars(
                select(User)
                .where(
                    User.is_owner_admin.is_(True),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                )
                .with_for_update()
            )
        ).all()
        if len(active_owners) <= 1 and any(owner.id == user.id for owner in active_owners):
            raise RecoveryRefusedError("the last active Owner/Admin cannot be revoked")
    action = f"{'grant' if grant else 'revoke'}-{role.replace('_', '-')}"
    if dry_run:
        return _mutation_result(action=action, target_id=user.id, dry_run=True, audit_id=None)
    require_confirmation(supplied=confirmation, target_id=user.id, action=action)
    before_roles: dict[str, object] = {
        "community_moderator": user.is_community_moderator,
        "closed_alpha_participant": user.closed_alpha_participant,
        "owner_admin": user.is_owner_admin,
    }
    setattr(user, attribute, grant)
    if role == "owner_admin" and grant:
        user.is_community_moderator = True
        user.closed_alpha_participant = True
    elif role == "owner_admin":
        user.is_community_moderator = False
        user.closed_alpha_participant = False
    after_roles: dict[str, object] = {
        "community_moderator": user.is_community_moderator,
        "closed_alpha_participant": user.closed_alpha_participant,
        "owner_admin": user.is_owner_admin,
    }
    event = await _record_audit(
        session,
        action=f"operator.role.{role}_{'granted' if grant else 'revoked'}",
        target_type="role_assignment",
        target_id=user.id,
        target_user_id=user.id,
        operator_label=operator_label,
        reason=reason,
        before=before_roles,
        after=after_roles,
    )
    return _mutation_result(
        action=action, target_id=user.id, dry_run=False, audit_id=event.id, role=role
    )


async def change_invitation(
    session: AsyncSession,
    *,
    email: str,
    settings: Settings,
    grant: bool,
    operator_label: str,
    reason: str,
    dry_run: bool,
    confirmation: str | None,
) -> dict[str, object]:
    """Add or revoke a pseudonymized, one-use Closed Alpha registration entry."""

    try:
        normalized = normalize_email(email)
    except ValueError as exc:
        raise RecoveryTargetError("invitation email is invalid") from exc
    digest = invitation_email_digest(normalized, settings)
    invitation_id = UUID(hex=digest[:32])
    statement = select(ClosedAlphaInvitation).where(ClosedAlphaInvitation.email_digest == digest)
    if not dry_run:
        statement = statement.with_for_update()
    invitation = await session.scalar(statement)
    if invitation is not None and invitation.accepted_at is not None:
        raise RecoveryRefusedError("accepted invitations cannot be changed")
    active = invitation is not None and invitation.revoked_at is None
    if active is grant:
        raise RecoveryRefusedError("invitation already has the requested state")
    action = f"{'grant' if grant else 'revoke'}-closed-alpha-invitation"
    if dry_run:
        return _mutation_result(
            action=action,
            target_id=invitation.id if invitation is not None else invitation_id,
            dry_run=True,
            audit_id=None,
        )
    target_id = invitation.id if invitation is not None else invitation_id
    require_confirmation(supplied=confirmation, target_id=target_id, action=action)
    now = utcnow()
    if invitation is None:
        invitation = ClosedAlphaInvitation(id=invitation_id, email_digest=digest)
        session.add(invitation)
        await session.flush()
    invitation.revoked_at = None if grant else now
    event = await _record_audit(
        session,
        action=f"operator.closed_alpha.invitation_{'granted' if grant else 'revoked'}",
        target_type="closed_alpha_invitation",
        target_id=invitation.id,
        target_user_id=None,
        operator_label=operator_label,
        reason=reason,
        before={"active": active},
        after={"active": grant},
    )
    return _mutation_result(
        action=action,
        target_id=invitation.id,
        dry_run=False,
        audit_id=event.id,
    )


def _invitation_email(arguments: argparse.Namespace) -> str:
    try:
        value = Path(arguments.email_file).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as exc:
        raise RecoveryTargetError("invitation email file cannot be read") from exc
    if len(value) > 320 or "\n" in value or "\r" in value:
        raise RecoveryTargetError("invitation email file must contain one email address")
    return value


def _selector(arguments: argparse.Namespace) -> UserSelector:
    try:
        user_id = UUID(arguments.user_id) if arguments.user_id else None
    except ValueError as exc:
        raise RecoveryTargetError("user id is invalid") from exc
    email = arguments.email
    if getattr(arguments, "email_file", None) is not None:
        email = _invitation_email(arguments)
    return UserSelector(user_id=user_id, email=email)


def _uuid(value: str, *, name: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise RecoveryTargetError(f"{name} is invalid") from exc


def _add_user_target(parser: argparse.ArgumentParser) -> None:
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--user-id")
    target.add_argument("--email")
    target.add_argument(
        "--email-file",
        type=Path,
        help="protected file containing exactly one email address",
    )


def _add_mutation(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--operator", required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OMA VERSTAS narrow admin recovery")
    groups = parser.add_subparsers(dest="group", required=True)

    account = groups.add_parser("account")
    account_commands = account.add_subparsers(dest="command", required=True)
    for command in (
        "inspect",
        "revoke-sessions",
        "resend-verification",
        "initiate-password-reset",
    ):
        item = account_commands.add_parser(command)
        _add_user_target(item)
        if command != "inspect":
            _add_mutation(item)

    jobs = groups.add_parser("jobs")
    job_commands = jobs.add_subparsers(dest="command", required=True)
    inspect = job_commands.add_parser("inspect")
    inspect.add_argument("--job-id", required=True)
    requeue = job_commands.add_parser("requeue-email")
    requeue.add_argument("--job-id", required=True)
    _add_mutation(requeue)

    moderation = groups.add_parser("moderation")
    moderation_commands = moderation.add_subparsers(dest="command", required=True)
    restriction = moderation_commands.add_parser("revoke-restriction")
    restriction.add_argument("--restriction-id", required=True)
    _add_mutation(restriction)

    roles = groups.add_parser("roles")
    role_commands = roles.add_subparsers(dest="command", required=True)
    for command in ("grant", "revoke"):
        role = role_commands.add_parser(command)
        _add_user_target(role)
        role.add_argument(
            "--role",
            choices=(
                "community_moderator",
                "closed_alpha_participant",
                "owner_admin",
            ),
            required=True,
        )
        _add_mutation(role)
    invitations = groups.add_parser("invitations")
    invitation_commands = invitations.add_subparsers(dest="command", required=True)
    for command in ("grant", "revoke"):
        invitation = invitation_commands.add_parser(command)
        invitation.add_argument(
            "--email-file",
            required=True,
            type=Path,
            help="root-protected file containing exactly one email address",
        )
        _add_mutation(invitation)
    return parser


async def _run(arguments: argparse.Namespace, *, settings: Settings) -> dict[str, object]:
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    try:
        if arguments.group == "account" and arguments.command == "inspect":
            async with database.sessions() as session:
                return await inspect_account(session, selector=_selector(arguments))
        if arguments.group == "jobs" and arguments.command == "inspect":
            async with database.sessions() as session:
                return await inspect_job(session, job_id=_uuid(arguments.job_id, name="job id"))
        operator = clean_operator_label(arguments.operator)
        reason = clean_reason(arguments.reason)
        async with database.sessions.begin() as session:
            if arguments.group == "account":
                if arguments.command == "revoke-sessions":
                    return await revoke_sessions(
                        session,
                        selector=_selector(arguments),
                        operator_label=operator,
                        reason=reason,
                        dry_run=arguments.dry_run,
                        confirmation=arguments.confirm,
                    )
                return await recover_account_email(
                    session,
                    selector=_selector(arguments),
                    kind=(
                        "verification"
                        if arguments.command == "resend-verification"
                        else "password-reset"
                    ),
                    settings=settings,
                    operator_label=operator,
                    reason=reason,
                    dry_run=arguments.dry_run,
                    confirmation=arguments.confirm,
                )
            if arguments.group == "jobs":
                return await requeue_dead_email_job(
                    session,
                    job_id=_uuid(arguments.job_id, name="job id"),
                    settings=settings,
                    operator_label=operator,
                    reason=reason,
                    dry_run=arguments.dry_run,
                    confirmation=arguments.confirm,
                )
            if arguments.group == "moderation":
                return await revoke_restriction(
                    session,
                    restriction_id=_uuid(arguments.restriction_id, name="restriction id"),
                    settings=settings,
                    operator_label=operator,
                    reason=reason,
                    dry_run=arguments.dry_run,
                    confirmation=arguments.confirm,
                )
            if arguments.group == "invitations":
                return await change_invitation(
                    session,
                    email=_invitation_email(arguments),
                    settings=settings,
                    grant=arguments.command == "grant",
                    operator_label=operator,
                    reason=reason,
                    dry_run=arguments.dry_run,
                    confirmation=arguments.confirm,
                )
            return await change_role(
                session,
                selector=_selector(arguments),
                role=arguments.role,
                grant=arguments.command == "grant",
                operator_label=operator,
                reason=reason,
                dry_run=arguments.dry_run,
                confirmation=arguments.confirm,
            )
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> None:
    arguments = _parser().parse_args(argv)
    try:
        result = asyncio.run(_run(arguments, settings=Settings()))
    except RecoveryRefusedError:
        print(json.dumps({"status": "refused"}), file=sys.stderr)
        raise SystemExit(1) from None
    except RecoveryTargetError:
        print(json.dumps({"status": "target_error"}), file=sys.stderr)
        raise SystemExit(2) from None
    except Exception:
        LOGGER.error(
            "admin recovery failed", extra={"event": "admin_recovery.failed", "operation": "cli"}
        )
        print(json.dumps({"status": "system_failure"}), file=sys.stderr)
        raise SystemExit(3) from None
    LOGGER.info(
        "admin recovery completed",
        extra={
            "event": "admin_recovery.completed",
            "operation": str(result.get("action", "inspect")),
        },
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
