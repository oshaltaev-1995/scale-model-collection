"""Pure M1 direct-messaging domain tests."""

from uuid import UUID, uuid4

import pytest

from scale_model_collection.messaging import (
    MessagingParticipantError,
    MessagingValidationError,
    canonicalize_participant_pair,
    conversation_is_unread,
    normalize_message_body,
    participant_slot,
)
from scale_model_collection.models import DirectConversation
from scale_model_collection.security import utcnow


def _conversation(first: UUID, second: UUID) -> DirectConversation:
    now = utcnow()
    return DirectConversation(
        id=uuid4(),
        participant_1_user_id=first,
        participant_2_user_id=second,
        last_sequence=2,
        last_message_at=now,
        participant_1_last_read_sequence=1,
        participant_2_last_read_sequence=2,
        participant_1_last_incoming_sequence=2,
        participant_2_last_incoming_sequence=1,
        created_at=now,
        updated_at=now,
    )


def test_canonical_pair_uses_uuid_order_and_rejects_self_pair() -> None:
    lower = UUID(int=1)
    higher = UUID(int=2)

    assert canonicalize_participant_pair(higher, lower) == (lower, higher)
    assert canonicalize_participant_pair(lower, higher) == (lower, higher)
    with pytest.raises(MessagingValidationError):
        canonicalize_participant_pair(lower, lower)


def test_participant_slot_and_unread_are_conversation_native() -> None:
    first = UUID(int=1)
    second = UUID(int=2)
    conversation = _conversation(first, second)

    assert participant_slot(conversation, first) == 1
    assert participant_slot(conversation, second) == 2
    assert conversation_is_unread(conversation, first)
    assert not conversation_is_unread(conversation, second)
    with pytest.raises(MessagingParticipantError):
        participant_slot(conversation, UUID(int=3))


def test_message_body_is_nfc_plaintext_with_internal_newlines() -> None:
    assert normalize_message_body("  Cafe\u0301\r\nsecond line  ") == "Café\nsecond line"

    for invalid in ("", " \n ", "a\tb", "x" * 4001):
        with pytest.raises(MessagingValidationError):
            normalize_message_body(invalid)
