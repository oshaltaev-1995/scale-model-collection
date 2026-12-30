"""Transactional account notices. These never copy a report, a message or an actor."""

from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.closed_alpha import is_alpha_participant
from scale_model_collection.community_abuse import active_posting_restriction
from scale_model_collection.config import Settings
from scale_model_collection.email import (
    EmailService,
    ModerationEmailCommand,
    ModerationNotice,
    PermanentEmailError,
)
from scale_model_collection.models import (
    BackgroundJob,
    CommunityContentReport,
    CommunityPostingRestriction,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DiscussionReport,
    ModerationAppeal,
    PublicProfile,
    User,
    UserStatus,
)
from scale_model_collection.security import encrypt_job_payload, utcnow

MODERATION_EMAIL_JOB_KIND = "send_moderation_email"
ACCOUNT_ACCESS_EMAIL_JOB_KIND = "send_account_access_email"
_ACCESS = {ModerationNotice.DISABLED, ModerationNotice.RESTORED}


def _access_group(recipient_id: UUID) -> str:
    return sha256(b"access:" + recipient_id.bytes).hexdigest()


async def enqueue_moderation_email(
    session: AsyncSession,
    settings: Settings,
    *,
    recipient_id: UUID | None,
    notice: ModerationNotice,
    event_id: UUID,
    deduplicate_by: UUID | None = None,
) -> None:
    """Write only an encrypted reference and a unique intent in the decision transaction."""
    if recipient_id is None or (settings.private_web_release and notice not in _ACCESS):
        return
    job_id = uuid4()
    key = sha256(f"{notice}:{deduplicate_by or event_id}".encode()).hexdigest()
    if notice in _ACCESS:
        # A later transition supersedes an unsent notice even after a disable/enable/disable cycle.
        key = f"{_access_group(recipient_id)}:{key}"
    now = utcnow()
    await session.execute(
        insert(BackgroundJob)
        .values(
            id=job_id,
            kind=(
                ACCOUNT_ACCESS_EMAIL_JOB_KIND
                if settings.private_web_release
                else MODERATION_EMAIL_JOB_KIND
            ),
            payload_encrypted=encrypt_job_payload(
                {
                    "recipient_user_id": str(recipient_id),
                    "notice": notice.value,
                    "event_id": str(event_id),
                },
                job_id=str(job_id),
                settings=settings,
            ),
            idempotency_key=key,
            created_at=now,
            max_attempts=settings.worker_max_attempts,
            run_after=now,
        )
        .on_conflict_do_nothing(constraint="uq_background_job_intent")
    )


async def enqueue_removal_warning(
    session: AsyncSession,
    settings: Settings,
    report: CommunityContentReport | DiscussionReport | DirectMessageReport,
) -> None:
    """Resolve the actual author, never the reporter. Multiple reports can target one item."""
    if isinstance(report, DirectMessageReport):
        subject = report.direct_message_id
        sender = (
            DirectConversation.participant_1_user_id
            if report.sender_slot == 1
            else DirectConversation.participant_2_user_id
        )
        author = await session.scalar(
            select(sender)
            .join(DirectMessage, DirectConversation.id == DirectMessage.conversation_id)
            .where(DirectMessage.id == subject, DirectMessage.moderation_removed_at.is_not(None))
        )
    else:
        author = await session.scalar(
            select(PublicProfile.owner_user_id).where(
                PublicProfile.id == report.reported_author_public_profile_id
            )
        )
        if isinstance(report, DiscussionReport):
            subject = report.reported_comment_id
        else:
            subject = report.post_id or report.comment_id or report.id
    if subject is not None and author != report.reporter_user_id:
        await enqueue_moderation_email(
            session,
            settings,
            recipient_id=author,
            notice=ModerationNotice.REMOVED,
            event_id=report.id,
            deduplicate_by=subject,
        )


async def _superseded(session: AsyncSession, recipient_id: UUID, job_id: UUID) -> bool:
    created_at = (
        select(BackgroundJob.created_at).where(BackgroundJob.id == job_id).scalar_subquery()
    )
    return (
        await session.scalar(
            select(BackgroundJob.id)
            .where(
                BackgroundJob.kind.in_([ACCOUNT_ACCESS_EMAIL_JOB_KIND, MODERATION_EMAIL_JOB_KIND]),
                BackgroundJob.idempotency_key.like(f"{_access_group(recipient_id)}:%"),
                BackgroundJob.created_at > created_at,
            )
            .limit(1)
        )
        is not None
    )


async def process_moderation_email(
    sessions: async_sessionmaker[AsyncSession],
    *,
    job_id: UUID,
    payload: dict[str, object],
    email_service: EmailService,
    settings: Settings,
) -> str:
    """Recheck the current address, status and decision immediately before sending."""
    try:
        recipient_id = UUID(str(payload["recipient_user_id"]))
        notice = ModerationNotice(str(payload["notice"]))
        event_id = UUID(str(payload["event_id"]))
    except (ValueError, KeyError, TypeError) as exc:
        raise PermanentEmailError("invalid moderation notice") from exc
    suppressed = "moderation-email:suppressed"
    if settings.private_web_release and notice not in _ACCESS:
        return suppressed
    path = "/privacy"
    expires_at: datetime | None = None
    async with sessions() as session:
        user = await session.get(User, recipient_id)
        expected = UserStatus.DISABLED if notice == ModerationNotice.DISABLED else UserStatus.ACTIVE
        if (
            user is None
            or user.deleted_at
            or user.status != expected
            or user.email_verified_at is None
        ):
            return suppressed
        if notice in _ACCESS:
            if await _superseded(session, recipient_id, job_id):
                return suppressed
            path = "/contacts" if notice == ModerationNotice.DISABLED else "/login"
        elif notice in {ModerationNotice.RESTRICTED, ModerationNotice.REVOKED}:
            restriction = await session.get(CommunityPostingRestriction, event_id)
            if restriction is None or restriction.user_id != recipient_id:
                return suppressed
            if notice == ModerationNotice.RESTRICTED:
                if restriction.revoked_at or restriction.expires_at <= utcnow():
                    return suppressed
                expires_at = restriction.expires_at
            elif not restriction.revoked_at or await active_posting_restriction(
                session, user_id=recipient_id
            ):
                return suppressed
            path = "/privacy#restrictions"
        elif notice == ModerationNotice.REMOVED:
            if await session.scalar(
                select(ModerationAppeal.id).where(
                    ModerationAppeal.report_id == event_id,
                    ModerationAppeal.appellant_id == recipient_id,
                )
            ):
                return suppressed
        elif notice == ModerationNotice.REMOVED_ON_REVIEW:
            path = "/contacts"
        else:
            appeal = await session.get(ModerationAppeal, event_id)
            if not appeal or appeal.appellant_id != recipient_id or not appeal.decision:
                return suppressed
            if appeal.channel == "restriction":
                path = "/privacy#restrictions"
        # A revoked community permission must not result in a link to an unavailable review form.
        if path.startswith("/privacy") and (
            not settings.community_network_enabled
            or (settings.closed_alpha_enforced and not is_alpha_participant(user))
        ):
            path = "/contacts"
        locale = user.preferred_locale
        root = str(settings.public_app_url).rstrip("/")
        command = ModerationEmailCommand(
            intent_id=job_id,
            recipient=user.email,
            locale=locale,
            link=f"{root}{settings.public_app_locale_path(locale)}{path}",
            expires_at=expires_at,
            use_support=path == "/contacts",
        )
    return await email_service.send_account_email(notice.value, command)
