"""M1 persistence rules for fixed one-to-one direct messaging.

These helpers are internal transaction participants, not authorization APIs. Callers own the
surrounding transaction. M1 enforces live account rows and participant-slot identity; M2 enforces
the messaging-only effect of UserBlock and M3 adds active-profile and request authorization policy.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.messaging_blocks import messaging_block_exists_between
from scale_model_collection.models import DirectConversation, DirectMessage, User, UserStatus
from scale_model_collection.moderation_text import needs_attention
from scale_model_collection.security import utcnow

DIRECT_MESSAGE_BODY_MAX_LENGTH = 4000
ParticipantSlot = Literal[1, 2]


class MessagingWordingWarning(ValueError):
    """No message has been recorded. The sender may edit or confirm."""


class MessagingValidationError(ValueError):
    """A messaging persistence input violates the M1 domain boundary."""


class MessagingParticipantError(ValueError):
    """The acting User is not a live participant in the Conversation."""


class MessagingParticipantsUnavailableError(ValueError):
    """A requested participant account is unavailable for a new send."""


class MessagingBlockedError(ValueError):
    """A directed UserBlock in either direction disables sends for the pair."""


class MessagingAwaitingReplyError(ValueError):
    """Only the recipient of a pending first contact can add a new message."""


class MessagingConversationUnavailableError(ValueError):
    """The requested Conversation does not exist."""


class MessagingSequenceError(ValueError):
    """A read marker is outside the current Conversation sequence."""


@dataclass(frozen=True)
class MessagePersistenceResult:
    conversation: DirectConversation
    message: DirectMessage
    conversation_created: bool
    message_created: bool


def canonicalize_participant_pair(first_user_id: UUID, second_user_id: UUID) -> tuple[UUID, UUID]:
    """Return the PostgreSQL-compatible canonical order for two distinct UUIDs."""

    if first_user_id == second_user_id:
        raise MessagingValidationError("direct conversation participants must be distinct")
    if first_user_id.int < second_user_id.int:
        return first_user_id, second_user_id
    return second_user_id, first_user_id


def participant_slot(conversation: DirectConversation, user_id: UUID) -> ParticipantSlot:
    """Resolve authorship server-side from the current live participant links."""

    if conversation.participant_1_user_id == user_id:
        return 1
    if conversation.participant_2_user_id == user_id:
        return 2
    raise MessagingParticipantError("user is not a live conversation participant")


def conversation_is_unread(conversation: DirectConversation, user_id: UUID) -> bool:
    slot = participant_slot(conversation, user_id)
    if slot == 1:
        return (
            conversation.participant_1_last_incoming_sequence
            > conversation.participant_1_last_read_sequence
        )
    return (
        conversation.participant_2_last_incoming_sequence
        > conversation.participant_2_last_read_sequence
    )


def normalize_message_body(value: str) -> str:
    """Normalize bounded plaintext while retaining internal line boundaries."""

    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > DIRECT_MESSAGE_BODY_MAX_LENGTH:
        raise MessagingValidationError("direct message body is invalid")
    if any(
        character != "\n" and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise MessagingValidationError("direct message body is invalid")
    return cleaned


async def _lock_live_users(
    session: AsyncSession,
    participant_pair: tuple[UUID, UUID],
) -> None:
    users = (
        await session.scalars(
            select(User)
            .where(User.id.in_(participant_pair))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).all()
    if len(users) != 2 or any(
        user.status != UserStatus.ACTIVE or user.deleted_at is not None for user in users
    ):
        raise MessagingParticipantsUnavailableError("direct message participants are unavailable")


async def _require_unblocked_pair(
    session: AsyncSession,
    participant_pair: tuple[UUID, UUID],
) -> None:
    if await messaging_block_exists_between(
        session,
        first_user_id=participant_pair[0],
        second_user_id=participant_pair[1],
    ):
        raise MessagingBlockedError("direct messaging is unavailable for this pair")


async def _append_to_locked_conversation(
    session: AsyncSession,
    *,
    conversation: DirectConversation,
    sender_user_id: UUID,
    client_message_id: UUID,
    body: str,
    conversation_created: bool,
    wording_confirmed: bool = False,
) -> MessagePersistenceResult:
    sender_slot = participant_slot(conversation, sender_user_id)
    existing = cast(
        DirectMessage | None,
        await session.scalar(
            select(DirectMessage).where(
                DirectMessage.conversation_id == conversation.id,
                DirectMessage.sender_slot == sender_slot,
                DirectMessage.client_message_id == client_message_id,
            )
        ),
    )
    if existing is not None:
        return MessagePersistenceResult(
            conversation=conversation,
            message=existing,
            conversation_created=conversation_created,
            message_created=False,
        )

    # Both send endpoints reach this point under the pair and conversation
    # locks. An idempotent retry above returns the original message unchanged.
    if conversation.contact_request:
        incoming = (
            conversation.participant_1_last_incoming_sequence
            if sender_slot == 1
            else conversation.participant_2_last_incoming_sequence
        )
        if incoming == 0:
            raise MessagingAwaitingReplyError
    if not wording_confirmed and needs_attention(body):
        raise MessagingWordingWarning
    conversation.contact_request = False

    now = utcnow()
    sequence_no = conversation.last_sequence + 1
    message = DirectMessage(
        conversation_id=conversation.id,
        sequence_no=sequence_no,
        sender_slot=sender_slot,
        client_message_id=client_message_id,
        body=body,
        created_at=now,
    )
    conversation.last_sequence = sequence_no
    conversation.last_message_at = now
    if sender_slot == 1:
        conversation.participant_2_last_incoming_sequence = sequence_no
    else:
        conversation.participant_1_last_incoming_sequence = sequence_no
    session.add(message)
    await session.flush()
    return MessagePersistenceResult(
        conversation=conversation,
        message=message,
        conversation_created=conversation_created,
        message_created=True,
    )


async def create_conversation_with_first_message(
    session: AsyncSession,
    *,
    sender_user_id: UUID,
    recipient_user_id: UUID,
    client_message_id: UUID,
    body: str,
    wording_confirmed: bool = False,
) -> MessagePersistenceResult:
    """Create the pair and first message, or safely append after a concurrent initiation."""

    cleaned_body = normalize_message_body(body)
    participant_pair = canonicalize_participant_pair(sender_user_id, recipient_user_id)
    await _lock_live_users(session, participant_pair)
    await _require_unblocked_pair(session, participant_pair)
    conversation = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation)
            .where(
                DirectConversation.participant_1_user_id == participant_pair[0],
                DirectConversation.participant_2_user_id == participant_pair[1],
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ),
    )
    if conversation is not None:
        return await _append_to_locked_conversation(
            session,
            conversation=conversation,
            sender_user_id=sender_user_id,
            client_message_id=client_message_id,
            body=cleaned_body,
            wording_confirmed=wording_confirmed,
            conversation_created=False,
        )

    if not wording_confirmed and needs_attention(cleaned_body):
        raise MessagingWordingWarning

    now = utcnow()
    sender_slot: ParticipantSlot = 1 if sender_user_id == participant_pair[0] else 2
    conversation = DirectConversation(
        participant_1_user_id=participant_pair[0],
        participant_2_user_id=participant_pair[1],
        last_sequence=1,
        last_message_at=now,
        participant_1_last_read_sequence=0,
        participant_2_last_read_sequence=0,
        participant_1_last_incoming_sequence=0 if sender_slot == 1 else 1,
        participant_2_last_incoming_sequence=1 if sender_slot == 1 else 0,
        created_at=now,
        updated_at=now,
    )
    session.add(conversation)
    await session.flush()
    message = DirectMessage(
        conversation_id=conversation.id,
        sequence_no=1,
        sender_slot=sender_slot,
        client_message_id=client_message_id,
        body=cleaned_body,
        created_at=now,
    )
    session.add(message)
    await session.flush()
    return MessagePersistenceResult(
        conversation=conversation,
        message=message,
        conversation_created=True,
        message_created=True,
    )


async def append_message(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    sender_user_id: UUID,
    client_message_id: UUID,
    body: str,
    wording_confirmed: bool = False,
) -> MessagePersistenceResult:
    """Serialize a send on the Conversation row and allocate exactly one next sequence."""

    cleaned_body = normalize_message_body(body)
    snapshot = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation).where(DirectConversation.id == conversation_id)
        ),
    )
    if snapshot is None:
        raise MessagingConversationUnavailableError("direct conversation is unavailable")
    participant_slot(snapshot, sender_user_id)
    if snapshot.participant_1_user_id is None or snapshot.participant_2_user_id is None:
        raise MessagingParticipantsUnavailableError("direct message participants are unavailable")
    participant_pair = (snapshot.participant_1_user_id, snapshot.participant_2_user_id)
    await _lock_live_users(session, participant_pair)
    await _require_unblocked_pair(session, participant_pair)
    conversation = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation)
            .where(DirectConversation.id == conversation_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ),
    )
    if conversation is None:
        raise MessagingConversationUnavailableError("direct conversation is unavailable")
    if (
        conversation.participant_1_user_id,
        conversation.participant_2_user_id,
    ) != participant_pair:
        raise MessagingParticipantsUnavailableError("direct message participants are unavailable")
    return await _append_to_locked_conversation(
        session,
        conversation=conversation,
        sender_user_id=sender_user_id,
        client_message_id=client_message_id,
        body=cleaned_body,
        wording_confirmed=wording_confirmed,
        conversation_created=False,
    )


async def advance_read_marker(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    participant_user_id: UUID,
    through_sequence: int,
) -> DirectConversation:
    """Move one participant's read boundary forwards without exposing it to the peer."""

    conversation = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation)
            .where(DirectConversation.id == conversation_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ),
    )
    if conversation is None:
        raise MessagingConversationUnavailableError("direct conversation is unavailable")
    slot = participant_slot(conversation, participant_user_id)
    if through_sequence < 0 or through_sequence > conversation.last_sequence:
        raise MessagingSequenceError("read sequence is outside the conversation")
    if slot == 1:
        conversation.participant_1_last_read_sequence = max(
            conversation.participant_1_last_read_sequence,
            through_sequence,
        )
    else:
        conversation.participant_2_last_read_sequence = max(
            conversation.participant_2_last_read_sequence,
            through_sequence,
        )
    await session.flush()
    return conversation
