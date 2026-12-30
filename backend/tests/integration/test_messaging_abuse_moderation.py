"""PostgreSQL-backed M2 block, report, moderation, retention, and abuse coverage."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from tests.destructive_safety import isolated_database_url

from scale_model_collection.database import Database
from scale_model_collection.direct_message_reports import (
    DirectMessageModeratorForbiddenError,
    DirectMessageReportForbiddenError,
    DirectMessageReportNotFoundError,
    DirectMessageReportTargetUnavailableError,
    get_direct_message_moderation_report,
    list_direct_message_moderation_reports,
    place_direct_message_report_hold,
    purge_due_direct_message_report_evidence,
    release_direct_message_report_hold,
    report_direct_message,
    resolve_direct_message_report,
)
from scale_model_collection.messaging import (
    MessagingBlockedError,
    append_message,
    create_conversation_with_first_message,
)
from scale_model_collection.messaging_abuse import (
    MESSAGING_RATE_WINDOWS,
    MessagingRateLimitedError,
    reserve_messaging_abuse_capacity,
)
from scale_model_collection.messaging_blocks import (
    UserBlockValidationError,
    create_block,
    is_blocked,
    messaging_block_exists_between,
    remove_block,
)
from scale_model_collection.models import (
    AuditEvent,
    Collection,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolution,
    DirectMessageReportResolutionOutcome,
    DiscussionReportReason,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import utcnow


@pytest.fixture
async def m2_database() -> AsyncIterator[Database]:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    yield database
    await database.dispose()


async def _seed_user(
    session: AsyncSession,
    *,
    user_id: UUID,
    moderator: bool = False,
    handle: str | None = None,
) -> None:
    collection_id = uuid4()
    session.add(
        User(
            id=user_id,
            default_collection_id=collection_id,
            email=f"m2-{user_id}@private.example.test",
            password_hash="not-a-real-password-hash",
            preferred_locale="en",
            preferred_currency="EUR",
            status=UserStatus.ACTIVE,
            is_site_admin=moderator,
        )
    )
    await session.flush()
    session.add(
        Collection(
            id=collection_id,
            owner_user_id=user_id,
            name="M2 test collection",
            slug=f"m2-{user_id}",
            is_default=True,
        )
    )
    if handle is not None:
        session.add(
            PublicProfile(
                id=uuid4(),
                owner_user_id=user_id,
                handle=handle,
                normalized_handle=handle,
                display_name=f"Display {handle}",
                bio="private-for-moderation-boundary",
                location="private-location",
                interests_json=["private-interest"],
                links_json=[{"label": "private", "url": "https://example.test/private"}],
                status=PublicProfileStatus.ACTIVE,
            )
        )
    await session.flush()


async def _seed_users(
    database: Database,
    *specs: tuple[UUID, bool, str | None],
) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id, moderator, handle in specs:
            await _seed_user(
                session,
                user_id=user_id,
                moderator=moderator,
                handle=handle,
            )


async def _message(
    database: Database,
    *,
    sender: UUID,
    recipient: UUID,
    body: str,
) -> tuple[UUID, UUID]:
    async with database.sessions() as session, session.begin():
        result = await create_conversation_with_first_message(
            session,
            sender_user_id=sender,
            recipient_user_id=recipient,
            client_message_id=uuid4(),
            body=body,
        )
        return result.conversation.id, result.message.id


@pytest.mark.integration
async def test_user_block_is_directional_idempotent_pair_effective_and_erasure_ready(
    m2_database: Database,
) -> None:
    first, second, third = UUID(int=101), UUID(int=202), UUID(int=303)
    await _seed_users(
        m2_database,
        (first, False, None),
        (second, False, None),
        (third, False, None),
    )
    async with m2_database.sessions() as session, session.begin():
        with pytest.raises(UserBlockValidationError):
            await create_block(session, blocker_user_id=first, blocked_user_id=first)
        created = await create_block(
            session,
            blocker_user_id=first,
            blocked_user_id=second,
        )
        duplicate = await create_block(
            session,
            blocker_user_id=first,
            blocked_user_id=second,
        )
        assert created.changed and not duplicate.changed
        assert await is_blocked(
            session,
            blocker_user_id=first,
            blocked_user_id=second,
        )
        assert not await is_blocked(
            session,
            blocker_user_id=second,
            blocked_user_id=first,
        )
        assert await messaging_block_exists_between(
            session,
            first_user_id=second,
            second_user_id=first,
        )
        assert not await messaging_block_exists_between(
            session,
            first_user_id=first,
            second_user_id=third,
        )
        with pytest.raises(MessagingBlockedError):
            await create_conversation_with_first_message(
                session,
                sender_user_id=second,
                recipient_user_id=first,
                client_message_id=uuid4(),
                body="blocked either way",
            )
        await create_block(
            session,
            blocker_user_id=second,
            blocked_user_id=first,
        )
        removed = await remove_block(
            session,
            blocker_user_id=first,
            blocked_user_id=second,
        )
        assert removed.changed
        assert await is_blocked(
            session,
            blocker_user_id=second,
            blocked_user_id=first,
        )
        with pytest.raises(MessagingBlockedError):
            await create_conversation_with_first_message(
                session,
                sender_user_id=first,
                recipient_user_id=second,
                client_message_id=uuid4(),
                body="reciprocal edge remains",
            )
        assert (
            await remove_block(
                session,
                blocker_user_id=second,
                blocked_user_id=first,
            )
        ).changed
        assert not (
            await remove_block(
                session,
                blocker_user_id=second,
                blocked_user_id=first,
            )
        ).changed
        created_conversation = await create_conversation_with_first_message(
            session,
            sender_user_id=second,
            recipient_user_id=first,
            client_message_id=uuid4(),
            body="now available",
        )
        await create_block(
            session,
            blocker_user_id=second,
            blocked_user_id=first,
        )
        with pytest.raises(MessagingBlockedError):
            await append_message(
                session,
                conversation_id=created_conversation.conversation.id,
                sender_user_id=first,
                client_message_id=uuid4(),
                body="history exists but send is blocked",
            )

    async with m2_database.sessions() as session, session.begin():
        stored_conversation = await session.get(
            DirectConversation, created_conversation.conversation.id
        )
        assert stored_conversation is not None and stored_conversation.last_sequence == 1
        await session.execute(delete(UserBlock))
        await create_block(
            session,
            blocker_user_id=first,
            blocked_user_id=third,
        )
        await session.execute(delete(User).where(User.id == third))
        remaining_edges = await session.scalar(select(func.count()).select_from(UserBlock))
        assert remaining_edges == 0


@pytest.mark.integration
async def test_report_is_recipient_only_idempotent_and_captures_allowlisted_evidence(
    m2_database: Database,
) -> None:
    sender, recipient, stranger, moderator = (
        UUID(int=101),
        UUID(int=202),
        UUID(int=303),
        UUID(int=404),
    )
    await _seed_users(
        m2_database,
        (sender, False, "sender-public"),
        (recipient, False, None),
        (stranger, False, None),
        (moderator, True, None),
    )
    conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="exact reported evidence",
    )
    async with m2_database.sessions() as session, session.begin():
        neighbor = await append_message(
            session,
            conversation_id=conversation_id,
            sender_user_id=sender,
            client_message_id=uuid4(),
            body="neighbour must stay invisible",
        )
        own = await append_message(
            session,
            conversation_id=conversation_id,
            sender_user_id=recipient,
            client_message_id=uuid4(),
            body="recipient outgoing message",
        )
        with pytest.raises(DirectMessageReportForbiddenError):
            await report_direct_message(
                session,
                reporter_user_id=stranger,
                direct_message_id=message_id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        with pytest.raises(DirectMessageReportForbiddenError):
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=own.message.id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        created = await report_direct_message(
            session,
            reporter_user_id=recipient,
            direct_message_id=message_id,
            reason=DiscussionReportReason.HARASSMENT_OR_ABUSE,
            details="  private\r\ncontext  ",
        )
        duplicate = await report_direct_message(
            session,
            reporter_user_id=recipient,
            direct_message_id=message_id,
            reason=DiscussionReportReason.OTHER,
            details="different duplicate attempt",
        )
        assert created.created and not duplicate.created
        assert duplicate.report.id == created.report.id
        assert created.report.evidence_message_body == "exact reported evidence"
        assert created.report.reporter_details == "private\ncontext"
        assert created.report.reporter_slot != created.report.sender_slot
        assert created.report.evidence_sender_handle == "sender-public"
        assert created.report.evidence_sender_display_name == "Display sender-public"
        assert created.report.evidence_message_created_at is not None
        assert created.report.evidence_conversation_created_at is not None
        assert neighbor.message.body == "neighbour must stay invisible"

    async with m2_database.sessions() as session:
        report = await session.get(DirectMessageReport, created.report.id)
        assert report is not None
        assert "neighbour must stay invisible" not in repr(report.__dict__)
        assert "@private.example.test" not in repr(report.__dict__)
        event_count = await session.scalar(
            select(func.count())
            .select_from(CommunityAbuseEvent)
            .where(
                CommunityAbuseEvent.event_type
                == CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED.value
            )
        )
        assert event_count == 1
        entry = await get_direct_message_moderation_report(
            session,
            report_id=report.id,
            moderator_user_id=moderator,
        )
        assert entry.evidence_message_body == "exact reported evidence"
        assert not hasattr(entry, "direct_message_id")
        assert not hasattr(entry, "conversation_id")
        page = await list_direct_message_moderation_reports(
            session,
            moderator_user_id=moderator,
            queue_status="open",
            page=1,
            page_size=25,
        )
        assert page.total == 1 and page.reports == [entry]
        with pytest.raises(DirectMessageModeratorForbiddenError):
            await get_direct_message_moderation_report(
                session,
                report_id=report.id,
                moderator_user_id=stranger,
            )


@pytest.mark.integration
async def test_neutral_sender_identity_when_no_active_public_profile(
    m2_database: Database,
) -> None:
    sender, recipient = UUID(int=101), UUID(int=202)
    await _seed_users(
        m2_database,
        (sender, False, None),
        (recipient, False, None),
    )
    _conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="identity stays neutral",
    )
    async with m2_database.sessions() as session, session.begin():
        result = await report_direct_message(
            session,
            reporter_user_id=recipient,
            direct_message_id=message_id,
            reason=DiscussionReportReason.SPAM,
            details=None,
        )
        assert result.report.evidence_sender_handle is None
        assert result.report.evidence_sender_display_name is None


@pytest.mark.integration
async def test_resolution_is_atomic_terminal_minimally_audited_and_preserves_sequence(
    m2_database: Database,
) -> None:
    sender, recipient, moderator = UUID(int=101), UUID(int=202), UUID(int=303)
    await _seed_users(
        m2_database,
        (sender, False, "resolution-sender"),
        (recipient, False, None),
        (moderator, True, None),
    )
    conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="body preserved only in report",
    )
    async with m2_database.sessions() as session, session.begin():
        report = (
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.PRIVACY_OR_PERSONAL_INFORMATION,
                details="reporter secret details",
            )
        ).report
        conversation_before = await session.get(DirectConversation, conversation_id)
        assert conversation_before is not None
        state_before = (
            conversation_before.last_sequence,
            conversation_before.participant_1_last_incoming_sequence,
            conversation_before.participant_2_last_incoming_sequence,
            conversation_before.participant_1_last_read_sequence,
            conversation_before.participant_2_last_read_sequence,
        )
        entry, created = await resolve_direct_message_report(
            session,
            report_id=report.id,
            moderator_user_id=moderator,
            outcome=DirectMessageReportResolutionOutcome.MESSAGE_REMOVED,
            note="private moderator note",
            request_id="request-m2-resolution",
        )
        assert created
        assert entry.evidence_message_body == "body preserved only in report"
        assert entry.evidence_purge_after == entry.resolution.created_at + timedelta(days=90)  # type: ignore[union-attr]
        terminal, changed = await resolve_direct_message_report(
            session,
            report_id=report.id,
            moderator_user_id=moderator,
            outcome=DirectMessageReportResolutionOutcome.NO_ACTION,
            note="must not replace terminal state",
        )
        assert not changed
        assert terminal.resolution is not None
        assert terminal.resolution.outcome == DirectMessageReportResolutionOutcome.MESSAGE_REMOVED

    async with m2_database.sessions() as session:
        message = await session.get(DirectMessage, message_id)
        conversation_after = await session.get(DirectConversation, conversation_id)
        events = list(
            await session.scalars(
                select(AuditEvent).where(
                    AuditEvent.action == "direct_message_report.resolved",
                    AuditEvent.resource_id == report.id,
                )
            )
        )
        assert message is not None and message.body is None
        assert message.moderation_removed_at is not None
        assert conversation_after is not None
        assert (
            conversation_after.last_sequence,
            conversation_after.participant_1_last_incoming_sequence,
            conversation_after.participant_2_last_incoming_sequence,
            conversation_after.participant_1_last_read_sequence,
            conversation_after.participant_2_last_read_sequence,
        ) == state_before
        assert len(events) == 1
        event = events[0]
        assert event.resource_id == report.id
        assert event.request_id == "request-m2-resolution"
        assert event.metadata_json == {"outcome": "message_removed"}
        serialized_audit = repr(event.__dict__)
        for sensitive in (
            "body preserved only in report",
            "reporter secret details",
            "private moderator note",
        ):
            assert sensitive not in serialized_audit


@pytest.mark.integration
async def test_no_action_retention_hold_release_and_idempotent_due_purge(
    m2_database: Database,
) -> None:
    sender, recipient, moderator = UUID(int=101), UUID(int=202), UUID(int=303)
    await _seed_users(
        m2_database,
        (sender, False, "retention-sender"),
        (recipient, False, None),
        (moderator, True, None),
    )
    _conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="canonical survives no action",
    )
    async with m2_database.sessions() as session, session.begin():
        report = (
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.OTHER,
                details="temporary reporter evidence",
            )
        ).report
        report_id = report.id
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=utcnow() + timedelta(days=365),
            )
            == 0
        )
        entry, created = await resolve_direct_message_report(
            session,
            report_id=report.id,
            moderator_user_id=moderator,
            outcome=DirectMessageReportResolutionOutcome.NO_ACTION,
            note="temporary moderator evidence",
        )
        assert created and entry.evidence_purge_after is not None
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=entry.evidence_purge_after - timedelta(seconds=1),
            )
            == 0
        )
        held = await place_direct_message_report_hold(
            session,
            report_id=report.id,
            reason="documented safety hold",
        )
        assert held.changed
        due = entry.evidence_purge_after + timedelta(seconds=1)
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=due,
            )
            == 0
        )
        released = await release_direct_message_report_hold(
            session,
            report_id=report.id,
        )
        assert released.changed
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=due,
            )
            == 1
        )
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=due,
            )
            == 0
        )

    async with m2_database.sessions() as session:
        stored_report = await session.get(DirectMessageReport, report_id)
        assert stored_report is not None
        resolution = await session.scalar(
            select(DirectMessageReportResolution).where(
                DirectMessageReportResolution.direct_message_report_id == stored_report.id
            )
        )
        message = await session.get(DirectMessage, message_id)
        assert resolution is not None and message is not None
        assert stored_report.evidence_message_body is None
        assert stored_report.evidence_sender_handle is None
        assert stored_report.evidence_sender_display_name is None
        assert stored_report.reporter_details is None
        assert stored_report.evidence_purged_at == due
        assert stored_report.reason == DiscussionReportReason.OTHER.value
        assert resolution.outcome == DirectMessageReportResolutionOutcome.NO_ACTION.value
        assert resolution.note is None
        assert message.body == "canonical survives no action"


@pytest.mark.integration
async def test_concurrent_moderators_create_one_terminal_resolution(
    m2_database: Database,
) -> None:
    sender, recipient, first_mod, second_mod = (
        UUID(int=101),
        UUID(int=202),
        UUID(int=303),
        UUID(int=404),
    )
    await _seed_users(
        m2_database,
        (sender, False, None),
        (recipient, False, None),
        (first_mod, True, None),
        (second_mod, True, None),
    )
    _conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="one terminal decision",
    )
    async with m2_database.sessions() as session, session.begin():
        report_id = (
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        ).report.id

    async def resolve(
        moderator_id: UUID,
        outcome: DirectMessageReportResolutionOutcome,
    ) -> bool:
        async with m2_database.sessions() as session, session.begin():
            _entry, created = await resolve_direct_message_report(
                session,
                report_id=report_id,
                moderator_user_id=moderator_id,
                outcome=outcome,
                note=None,
            )
            return created

    created_flags = await asyncio.gather(
        resolve(first_mod, DirectMessageReportResolutionOutcome.NO_ACTION),
        resolve(second_mod, DirectMessageReportResolutionOutcome.MESSAGE_REMOVED),
    )
    assert sorted(created_flags) == [False, True]
    async with m2_database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(DirectMessageReportResolution))
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "direct_message_report.resolved",
                    AuditEvent.resource_id == report_id,
                )
            )
            == 1
        )


@pytest.mark.integration
async def test_resolution_transaction_rollback_leaves_no_partial_tombstone_or_audit(
    m2_database: Database,
) -> None:
    sender, recipient, moderator = UUID(int=101), UUID(int=202), UUID(int=303)
    await _seed_users(
        m2_database,
        (sender, False, None),
        (recipient, False, None),
        (moderator, True, None),
    )
    _conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="rollback keeps canonical body",
    )
    async with m2_database.sessions() as session, session.begin():
        report_id = (
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        ).report.id

    with pytest.raises(RuntimeError, match="rollback probe"):
        async with m2_database.sessions() as session, session.begin():
            await resolve_direct_message_report(
                session,
                report_id=report_id,
                moderator_user_id=moderator,
                outcome=DirectMessageReportResolutionOutcome.MESSAGE_REMOVED,
                note="must roll back",
            )
            raise RuntimeError("rollback probe")

    async with m2_database.sessions() as session:
        message = await session.get(DirectMessage, message_id)
        report = await session.get(DirectMessageReport, report_id)
        assert message is not None and report is not None
        assert message.body == "rollback keeps canonical body"
        assert message.moderation_removed_at is None
        assert report.evidence_purge_after is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(DirectMessageReportResolution)
                .where(DirectMessageReportResolution.direct_message_report_id == report_id)
            )
            == 0
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "direct_message_report.resolved",
                    AuditEvent.resource_id == report.id,
                )
            )
            == 0
        )


@pytest.mark.integration
async def test_report_and_resolution_identity_fks_are_erasure_ready(
    m2_database: Database,
) -> None:
    sender, recipient, moderator = UUID(int=101), UUID(int=202), UUID(int=303)
    await _seed_users(
        m2_database,
        (sender, False, "erasure-sender"),
        (recipient, False, None),
        (moderator, True, None),
    )
    conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="retained bounded evidence",
    )
    async with m2_database.sessions() as session, session.begin():
        report = (
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        ).report
        await resolve_direct_message_report(
            session,
            report_id=report.id,
            moderator_user_id=moderator,
            outcome=DirectMessageReportResolutionOutcome.NO_ACTION,
            note=None,
        )

    async with m2_database.sessions() as session, session.begin():
        conversation = await session.get(DirectConversation, conversation_id, with_for_update=True)
        assert conversation is not None
        erased_at = utcnow()
        conversation.participant_1_user_id = None
        conversation.participant_1_erased_at = erased_at
        conversation.participant_2_user_id = None
        conversation.participant_2_erased_at = erased_at
        await session.flush()
        await session.execute(delete(User).where(User.id.in_((sender, recipient, moderator))))

    async with m2_database.sessions() as session:
        stored_report = await session.get(DirectMessageReport, report.id)
        resolution = await session.scalar(
            select(DirectMessageReportResolution).where(
                DirectMessageReportResolution.direct_message_report_id == report.id
            )
        )
        message = await session.get(DirectMessage, message_id)
        assert stored_report is not None and resolution is not None and message is not None
        assert stored_report.reporter_user_id is None
        assert resolution.moderator_user_id is None
        assert stored_report.evidence_sender_handle == "erasure-sender"
        assert stored_report.evidence_message_body == "retained bounded evidence"
        assert message.body == "retained bounded evidence"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "direct_message_report.resolved",
                    AuditEvent.resource_id == report.id,
                )
            )
            == 1
        )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("event_type", "short_limit", "long_limit"),
    [
        (CommunityAbuseEventType.DIRECT_MESSAGE_SENT, 30, 200),
        (CommunityAbuseEventType.NEW_DIRECT_CONVERSATION, 5, 20),
        (CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED, 10, 50),
    ],
)
async def test_messaging_rate_limits_are_per_user_and_enforce_both_windows(
    m2_database: Database,
    event_type: CommunityAbuseEventType,
    short_limit: int,
    long_limit: int,
) -> None:
    actor, other = UUID(int=101), UUID(int=202)
    await _seed_users(
        m2_database,
        (actor, False, None),
        (other, False, None),
    )
    now = utcnow()
    async with m2_database.sessions() as session, session.begin():
        session.add_all(
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=actor,
                event_type=event_type.value,
                created_at=now - timedelta(seconds=1),
            )
            for _ in range(short_limit - 1)
        )
        session.add_all(
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=other,
                event_type=event_type.value,
                created_at=now - timedelta(minutes=20),
            )
            for _ in range(long_limit - 1)
        )
        await session.flush()
        await reserve_messaging_abuse_capacity(
            session,
            user_id=actor,
            event_types=(event_type,),
            now=now,
        )
        with pytest.raises(MessagingRateLimitedError):
            await reserve_messaging_abuse_capacity(
                session,
                user_id=actor,
                event_types=(event_type,),
                now=now,
            )
        await reserve_messaging_abuse_capacity(
            session,
            user_id=other,
            event_types=(event_type,),
            now=now,
        )
        with pytest.raises(MessagingRateLimitedError):
            await reserve_messaging_abuse_capacity(
                session,
                user_id=other,
                event_types=(event_type,),
                now=now,
            )
        assert MESSAGING_RATE_WINDOWS[event_type][0].duration == timedelta(minutes=10)


@pytest.mark.integration
async def test_multi_event_reservation_is_atomic_when_conversation_budget_is_full(
    m2_database: Database,
) -> None:
    actor = UUID(int=101)
    await _seed_users(m2_database, (actor, False, None))
    now = utcnow()
    async with m2_database.sessions() as session, session.begin():
        session.add_all(
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=actor,
                event_type=CommunityAbuseEventType.NEW_DIRECT_CONVERSATION.value,
                created_at=now - timedelta(seconds=1),
            )
            for _ in range(5)
        )
        await session.flush()
        with pytest.raises(MessagingRateLimitedError):
            await reserve_messaging_abuse_capacity(
                session,
                user_id=actor,
                event_types=(
                    CommunityAbuseEventType.DIRECT_MESSAGE_SENT,
                    CommunityAbuseEventType.NEW_DIRECT_CONVERSATION,
                ),
                now=now,
            )
        sent_count = await session.scalar(
            select(func.count())
            .select_from(CommunityAbuseEvent)
            .where(
                CommunityAbuseEvent.user_id == actor,
                CommunityAbuseEvent.event_type == CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value,
            )
        )
        assert sent_count == 0


@pytest.mark.integration
async def test_concurrent_messaging_rate_reservations_cannot_cross_threshold(
    m2_database: Database,
) -> None:
    actor = UUID(int=101)
    await _seed_users(m2_database, (actor, False, None))
    now = utcnow()
    async with m2_database.sessions() as session, session.begin():
        session.add_all(
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=actor,
                event_type=CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value,
                created_at=now - timedelta(seconds=1),
            )
            for _ in range(29)
        )

    async def reserve() -> bool:
        try:
            async with m2_database.sessions() as session, session.begin():
                await reserve_messaging_abuse_capacity(
                    session,
                    user_id=actor,
                    event_types=(CommunityAbuseEventType.DIRECT_MESSAGE_SENT,),
                    now=now,
                )
            return True
        except MessagingRateLimitedError:
            return False

    assert sorted(await asyncio.gather(reserve(), reserve())) == [False, True]
    async with m2_database.sessions() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(CommunityAbuseEvent)
            .where(
                CommunityAbuseEvent.user_id == actor,
                CommunityAbuseEvent.event_type == CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value,
            )
        )
        assert count == 30


@pytest.mark.integration
async def test_report_rejects_already_tombstoned_message_without_evidence_copy(
    m2_database: Database,
) -> None:
    sender, recipient = UUID(int=101), UUID(int=202)
    await _seed_users(
        m2_database,
        (sender, False, None),
        (recipient, False, None),
    )
    _conversation_id, message_id = await _message(
        m2_database,
        sender=sender,
        recipient=recipient,
        body="already removed",
    )
    async with m2_database.sessions() as session, session.begin():
        message = await session.get(DirectMessage, message_id, with_for_update=True)
        assert message is not None
        message.body = None
        message.moderation_removed_at = utcnow()
        await session.flush()
        with pytest.raises(DirectMessageReportTargetUnavailableError):
            await report_direct_message(
                session,
                reporter_user_id=recipient,
                direct_message_id=message_id,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )


async def test_protected_sender_can_be_blocked_and_only_an_independent_admin_can_decide(
    m2_database: Database,
) -> None:
    owner, reporter, delegate = (UUID(int=n) for n in (41, 52, 63))
    await _seed_users(
        m2_database, (owner, True, None), (reporter, True, None), (delegate, True, None)
    )
    async with m2_database.sessions.begin() as session:
        protected = await session.get(User, owner)
        assert protected
        protected.is_owner_admin = True
        protected.is_site_admin = False
    _, first = await _message(m2_database, sender=owner, recipient=reporter, body="From owner")
    _, second = await _message(
        m2_database, sender=delegate, recipient=reporter, body="From delegate"
    )
    async with m2_database.sessions.begin() as session:
        with pytest.raises(DirectMessageReportForbiddenError):
            await report_direct_message(
                session,
                reporter_user_id=reporter,
                direct_message_id=first,
                reason=DiscussionReportReason.SPAM,
                details=None,
            )
        assert (
            await create_block(session, blocker_user_id=reporter, blocked_user_id=owner)
        ).changed
        assert (
            await remove_block(session, blocker_user_id=reporter, blocked_user_id=owner)
        ).changed
        report = await report_direct_message(
            session,
            reporter_user_id=reporter,
            direct_message_id=second,
            reason=DiscussionReportReason.SPAM,
            details=None,
        )
        for actor in (reporter, delegate):
            queue = await list_direct_message_moderation_reports(
                session, moderator_user_id=actor, queue_status="all", page=1, page_size=25
            )
            assert queue.total == 0 and not queue.reports
            with pytest.raises(DirectMessageReportNotFoundError):
                await get_direct_message_moderation_report(
                    session, moderator_user_id=actor, report_id=report.report.id
                )
            with pytest.raises(DirectMessageReportNotFoundError):
                await resolve_direct_message_report(
                    session,
                    moderator_user_id=actor,
                    report_id=report.report.id,
                    outcome=DirectMessageReportResolutionOutcome.NO_ACTION,
                    note=None,
                    request_id=None,
                )
        _, created = await resolve_direct_message_report(
            session,
            moderator_user_id=owner,
            report_id=report.report.id,
            outcome=DirectMessageReportResolutionOutcome.NO_ACTION,
            note=None,
            request_id=None,
        )
        assert created
