"""Typed, lifecycle-safe Exchange context for individual direct messages."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.messaging import MessagePersistenceResult
from scale_model_collection.models import DirectConversation, DirectMessage
from scale_model_collection.public_exchange import (
    EligibleExchangeOffer,
    get_eligible_exchange_offer_by_id,
    get_eligible_exchange_offers_by_ids,
)

EXCHANGE_CONTEXT_KIND = "exchange_offer"
ExchangeContextState = Literal["available", "unavailable"]


class ExchangeMessageContextUnavailableError(ValueError):
    """A new context does not resolve to the intended participant's eligible Offer."""


def _other_participant_id(
    conversation: DirectConversation,
    sender_slot: int,
) -> UUID | None:
    if sender_slot == 1:
        return conversation.participant_2_user_id
    if sender_slot == 2:
        return conversation.participant_1_user_id
    return None


def eligible_context_matches_message(
    message: DirectMessage,
    conversation: DirectConversation,
    offer: EligibleExchangeOffer,
) -> bool:
    """Keep a stored UUID from authorizing unrelated current public data."""

    return offer.owner.id == _other_participant_id(conversation, message.sender_slot)


async def attach_exchange_context_to_new_message(
    session: AsyncSession,
    *,
    result: MessagePersistenceResult,
    sender_user_id: UUID,
    intended_recipient_user_id: UUID,
    exchange_offer_id: UUID | None,
) -> None:
    """Validate and attach context only after M1 has ruled out an idempotent retry."""

    if not result.message_created or exchange_offer_id is None:
        return
    offer = await get_eligible_exchange_offer_by_id(session, offer_id=exchange_offer_id)
    if (
        offer is None
        or offer.owner.id != intended_recipient_user_id
        or offer.owner.id == sender_user_id
        or not eligible_context_matches_message(result.message, result.conversation, offer)
    ):
        raise ExchangeMessageContextUnavailableError
    result.message.context_kind = EXCHANGE_CONTEXT_KIND
    result.message.exchange_offer_id = offer.offer.id
    await session.flush()


async def load_available_message_exchange_contexts(
    session: AsyncSession,
    *,
    messages: Iterable[DirectMessage],
    conversations: dict[UUID, DirectConversation],
) -> dict[UUID, EligibleExchangeOffer]:
    """Resolve all current Offer contexts for a message page without per-message queries."""

    rows = list(messages)
    offer_ids = {
        message.exchange_offer_id
        for message in rows
        if message.context_kind == EXCHANGE_CONTEXT_KIND
        and message.exchange_offer_id is not None
        and message.moderation_removed_at is None
    }
    eligible = await get_eligible_exchange_offers_by_ids(session, offer_ids=offer_ids)
    return {
        message.id: offer
        for message in rows
        if message.exchange_offer_id is not None
        and (offer := eligible.get(message.exchange_offer_id)) is not None
        and (conversation := conversations.get(message.conversation_id)) is not None
        and eligible_context_matches_message(message, conversation, offer)
    }


async def current_message_exchange_context_state(
    session: AsyncSession,
    *,
    message: DirectMessage,
    conversation: DirectConversation,
) -> ExchangeContextState | None:
    """Return only the safe state needed for immutable moderation evidence."""

    if message.context_kind != EXCHANGE_CONTEXT_KIND:
        return None
    available = await load_available_message_exchange_contexts(
        session,
        messages=[message],
        conversations={conversation.id: conversation},
    )
    return "available" if message.id in available else "unavailable"
