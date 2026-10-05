"""PostgreSQL-backed M1 messaging persistence, locking, and lifecycle tests."""

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from tests.destructive_safety import isolated_database_url

from scale_model_collection.database import Database
from scale_model_collection.messaging import (
    MessagingParticipantError,
    MessagingParticipantsUnavailableError,
    advance_read_marker,
    append_message,
    conversation_is_unread,
    create_conversation_with_first_message,
)
from scale_model_collection.models import (
    Collection,
    DirectConversation,
    DirectMessage,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def messaging_database() -> AsyncIterator[Database]:
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    yield database
    await database.dispose()


async def _seed_user(session: AsyncSession, *, user_id: UUID) -> None:
    collection_id = uuid4()
    session.add(
        User(
            id=user_id,
            default_collection_id=collection_id,
            email=f"messaging-{user_id}@example.test",
            password_hash="not-a-real-password-hash",
            preferred_locale="en",
            preferred_currency="EUR",
            status=UserStatus.ACTIVE,
        )
    )
    await session.flush()
    session.add(
        Collection(
            id=collection_id,
            owner_user_id=user_id,
            name="Messaging test collection",
            slug=f"messaging-{user_id}",
            is_default=True,
        )
    )
    await session.flush()


async def _seed_users(database: Database, *user_ids: UUID) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id in user_ids:
            await _seed_user(session, user_id=user_id)


@pytest.mark.integration
@pytest.mark.parametrize("sender_is_first", [True, False])
async def test_first_message_creates_canonical_coherent_state_for_either_slot(
    messaging_database: Database,
    sender_is_first: bool,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)
    sender, recipient = (first, second) if sender_is_first else (second, first)

    async with messaging_database.sessions() as session, session.begin():
        result = await create_conversation_with_first_message(
            session,
            sender_user_id=sender,
            recipient_user_id=recipient,
            client_message_id=uuid4(),
            body="  first\r\nmessage  ",
        )

    conversation = result.conversation
    assert result.conversation_created and result.message_created
    assert (conversation.participant_1_user_id, conversation.participant_2_user_id) == (
        first,
        second,
    )
    assert result.message.sequence_no == 1
    assert result.message.sender_slot == (1 if sender_is_first else 2)
    assert result.message.body == "first\nmessage"
    assert conversation.last_sequence == 1
    assert conversation.last_message_at == result.message.created_at
    assert not conversation_is_unread(conversation, sender)
    assert conversation_is_unread(conversation, recipient)
    assert conversation.participant_1_last_read_sequence == 0
    assert conversation.participant_2_last_read_sequence == 0


@pytest.mark.integration
async def test_append_read_marker_and_idempotency_are_participant_scoped(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    stranger = UUID(int=303)
    await _seed_users(messaging_database, first, second, stranger)
    first_client_id = uuid4()

    async with messaging_database.sessions() as session, session.begin():
        original = await create_conversation_with_first_message(
            session,
            sender_user_id=first,
            recipient_user_id=second,
            client_message_id=first_client_id,
            body="hello",
        )
        retry = await create_conversation_with_first_message(
            session,
            sender_user_id=first,
            recipient_user_id=second,
            client_message_id=first_client_id,
            body="a retry body is ignored",
        )
        assert retry.message.id == original.message.id
        assert not retry.message_created
        assert retry.conversation.last_sequence == 1

        reply = await append_message(
            session,
            conversation_id=original.conversation.id,
            sender_user_id=second,
            client_message_id=first_client_id,
            body="reply",
        )
        assert reply.message.sequence_no == 2
        assert reply.message.sender_slot == 2
        assert conversation_is_unread(reply.conversation, first)
        assert conversation_is_unread(reply.conversation, second)

        await advance_read_marker(
            session,
            conversation_id=original.conversation.id,
            participant_user_id=first,
            through_sequence=2,
        )
        stale = await advance_read_marker(
            session,
            conversation_id=original.conversation.id,
            participant_user_id=first,
            through_sequence=1,
        )
        assert stale.participant_1_last_read_sequence == 2
        assert not conversation_is_unread(stale, first)
        assert conversation_is_unread(stale, second)

        with pytest.raises(MessagingParticipantError):
            await append_message(
                session,
                conversation_id=original.conversation.id,
                sender_user_id=stranger,
                client_message_id=uuid4(),
                body="not allowed",
            )

        message_count = await session.scalar(select(func.count()).select_from(DirectMessage))
        assert message_count == 2


@pytest.mark.integration
async def test_first_message_and_conversation_roll_back_together(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)

    with pytest.raises(RuntimeError, match="rollback probe"):
        async with messaging_database.sessions() as session, session.begin():
            await create_conversation_with_first_message(
                session,
                sender_user_id=first,
                recipient_user_id=second,
                client_message_id=uuid4(),
                body="must roll back",
            )
            raise RuntimeError("rollback probe")

    async with messaging_database.sessions() as session:
        conversation_count = await session.scalar(
            select(func.count()).select_from(DirectConversation)
        )
        message_count = await session.scalar(select(func.count()).select_from(DirectMessage))
    assert conversation_count == 0
    assert message_count == 0


@pytest.mark.integration
async def test_concurrent_sends_allocate_distinct_monotonic_sequences(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)
    async with messaging_database.sessions() as session, session.begin():
        initial = await create_conversation_with_first_message(
            session,
            sender_user_id=first,
            recipient_user_id=second,
            client_message_id=uuid4(),
            body="initial",
        )
    conversation_id = initial.conversation.id

    async def send(sender: UUID, body: str) -> int:
        async with messaging_database.sessions() as session, session.begin():
            result = await append_message(
                session,
                conversation_id=conversation_id,
                sender_user_id=sender,
                client_message_id=uuid4(),
                body=body,
            )
            return result.message.sequence_no

    allocated = await asyncio.gather(send(first, "from first"), send(second, "from second"))

    assert sorted(allocated) == [2, 3]
    async with messaging_database.sessions() as session:
        conversation = await session.get(DirectConversation, conversation_id)
        sequences = list(
            await session.scalars(
                select(DirectMessage.sequence_no)
                .where(DirectMessage.conversation_id == conversation_id)
                .order_by(DirectMessage.sequence_no)
            )
        )
    assert conversation is not None and conversation.last_sequence == 3
    assert sequences == [1, 2, 3]


@pytest.mark.integration
async def test_concurrent_first_sends_create_one_pair_and_concurrent_retry_is_idempotent(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)

    async def initiate(sender: UUID, recipient: UUID, client_id: UUID, body: str) -> UUID:
        async with messaging_database.sessions() as session, session.begin():
            result = await create_conversation_with_first_message(
                session,
                sender_user_id=sender,
                recipient_user_id=recipient,
                client_message_id=client_id,
                body=body,
            )
            return result.message.id

    first_ids = await asyncio.gather(
        initiate(first, second, uuid4(), "first initiation"),
        initiate(second, first, uuid4(), "second initiation"),
    )
    assert first_ids[0] != first_ids[1]

    retry_id = uuid4()
    retried_ids = await asyncio.gather(
        initiate(first, second, retry_id, "logical retry"),
        initiate(first, second, retry_id, "logical retry"),
    )
    assert retried_ids[0] == retried_ids[1]

    async with messaging_database.sessions() as session:
        conversation_count = await session.scalar(
            select(func.count()).select_from(DirectConversation)
        )
        message_count = await session.scalar(select(func.count()).select_from(DirectMessage))
        conversation = await session.scalar(select(DirectConversation))
    assert conversation_count == 1
    assert message_count == 3
    assert conversation is not None and conversation.last_sequence == 3


@pytest.mark.integration
async def test_erasure_slot_preserves_authorship_and_restricts_user_delete_until_redacted(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)
    async with messaging_database.sessions() as session, session.begin():
        created = await create_conversation_with_first_message(
            session,
            sender_user_id=second,
            recipient_user_id=first,
            client_message_id=uuid4(),
            body="history survives",
        )
    conversation_id = created.conversation.id
    message_id = created.message.id

    async with messaging_database.sessions() as session, session.begin():
        with pytest.raises(IntegrityError) as error:
            async with session.begin_nested():
                await session.execute(delete(User).where(User.id == second))
        assert "fk_direct_conversations_participant_2_user" in str(error.value.orig)

        conversation = await session.get(DirectConversation, conversation_id, with_for_update=True)
        assert conversation is not None
        conversation.participant_2_user_id = None
        conversation.participant_2_erased_at = utcnow()
        await session.flush()
        await session.execute(delete(User).where(User.id == second))

    async with messaging_database.sessions() as session, session.begin():
        conversation = await session.get(DirectConversation, conversation_id)
        message = await session.get(DirectMessage, message_id)
        assert conversation is not None and conversation.participant_2_user_id is None
        assert conversation.participant_2_erased_at is not None
        assert (
            message is not None and message.sender_slot == 2 and message.body == "history survives"
        )
        await advance_read_marker(
            session,
            conversation_id=conversation_id,
            participant_user_id=first,
            through_sequence=1,
        )
        with pytest.raises(MessagingParticipantsUnavailableError):
            await append_message(
                session,
                conversation_id=conversation_id,
                sender_user_id=first,
                client_message_id=uuid4(),
                body="cannot send after erasure",
            )


@pytest.mark.integration
async def test_body_shape_is_ready_for_future_moderation_tombstone(
    messaging_database: Database,
) -> None:
    first = UUID(int=101)
    second = UUID(int=202)
    await _seed_users(messaging_database, first, second)
    async with messaging_database.sessions() as session, session.begin():
        created = await create_conversation_with_first_message(
            session,
            sender_user_id=first,
            recipient_user_id=second,
            client_message_id=uuid4(),
            body="removable evidence",
        )

        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(
                    update(DirectMessage)
                    .where(DirectMessage.id == created.message.id)
                    .values(body=None)
                )

        removed_at = utcnow()
        await session.execute(
            update(DirectMessage)
            .where(DirectMessage.id == created.message.id)
            .values(body=None, moderation_removed_at=removed_at)
        )

    async with messaging_database.sessions() as session:
        message = await session.get(DirectMessage, created.message.id)
    assert message is not None and message.body is None
    assert message.moderation_removed_at == removed_at
