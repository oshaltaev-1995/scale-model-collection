"""Participant-scoped HTTP API for private one-to-one messaging."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Literal, cast
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select

from scale_model_collection.api.catalogue import Storage
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.api.moderation_auth import (
    ModerationAuth,
    ModerationUnsafeAuth,
)
from scale_model_collection.api.public_exchange import (
    PublicExchangeOfferSummary,
    project_public_exchange_offers,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, auth_error
from scale_model_collection.direct_message_reports import (
    DirectMessageModerationEntry,
    DirectMessageModeratorForbiddenError,
    DirectMessageReportForbiddenError,
    DirectMessageReportNotFoundError,
    DirectMessageReportTargetUnavailableError,
    DirectMessageReportValidationError,
    get_direct_message_moderation_report,
    list_direct_message_moderation_reports,
    report_direct_message,
    resolve_direct_message_report,
)
from scale_model_collection.message_attachments import MAX_UPLOAD, PrivateFile, decode_file
from scale_model_collection.message_exchange_context import (
    EXCHANGE_CONTEXT_KIND,
    ExchangeMessageContextUnavailableError,
    attach_exchange_context_to_new_message,
    load_available_message_exchange_contexts,
)
from scale_model_collection.messaging import (
    DIRECT_MESSAGE_BODY_MAX_LENGTH,
    MessagePersistenceResult,
    MessagingAwaitingReplyError,
    MessagingBlockedError,
    MessagingConversationUnavailableError,
    MessagingParticipantError,
    MessagingParticipantsUnavailableError,
    MessagingSequenceError,
    MessagingValidationError,
    MessagingWordingWarning,
    advance_read_marker,
    append_message,
    create_conversation_with_first_message,
    participant_slot,
)
from scale_model_collection.messaging_abuse import (
    MessagingRateLimitedError,
    persistence_events_for_send,
    reserve_messaging_abuse_capacity,
)
from scale_model_collection.messaging_blocks import (
    UserBlockValidationError,
    create_block,
    remove_block,
    user_block_exists_between,
)
from scale_model_collection.models import (
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolutionOutcome,
    DiscussionReportReason,
    IncomingMessagePolicy,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.moderation_email import enqueue_removal_warning
from scale_model_collection.moderation_queue import ModerationQueueStatus
from scale_model_collection.public_exchange import EligibleExchangeOffer
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.public_profiles import normalize_public_handle

conversation_router = APIRouter(prefix="/api/v1/direct-conversations", tags=["messaging"])
message_router = APIRouter(prefix="/api/v1/direct-messages", tags=["messaging"])
report_state_router = APIRouter(prefix="/api/v1/direct-message-reports", tags=["messaging"])
moderation_router = APIRouter(
    prefix="/api/v1/moderation/direct-message-reports",
    tags=["moderation"],
)

INBOX_PREVIEW_MAX_LENGTH = 200
MAX_REPORT_STATE_MESSAGES = 100


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ParticipantResponse(BaseModel):
    state: Literal["available", "inactive", "deleted"]
    handle: str | None
    display_name: str | None
    label_code: Literal["COLLECTOR_UNAVAILABLE", "DELETED_COLLECTOR"] | None


class ExchangeOfferContextRequest(StrictRequest):
    kind: Literal["exchange_offer"]
    offer_id: UUID


class AvailableExchangeContextResponse(BaseModel):
    kind: Literal["exchange_offer"] = "exchange_offer"
    state: Literal["available"] = "available"
    offer: PublicExchangeOfferSummary


class UnavailableExchangeContextResponse(BaseModel):
    kind: Literal["exchange_offer"] = "exchange_offer"
    state: Literal["unavailable"] = "unavailable"


class ModeratorExchangeContextEvidenceResponse(BaseModel):
    kind: Literal["exchange_offer"] = "exchange_offer"
    state: Literal["available", "unavailable"]


MessageContextResponse = Annotated[
    AvailableExchangeContextResponse | UnavailableExchangeContextResponse,
    Field(discriminator="state"),
]


class AttachmentInfo(BaseModel):
    name: str
    size: int
    photo: bool


class MessageResponse(BaseModel):
    attachment: AttachmentInfo | None = Field(default=None, exclude_if=lambda value: value is None)
    id: UUID
    sequence: int
    sender: Literal["self", "other"]
    state: Literal["available", "removed"]
    body: str | None
    label_code: Literal["MESSAGE_REMOVED"] | None
    created_at: datetime
    context: MessageContextResponse | None


class LatestMessageResponse(MessageResponse):
    pass


class Receipts(BaseModel):
    read: int
    delivered: int


class ConversationResponse(BaseModel):
    receipts: Receipts | None = Field(default=None, exclude_if=lambda value: value is None)
    id: UUID
    other_participant: ParticipantResponse
    last_message_at: datetime
    last_sequence: int
    last_read_sequence: int
    last_incoming_sequence: int
    unread: bool
    contact_request: Literal["incoming", "outgoing"] | None
    send_available: bool
    viewer_blocked_other: bool
    can_report_other: bool


class InboxConversationResponse(ConversationResponse):
    latest_message: LatestMessageResponse


class InboxResponse(BaseModel):
    conversations: list[InboxConversationResponse]
    next_cursor: str | None


class ConversationLookupResponse(BaseModel):
    conversation: ConversationResponse | None
    new_conversation_available: bool
    reason: Literal["existing", "available", "viewer_profile_required", "unavailable"]


class MessageHistoryResponse(BaseModel):
    messages: list[MessageResponse]
    next_before_sequence: int | None


class StartConversationRequest(StrictRequest):
    wording_confirmed: bool = Field(default=False, strict=True)
    target_handle: str
    body: str
    client_message_id: UUID
    context: ExchangeOfferContextRequest | None = None


class SendMessageRequest(StrictRequest):
    wording_confirmed: bool = Field(default=False, strict=True)
    body: str
    client_message_id: UUID
    context: ExchangeOfferContextRequest | None = None


class AttachmentRequest(StrictRequest):
    wording_confirmed: bool = Field(default=False, strict=True)
    name: str = Field(min_length=1, max_length=160)
    data: str = Field(min_length=1, max_length=MAX_UPLOAD)
    photo: bool = Field(strict=True)
    body: str = Field(max_length=4000)
    client_message_id: UUID


class SendResponse(BaseModel):
    conversation: ConversationResponse
    message: MessageResponse
    conversation_created: bool
    message_created: bool


class ReadRequest(StrictRequest):
    through_sequence: int


class ReadResponse(BaseModel):
    last_read_sequence: int
    last_incoming_sequence: int
    unread: bool


class UnreadCountResponse(BaseModel):
    unread_conversation_count: int


class BlockResponse(BaseModel):
    viewer_blocked_other: bool
    send_available: bool


class DirectMessageReportCreate(StrictRequest):
    reason: DiscussionReportReason
    details: str | None = None


class DirectMessageReportCreateResponse(BaseModel):
    message_id: UUID
    reported: bool = True
    created: bool


class DirectMessageReportStateResponse(BaseModel):
    reported_message_ids: list[UUID]


class ModeratorSenderIdentityResponse(BaseModel):
    handle: str
    display_name: str


class ModeratorResolutionResponse(BaseModel):
    outcome: DirectMessageReportResolutionOutcome
    note: str | None
    created_at: datetime


class ModeratorReportSummaryResponse(BaseModel):
    id: UUID
    reason: DiscussionReportReason
    reported_at: datetime
    reporter_present: bool
    status: Literal["open", "resolved"]
    outcome: DirectMessageReportResolutionOutcome | None
    evidence_state: Literal["available", "purged"]
    retention_hold_active: bool


class ModeratorReportPageResponse(BaseModel):
    reports: list[ModeratorReportSummaryResponse]
    page: int
    page_size: int
    total: int


class ModeratorReportDetailResponse(ModeratorReportSummaryResponse):
    details: str | None
    evidence_message_body: str | None
    evidence_message_created_at: datetime
    evidence_conversation_created_at: datetime
    sender_identity: ModeratorSenderIdentityResponse | None
    evidence_context: ModeratorExchangeContextEvidenceResponse | None
    resolution: ModeratorResolutionResponse | None
    evidence_purge_after: datetime | None
    evidence_purged_at: datetime | None


class ModeratorResolveRequest(StrictRequest):
    outcome: DirectMessageReportResolutionOutcome
    note: str | None = None


class InvalidMessagingCursorError(ValueError):
    """The inbox cursor is not a validated timestamp/UUID pair."""


def _parse_uuid(value: str, *, code: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise auth_error(code, status.HTTP_404_NOT_FOUND) from error


def _encode_inbox_cursor(conversation: DirectConversation) -> str:
    return _encode_conversation_cursor(conversation.last_message_at, conversation.id)


def _encode_conversation_cursor(stamp: datetime, conversation_id: UUID) -> str:
    payload = json.dumps(
        [stamp.isoformat(), str(conversation_id)],
        separators=(",", ":"),
    ).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_inbox_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        padding = "=" * (-len(value) % 4)
        payload = json.loads(base64.b64decode(value + padding, altchars=b"-_", validate=True))
        if not isinstance(payload, list) or len(payload) != 2:
            raise InvalidMessagingCursorError
        created_at = datetime.fromisoformat(payload[0])
        conversation_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise InvalidMessagingCursorError
        return created_at, conversation_id
    except (ValueError, TypeError, json.JSONDecodeError, binascii.Error) as error:
        raise InvalidMessagingCursorError from error


def _other_user_id(conversation: DirectConversation, viewer_user_id: UUID) -> UUID | None:
    slot = participant_slot(conversation, viewer_user_id)
    if slot == 1:
        return conversation.participant_2_user_id
    return conversation.participant_1_user_id


def _read_sequences(conversation: DirectConversation, viewer_user_id: UUID) -> tuple[int, int]:
    if participant_slot(conversation, viewer_user_id) == 1:
        return (
            conversation.participant_1_last_read_sequence,
            conversation.participant_1_last_incoming_sequence,
        )
    return (
        conversation.participant_2_last_read_sequence,
        conversation.participant_2_last_incoming_sequence,
    )


async def _participant_conversation(
    session: DBSession,
    *,
    conversation_id: UUID,
    viewer_user_id: UUID,
) -> DirectConversation:
    conversation = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation).where(
                DirectConversation.id == conversation_id,
                or_(
                    DirectConversation.participant_1_user_id == viewer_user_id,
                    DirectConversation.participant_2_user_id == viewer_user_id,
                ),
            )
        ),
    )
    if conversation is None:
        raise auth_error("CONVERSATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return conversation


async def _active_profiles(
    session: DBSession,
    user_ids: set[UUID],
    *,
    lock: bool = False,
) -> dict[UUID, PublicProfile]:
    if not user_ids:
        return {}
    statement = (
        select(PublicProfile)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.owner_user_id.in_(user_ids),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
        .order_by(PublicProfile.owner_user_id)
    )
    if lock:
        statement = statement.with_for_update(of=PublicProfile).execution_options(
            populate_existing=True
        )
    rows = await session.scalars(statement)
    return {row.owner_user_id: row for row in rows}


async def _pair_block_state(
    session: DBSession,
    *,
    viewer_user_id: UUID,
    other_user_ids: set[UUID],
) -> tuple[set[UUID], set[UUID]]:
    if not other_user_ids:
        return set(), set()
    rows = (
        await session.execute(
            select(UserBlock.blocker_user_id, UserBlock.blocked_user_id).where(
                or_(
                    and_(
                        UserBlock.blocker_user_id == viewer_user_id,
                        UserBlock.blocked_user_id.in_(other_user_ids),
                    ),
                    and_(
                        UserBlock.blocked_user_id == viewer_user_id,
                        UserBlock.blocker_user_id.in_(other_user_ids),
                    ),
                )
            )
        )
    ).all()
    viewer_blocked = {blocked for blocker, blocked in rows if blocker == viewer_user_id}
    pair_blocked = {blocked if blocker == viewer_user_id else blocker for blocker, blocked in rows}
    return viewer_blocked, pair_blocked


def _participant_projection(
    other_user_id: UUID | None,
    profiles: dict[UUID, PublicProfile],
) -> ParticipantResponse:
    if other_user_id is None:
        return ParticipantResponse(
            state="deleted",
            handle=None,
            display_name=None,
            label_code="DELETED_COLLECTOR",
        )
    profile = profiles.get(other_user_id)
    if profile is None:
        return ParticipantResponse(
            state="inactive",
            handle=None,
            display_name=None,
            label_code="COLLECTOR_UNAVAILABLE",
        )
    return ParticipantResponse(
        state="available",
        handle=profile.handle,
        display_name=profile.display_name,
        label_code=None,
    )


def _message_projection(
    message: DirectMessage,
    *,
    viewer_slot: int,
    context_offer: PublicExchangeOfferSummary | None = None,
    preview: bool = False,
) -> MessageResponse:
    removed = message.body is None or message.moderation_removed_at is not None
    body = None if removed else cast(str, message.body)
    if preview and body is not None:
        body = body[:INBOX_PREVIEW_MAX_LENGTH]
    response_type = LatestMessageResponse if preview else MessageResponse
    context: MessageContextResponse | None = None
    if not removed and message.context_kind == EXCHANGE_CONTEXT_KIND:
        context = (
            AvailableExchangeContextResponse(offer=context_offer)
            if context_offer is not None
            else UnavailableExchangeContextResponse()
        )
    attachment = None
    if not removed and message.attachment_name:
        attachment = AttachmentInfo(
            name=message.attachment_name,
            size=message.attachment_size or 0,
            photo=bool(message.attachment_photo),
        )
    return response_type(
        id=message.id,
        attachment=attachment,
        sequence=message.sequence_no,
        sender="self" if message.sender_slot == viewer_slot else "other",
        state="removed" if removed else "available",
        body=body,
        label_code="MESSAGE_REMOVED" if removed else None,
        created_at=message.created_at,
        context=context,
    )


async def _message_context_projections(
    request: Request,
    session: DBSession,
    storage: Storage,
    *,
    messages: list[DirectMessage],
    conversations: dict[UUID, DirectConversation],
) -> dict[UUID, PublicExchangeOfferSummary]:
    available = await load_available_message_exchange_contexts(
        session,
        messages=messages,
        conversations=conversations,
    )
    if not available:
        return {}
    unique: dict[UUID, EligibleExchangeOffer] = {row.offer.id: row for row in available.values()}
    projected = await project_public_exchange_offers(
        request,
        session,
        storage,
        list(unique.values()),
    )
    by_offer_id = {row.offer_id: row for row in projected}
    return {
        message_id: by_offer_id[row.offer.id]
        for message_id, row in available.items()
        if row.offer.id in by_offer_id
    }


async def _protected_ids(session: DBSession, user_ids: set[UUID]) -> set[UUID]:
    if not user_ids:
        return set()
    return set(
        await session.scalars(
            select(User.id).where(User.id.in_(user_ids), User.is_owner_admin.is_(True))
        )
    )


def _conversation_projection(
    conversation: DirectConversation,
    *,
    viewer_user_id: UUID,
    profiles: dict[UUID, PublicProfile],
    viewer_blocked: set[UUID],
    pair_blocked: set[UUID],
    protected_ids: set[UUID],
) -> ConversationResponse:
    other_id = _other_user_id(conversation, viewer_user_id)
    last_read, last_incoming = _read_sequences(conversation, viewer_user_id)
    other_available = other_id is not None and other_id in profiles
    current_available = viewer_user_id in profiles
    contact: Literal["incoming", "outgoing"] | None = None
    if conversation.contact_request and current_available and other_available:
        contact = "incoming" if last_incoming else "outgoing"
    receipts = None
    if (
        other_id is not None
        and current_available
        and other_available
        and not conversation.contact_request
        and other_id not in pair_blocked
    ):
        read, _ = _read_sequences(conversation, other_id)
        delivered = (
            conversation.participant_1_delivered_sequence
            if participant_slot(conversation, other_id) == 1
            else conversation.participant_2_delivered_sequence
        )
        receipts = Receipts(read=read, delivered=max(delivered, read))
    return ConversationResponse(
        id=conversation.id,
        receipts=receipts,
        other_participant=_participant_projection(other_id, profiles),
        last_message_at=conversation.last_message_at,
        last_sequence=conversation.last_sequence,
        last_read_sequence=last_read,
        last_incoming_sequence=last_incoming,
        unread=last_incoming > last_read,
        contact_request=contact,
        send_available=(
            other_id is not None
            and current_available
            and other_available
            and contact != "outgoing"
            and other_id not in pair_blocked
        ),
        can_report_other=other_id is not None and other_id not in protected_ids,
        viewer_blocked_other=other_id is not None and other_id in viewer_blocked,
    )


async def _conversation_state(
    session: DBSession,
    *,
    conversation: DirectConversation,
    viewer_user_id: UUID,
) -> ConversationResponse:
    other_id = _other_user_id(conversation, viewer_user_id)
    user_ids = {viewer_user_id}
    if other_id is not None:
        user_ids.add(other_id)
    profiles = await _active_profiles(session, user_ids)
    viewer_blocked, pair_blocked = await _pair_block_state(
        session,
        viewer_user_id=viewer_user_id,
        other_user_ids={other_id} if other_id is not None else set(),
    )
    return _conversation_projection(
        conversation,
        viewer_user_id=viewer_user_id,
        profiles=profiles,
        viewer_blocked=viewer_blocked,
        protected_ids=await _protected_ids(session, user_ids),
        pair_blocked=pair_blocked,
    )


async def _require_send_profiles(
    session: DBSession,
    *,
    first_user_id: UUID,
    second_user_id: UUID,
    lock: bool,
) -> dict[UUID, PublicProfile]:
    profiles = await _active_profiles(
        session,
        {first_user_id, second_user_id},
        lock=lock,
    )
    if set(profiles) != {first_user_id, second_user_id}:
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
    return profiles


async def _recipient_follows(
    session: DBSession,
    *,
    recipient_user_id: UUID,
    sender_profile: PublicProfile,
    lock_follow: bool,
) -> bool:
    statement = select(PublicProfileFollow.id).where(
        PublicProfileFollow.follower_user_id == recipient_user_id,
        PublicProfileFollow.followed_public_profile_id == sender_profile.id,
    )
    if lock_follow:
        statement = statement.with_for_update()
    return await session.scalar(statement) is not None


def _permits_ordinary_start(policy: IncomingMessagePolicy, follows: bool) -> bool:
    return policy == IncomingMessagePolicy.ANY_ACTIVE_PROFILE or (
        policy == IncomingMessagePolicy.PEOPLE_I_FOLLOW and follows
    )


async def _ordinary_initiation_available(
    session: DBSession,
    *,
    sender_user_id: UUID,
    recipient_user_id: UUID,
    profiles: dict[UUID, PublicProfile],
) -> tuple[bool, Literal["available", "viewer_profile_required", "unavailable"]]:
    sender_profile = profiles.get(sender_user_id)
    recipient_profile = profiles.get(recipient_user_id)
    if sender_profile is None:
        return False, "viewer_profile_required"
    if recipient_profile is None or await user_block_exists_between(
        session,
        first_user_id=sender_user_id,
        second_user_id=recipient_user_id,
    ):
        return False, "unavailable"
    policy = IncomingMessagePolicy(recipient_profile.incoming_message_policy)
    follows = policy == IncomingMessagePolicy.PEOPLE_I_FOLLOW and await _recipient_follows(
        session,
        recipient_user_id=recipient_user_id,
        sender_profile=sender_profile,
        lock_follow=False,
    )
    return (
        (True, "available") if _permits_ordinary_start(policy, follows) else (False, "unavailable")
    )


async def _reserve_send(
    session: DBSession,
    *,
    sender_user_id: UUID,
    result: MessagePersistenceResult,
) -> None:
    await reserve_messaging_abuse_capacity(
        session,
        user_id=sender_user_id,
        event_types=persistence_events_for_send(
            message_created=result.message_created,
            conversation_created=result.conversation_created,
        ),
    )


def _raise_send_error(error: Exception) -> None:
    if isinstance(error, MessagingRateLimitedError):
        raise auth_error(
            "RATE_LIMITED",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=error.retry_after_seconds,
        ) from error
    if isinstance(error, MessagingAwaitingReplyError):
        raise auth_error("MESSAGING_AWAITING_REPLY", status.HTTP_409_CONFLICT) from error
    if isinstance(error, MessagingWordingWarning):
        raise auth_error("MESSAGE_WORDING_WARNING", status.HTTP_409_CONFLICT) from error
    if isinstance(error, MessagingValidationError):
        raise auth_error("MESSAGE_BODY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    if isinstance(error, ExchangeMessageContextUnavailableError):
        raise auth_error("EXCHANGE_CONTEXT_UNAVAILABLE", status.HTTP_409_CONFLICT) from error
    if isinstance(error, (MessagingParticipantError, MessagingConversationUnavailableError)):
        raise auth_error("CONVERSATION_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    if isinstance(error, (MessagingParticipantsUnavailableError, MessagingBlockedError)):
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT) from error
    raise error


@conversation_router.get("", response_model=InboxResponse)
async def get_inbox(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> InboxResponse:
    try:
        before_at, before_id = _decode_inbox_cursor(cursor)
    except InvalidMessagingCursorError as error:
        raise auth_error(
            "MESSAGING_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    # Resolve each preview and its read markers in the same PostgreSQL snapshot.
    # A reply between separate reads used to pair newer text with an older cursor.
    statement = (
        select(DirectConversation, DirectMessage)
        .join(
            DirectMessage,
            and_(
                DirectMessage.conversation_id == DirectConversation.id,
                DirectMessage.sequence_no == DirectConversation.last_sequence,
            ),
        )
        .where(
            or_(
                DirectConversation.participant_1_user_id == auth.user.id,
                DirectConversation.participant_2_user_id == auth.user.id,
            )
        )
    )
    if before_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                DirectConversation.last_message_at < before_at,
                and_(
                    DirectConversation.last_message_at == before_at,
                    DirectConversation.id < before_id,
                ),
            )
        )
    rows = (
        await session.execute(
            statement.order_by(
                DirectConversation.last_message_at.desc(),
                DirectConversation.id.desc(),
            ).limit(limit + 1)
        )
    ).all()
    has_more = len(rows) > limit
    page = rows[:limit]
    other_ids = {
        other_id
        for conversation, _ in page
        if (other_id := _other_user_id(conversation, auth.user.id)) is not None
    }
    profiles = await _active_profiles(session, other_ids | {auth.user.id})
    protected_ids = await _protected_ids(session, other_ids)
    viewer_blocked, pair_blocked = await _pair_block_state(
        session,
        viewer_user_id=auth.user.id,
        other_user_ids=other_ids,
    )
    context_offers = await _message_context_projections(
        request,
        session,
        storage,
        messages=[message for _, message in page],
        conversations={row.id: row for row, _ in page},
    )
    response_rows: list[InboxConversationResponse] = []
    for conversation, message in page:
        base = _conversation_projection(
            conversation,
            viewer_user_id=auth.user.id,
            profiles=profiles,
            viewer_blocked=viewer_blocked,
            protected_ids=protected_ids,
            pair_blocked=pair_blocked,
        )
        response_rows.append(
            InboxConversationResponse(
                **base.model_dump(),
                latest_message=_message_projection(
                    message,
                    viewer_slot=participant_slot(conversation, auth.user.id),
                    context_offer=context_offers.get(message.id),
                    preview=True,
                ),
            )
        )
    next_cursor = _encode_inbox_cursor(page[-1][0]) if has_more and page else None
    return InboxResponse(conversations=response_rows, next_cursor=next_cursor)


class BlockedCollectorResponse(BaseModel):
    conversation_id: UUID
    blocked_at: datetime
    other_participant: ParticipantResponse


class BlockedCollectorsResponse(BaseModel):
    items: list[BlockedCollectorResponse]
    next_cursor: str | None


@conversation_router.get("/blocked", response_model=BlockedCollectorsResponse)
async def get_blocked_collectors(
    auth: CurrentAuth,
    session: DBSession,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> BlockedCollectorsResponse:
    """List only blocks placed by this account. Never load message bodies or incoming edges."""
    try:
        before_at, before_id = _decode_inbox_cursor(cursor)
    except InvalidMessagingCursorError as error:
        raise auth_error(
            "MESSAGING_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error

    # A block is always placed through a conversation. Its ID is the participant-scoped
    # handle for the existing unblock action even if the other profile is inactive.
    first = DirectConversation.participant_1_user_id
    second = DirectConversation.participant_2_user_id
    statement = (
        select(DirectConversation.id, UserBlock.created_at, UserBlock.blocked_user_id)
        .select_from(UserBlock)
        .join(
            DirectConversation,
            or_(
                and_(first == auth.user.id, second == UserBlock.blocked_user_id),
                and_(second == auth.user.id, first == UserBlock.blocked_user_id),
            ),
        )
        .where(UserBlock.blocker_user_id == auth.user.id)
    )
    if before_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                UserBlock.created_at < before_at,
                and_(UserBlock.created_at == before_at, DirectConversation.id < before_id),
            )
        )
    rows = (
        await session.execute(
            statement.order_by(UserBlock.created_at.desc(), DirectConversation.id.desc()).limit(
                limit + 1
            )
        )
    ).all()
    page = rows[:limit]
    profiles = await _active_profiles(session, {other for _, _, other in page})
    return BlockedCollectorsResponse(
        items=[
            BlockedCollectorResponse(
                conversation_id=conversation_id,
                blocked_at=blocked_at,
                other_participant=_participant_projection(other, profiles),
            )
            for conversation_id, blocked_at, other in page
        ],
        next_cursor=(
            _encode_conversation_cursor(page[-1][1], page[-1][0]) if len(rows) > limit else None
        ),
    )


@conversation_router.get("/unread-count", response_model=UnreadCountResponse)
async def get_unread_count(auth: CurrentAuth, session: DBSession) -> UnreadCountResponse:
    count = await session.scalar(
        select(func.count())
        .select_from(DirectConversation)
        .where(
            or_(
                and_(
                    DirectConversation.participant_1_user_id == auth.user.id,
                    DirectConversation.participant_1_last_incoming_sequence
                    > DirectConversation.participant_1_last_read_sequence,
                ),
                and_(
                    DirectConversation.participant_2_user_id == auth.user.id,
                    DirectConversation.participant_2_last_incoming_sequence
                    > DirectConversation.participant_2_last_read_sequence,
                ),
            )
        )
    )
    return UnreadCountResponse(unread_conversation_count=int(count or 0))


@conversation_router.get(
    "/by-participant/{handle}",
    response_model=ConversationLookupResponse,
)
async def get_conversation_by_participant(
    handle: Annotated[str, Path(min_length=1, max_length=64)],
    auth: CurrentAuth,
    session: DBSession,
) -> ConversationLookupResponse:
    """Resolve an existing live conversation without creating or sending anything."""

    try:
        _, normalized_handle = normalize_public_handle(handle)
    except ValueError as error:
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_404_NOT_FOUND) from error
    target = cast(
        PublicProfile | None,
        await session.scalar(
            select(PublicProfile)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.normalized_handle == normalized_handle,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
        ),
    )
    if target is None or target.owner_user_id == auth.user.id:
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_404_NOT_FOUND)
    first_user_id, second_user_id = sorted((auth.user.id, target.owner_user_id))
    conversation = cast(
        DirectConversation | None,
        await session.scalar(
            select(DirectConversation).where(
                DirectConversation.participant_1_user_id == first_user_id,
                DirectConversation.participant_2_user_id == second_user_id,
            )
        ),
    )
    if conversation is None:
        profiles = await _active_profiles(session, {auth.user.id, target.owner_user_id})
        available, reason = await _ordinary_initiation_available(
            session,
            sender_user_id=auth.user.id,
            recipient_user_id=target.owner_user_id,
            profiles=profiles,
        )
        return ConversationLookupResponse(
            conversation=None,
            new_conversation_available=available,
            reason=reason,
        )
    return ConversationLookupResponse(
        conversation=await _conversation_state(
            session,
            conversation=conversation,
            viewer_user_id=auth.user.id,
        ),
        new_conversation_available=False,
        reason="existing",
    )


@conversation_router.post("", response_model=SendResponse, status_code=status.HTTP_201_CREATED)
async def start_conversation(
    request: Request,
    payload: StartConversationRequest,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> SendResponse:
    if len(payload.body) > DIRECT_MESSAGE_BODY_MAX_LENGTH:
        raise auth_error("MESSAGE_BODY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    require_community_text(payload.body)
    try:
        _, normalized_handle = normalize_public_handle(payload.target_handle)
    except ValueError as error:
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT) from error
    try:
        async with session.begin():
            target = cast(
                PublicProfile | None,
                await session.scalar(
                    select(PublicProfile)
                    .join(User, User.id == PublicProfile.owner_user_id)
                    .where(
                        PublicProfile.normalized_handle == normalized_handle,
                        PublicProfile.status == PublicProfileStatus.ACTIVE,
                        current_public_profile_consent_predicate(PublicProfile),
                        User.status == UserStatus.ACTIVE,
                        User.deleted_at.is_(None),
                    )
                ),
            )
            if target is None or target.owner_user_id == auth.user.id:
                raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
            await _require_send_profiles(
                session,
                first_user_id=auth.user.id,
                second_user_id=target.owner_user_id,
                lock=False,
            )
            result = await create_conversation_with_first_message(
                session,
                sender_user_id=auth.user.id,
                recipient_user_id=target.owner_user_id,
                client_message_id=payload.client_message_id,
                body=payload.body,
                wording_confirmed=payload.wording_confirmed,
            )
            await attach_exchange_context_to_new_message(
                session,
                result=result,
                sender_user_id=auth.user.id,
                intended_recipient_user_id=target.owner_user_id,
                exchange_offer_id=payload.context.offer_id if payload.context else None,
            )
            profiles = await _require_send_profiles(
                session,
                first_user_id=auth.user.id,
                second_user_id=target.owner_user_id,
                lock=True,
            )
            if result.conversation_created:
                # The pair and live profiles are locked, and an exact Exchange
                # invitation (if present) has already been checked above.
                follows = await _recipient_follows(
                    session,
                    recipient_user_id=target.owner_user_id,
                    sender_profile=profiles[auth.user.id],
                    lock_follow=True,
                )
                policy = IncomingMessagePolicy(
                    profiles[target.owner_user_id].incoming_message_policy
                )
                if payload.context is None and not _permits_ordinary_start(policy, follows):
                    raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
                result.conversation.contact_request = not follows
            await _reserve_send(session, sender_user_id=auth.user.id, result=result)
    except Exception as error:
        _raise_send_error(error)
        raise
    conversation = await _conversation_state(
        session,
        conversation=result.conversation,
        viewer_user_id=auth.user.id,
    )
    context_offers = await _message_context_projections(
        request,
        session,
        storage,
        messages=[result.message],
        conversations={result.conversation.id: result.conversation},
    )
    return SendResponse(
        conversation=conversation,
        message=_message_projection(
            result.message,
            viewer_slot=participant_slot(result.conversation, auth.user.id),
            context_offer=context_offers.get(result.message.id),
        ),
        conversation_created=result.conversation_created,
        message_created=result.message_created,
    )


@conversation_router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: CurrentAuth,
    session: DBSession,
) -> ConversationResponse:
    conversation = await _participant_conversation(
        session,
        conversation_id=_parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND"),
        viewer_user_id=auth.user.id,
    )
    return await _conversation_state(
        session,
        conversation=conversation,
        viewer_user_id=auth.user.id,
    )


@conversation_router.get("/{conversation_id}/messages", response_model=MessageHistoryResponse)
async def get_messages(
    request: Request,
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    before_sequence: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> MessageHistoryResponse:
    conversation = await _participant_conversation(
        session,
        conversation_id=_parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND"),
        viewer_user_id=auth.user.id,
    )
    statement = select(DirectMessage).where(DirectMessage.conversation_id == conversation.id)
    if before_sequence is not None:
        statement = statement.where(DirectMessage.sequence_no < before_sequence)
    rows = list(
        await session.scalars(statement.order_by(DirectMessage.sequence_no.desc()).limit(limit + 1))
    )
    has_more = len(rows) > limit
    messages = rows[:limit]
    context_offers = await _message_context_projections(
        request,
        session,
        storage,
        messages=messages,
        conversations={conversation.id: conversation},
    )
    return MessageHistoryResponse(
        messages=[
            _message_projection(
                message,
                viewer_slot=participant_slot(conversation, auth.user.id),
                context_offer=context_offers.get(message.id),
            )
            for message in messages
        ],
        next_before_sequence=messages[-1].sequence_no if has_more and messages else None,
    )


@conversation_router.post("/{conversation_id}/messages", response_model=MessageResponse)
async def post_message(
    request: Request,
    payload: SendMessageRequest,
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MessageResponse:
    return await _send(request, payload, conversation_id, auth, session, storage)


@conversation_router.post("/{conversation_id}/attachments", response_model=MessageResponse)
async def post_attachment(
    request: Request,
    conversation_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MessageResponse:
    # Validate the sender before allocating memory for a binary payload. Recheck
    # the relationship under the ordinary send locks before storing any data.
    async with session.begin():
        conversation = await _participant_conversation(
            session, conversation_id=conversation_id, viewer_user_id=auth.user.id
        )
        state = await _conversation_state(
            session, conversation=conversation, viewer_user_id=auth.user.id
        )
        if not state.send_available or state.contact_request:
            raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_UPLOAD:
            raise auth_error("MESSAGE_FILE_INVALID", status.HTTP_413_CONTENT_TOO_LARGE)
        raw.extend(chunk)
    try:
        upload = AttachmentRequest.model_validate_json(raw)
        file = await asyncio.to_thread(
            decode_file, upload.name, upload.data, upload.photo, request.app.state.settings
        )
    except Exception:
        # Never echo validation inputs or decoder errors containing private data.
        raise auth_error("MESSAGE_FILE_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from None
    payload = SendMessageRequest(
        body=upload.body.strip() or file.name,
        client_message_id=upload.client_message_id,
        wording_confirmed=upload.wording_confirmed,
    )
    return await _send(request, payload, str(conversation_id), auth, session, storage, file)


@conversation_router.get("/{conversation_id}/attachments/{message_id}")
async def get_attachment(
    conversation_id: UUID,
    message_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
    preview: bool = False,
) -> Response:
    await _participant_conversation(
        session, conversation_id=conversation_id, viewer_user_id=auth.user.id
    )
    data = DirectMessage.attachment_preview if preview else DirectMessage.attachment_data
    row = (
        await session.execute(
            select(DirectMessage.attachment_name, data).where(
                DirectMessage.id == message_id,
                DirectMessage.conversation_id == conversation_id,
                DirectMessage.moderation_removed_at.is_(None),
                DirectMessage.attachment_name.is_not(None),
            )
        )
    ).one_or_none()
    if not row or not row[1]:
        raise auth_error("MESSAGE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return Response(
        content=row[1],
        media_type="image/webp" if preview else "application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Content-Disposition": "inline"
            if preview
            else "attachment; filename*=UTF-8''" + quote(row[0], safe=""),
        },
    )


async def _send(
    request: Request,
    payload: SendMessageRequest,
    conversation_id: str,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
    file: PrivateFile | None = None,
) -> MessageResponse:
    if len(payload.body) > DIRECT_MESSAGE_BODY_MAX_LENGTH:
        raise auth_error("MESSAGE_BODY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    require_community_text(payload.body, file.name if file else None)
    parsed_id = _parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND")
    try:
        async with session.begin():
            conversation = await _participant_conversation(
                session,
                conversation_id=parsed_id,
                viewer_user_id=auth.user.id,
            )
            other_id = _other_user_id(conversation, auth.user.id)
            if other_id is None:
                raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
            await _require_send_profiles(
                session,
                first_user_id=auth.user.id,
                second_user_id=other_id,
                lock=False,
            )
            result = await append_message(
                session,
                conversation_id=parsed_id,
                sender_user_id=auth.user.id,
                client_message_id=payload.client_message_id,
                body=payload.body,
                wording_confirmed=payload.wording_confirmed,
            )
            await attach_exchange_context_to_new_message(
                session,
                result=result,
                sender_user_id=auth.user.id,
                intended_recipient_user_id=other_id,
                exchange_offer_id=payload.context.offer_id if payload.context else None,
            )
            await _require_send_profiles(
                session,
                first_user_id=auth.user.id,
                second_user_id=other_id,
                lock=True,
            )
            if file is not None and result.message_created:
                result.message.attachment_name = file.name
                result.message.attachment_size = len(file.data)
                result.message.attachment_photo = file.preview is not None
                result.message.attachment_preview = file.preview
                result.message.attachment_data = file.data
            await _reserve_send(session, sender_user_id=auth.user.id, result=result)
    except Exception as error:
        _raise_send_error(error)
        raise
    context_offers = await _message_context_projections(
        request,
        session,
        storage,
        messages=[result.message],
        conversations={result.conversation.id: result.conversation},
    )
    return _message_projection(
        result.message,
        viewer_slot=participant_slot(result.conversation, auth.user.id),
        context_offer=context_offers.get(result.message.id),
    )


@conversation_router.put("/{conversation_id}/delivered", status_code=204)
async def put_delivered(
    payload: ReadRequest,
    conversation_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> Response:
    async with session.begin():
        conversation = await _participant_conversation(
            session, conversation_id=conversation_id, viewer_user_id=auth.user.id
        )
        await session.refresh(conversation, with_for_update=True)
        _, incoming = _read_sequences(conversation, auth.user.id)
        through = payload.through_sequence
        if through <= 0 or through > incoming:
            raise auth_error("MESSAGING_READ_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        if participant_slot(conversation, auth.user.id) == 1:
            conversation.participant_1_delivered_sequence = max(
                through, conversation.participant_1_delivered_sequence
            )
        else:
            conversation.participant_2_delivered_sequence = max(
                through, conversation.participant_2_delivered_sequence
            )
    return Response(status_code=204)


@conversation_router.put("/{conversation_id}/read", response_model=ReadResponse)
async def put_read(
    payload: ReadRequest,
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> ReadResponse:
    parsed_id = _parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND")
    try:
        async with session.begin():
            await _participant_conversation(
                session,
                conversation_id=parsed_id,
                viewer_user_id=auth.user.id,
            )
            conversation = await advance_read_marker(
                session,
                conversation_id=parsed_id,
                participant_user_id=auth.user.id,
                through_sequence=payload.through_sequence,
            )
    except MessagingSequenceError as error:
        raise auth_error("MESSAGING_READ_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    except (MessagingParticipantError, MessagingConversationUnavailableError) as error:
        raise auth_error("CONVERSATION_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    last_read, last_incoming = _read_sequences(conversation, auth.user.id)
    return ReadResponse(
        last_read_sequence=last_read,
        last_incoming_sequence=last_incoming,
        unread=last_incoming > last_read,
    )


async def _set_block(
    *,
    block: bool,
    conversation_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> BlockResponse:
    try:
        async with session.begin():
            conversation = await _participant_conversation(
                session,
                conversation_id=conversation_id,
                viewer_user_id=auth.user.id,
            )
            other_id = _other_user_id(conversation, auth.user.id)
            if other_id is None:
                raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT)
            if block:
                await create_block(
                    session,
                    blocker_user_id=auth.user.id,
                    blocked_user_id=other_id,
                )
            else:
                await remove_block(
                    session,
                    blocker_user_id=auth.user.id,
                    blocked_user_id=other_id,
                )
    except UserBlockValidationError as error:
        raise auth_error("MESSAGING_UNAVAILABLE", status.HTTP_409_CONFLICT) from error
    state = await _conversation_state(
        session,
        conversation=conversation,
        viewer_user_id=auth.user.id,
    )
    return BlockResponse(
        viewer_blocked_other=state.viewer_blocked_other,
        send_available=state.send_available,
    )


@conversation_router.put("/{conversation_id}/block-other", response_model=BlockResponse)
async def put_block_other(
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> BlockResponse:
    return await _set_block(
        block=True,
        conversation_id=_parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND"),
        auth=auth,
        session=session,
    )


@conversation_router.delete("/{conversation_id}/block-other", response_model=BlockResponse)
async def delete_block_other(
    conversation_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> BlockResponse:
    return await _set_block(
        block=False,
        conversation_id=_parse_uuid(conversation_id, code="CONVERSATION_NOT_FOUND"),
        auth=auth,
        session=session,
    )


@message_router.post(
    "/{message_id}/reports",
    response_model=DirectMessageReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_message_report(
    payload: DirectMessageReportCreate,
    message_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> DirectMessageReportCreateResponse:
    parsed_id = _parse_uuid(message_id, code="MESSAGE_NOT_FOUND")
    try:
        async with session.begin():
            result = await report_direct_message(
                session,
                reporter_user_id=auth.user.id,
                direct_message_id=parsed_id,
                reason=payload.reason,
                details=payload.details,
            )
    except DirectMessageReportForbiddenError as error:
        raise auth_error("MESSAGE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except DirectMessageReportTargetUnavailableError as error:
        raise auth_error("MESSAGE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except DirectMessageReportValidationError as error:
        raise auth_error("MESSAGE_REPORT_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    except MessagingRateLimitedError as error:
        raise auth_error(
            "RATE_LIMITED",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=error.retry_after_seconds,
        ) from error
    return DirectMessageReportCreateResponse(
        message_id=parsed_id,
        created=result.created,
    )


@report_state_router.get("/state", response_model=DirectMessageReportStateResponse)
async def get_message_report_state(
    message_ids: Annotated[
        list[UUID],
        Query(min_length=1, max_length=MAX_REPORT_STATE_MESSAGES),
    ],
    auth: CurrentAuth,
    session: DBSession,
) -> DirectMessageReportStateResponse:
    rows = await session.scalars(
        select(DirectMessageReport.direct_message_id).where(
            DirectMessageReport.reporter_user_id == auth.user.id,
            DirectMessageReport.direct_message_id.in_(message_ids),
        )
    )
    reported = {message_id for message_id in rows if message_id is not None}
    return DirectMessageReportStateResponse(
        reported_message_ids=[message_id for message_id in message_ids if message_id in reported]
    )


def _moderator_summary(entry: DirectMessageModerationEntry) -> ModeratorReportSummaryResponse:
    return ModeratorReportSummaryResponse(
        id=entry.report_id,
        reason=entry.reason,
        reported_at=entry.reported_at,
        reporter_present=entry.reporter_present,
        status="resolved" if entry.resolution is not None else "open",
        outcome=entry.resolution.outcome if entry.resolution is not None else None,
        evidence_state="purged" if entry.evidence_purged_at is not None else "available",
        retention_hold_active=entry.retention_hold_active,
    )


def _moderator_detail(entry: DirectMessageModerationEntry) -> ModeratorReportDetailResponse:
    summary = _moderator_summary(entry)
    return ModeratorReportDetailResponse(
        **summary.model_dump(),
        details=entry.reporter_details,
        evidence_message_body=entry.evidence_message_body,
        evidence_message_created_at=entry.evidence_message_created_at,
        evidence_conversation_created_at=entry.evidence_conversation_created_at,
        sender_identity=(
            ModeratorSenderIdentityResponse(
                handle=entry.sender_identity.handle,
                display_name=entry.sender_identity.display_name,
            )
            if entry.sender_identity is not None
            else None
        ),
        evidence_context=(
            ModeratorExchangeContextEvidenceResponse(
                state=entry.evidence_context_state,
            )
            if entry.evidence_context_kind == EXCHANGE_CONTEXT_KIND
            and entry.evidence_context_state is not None
            else None
        ),
        resolution=(
            ModeratorResolutionResponse(
                outcome=entry.resolution.outcome,
                note=entry.resolution.note,
                created_at=entry.resolution.created_at,
            )
            if entry.resolution is not None
            else None
        ),
        evidence_purge_after=entry.evidence_purge_after,
        evidence_purged_at=entry.evidence_purged_at,
    )


@moderation_router.get("", response_model=ModeratorReportPageResponse)
async def get_moderator_reports(
    auth: ModerationAuth,
    session: DBSession,
    queue_status: Annotated[ModerationQueueStatus, Query(alias="status")] = "open",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ModeratorReportPageResponse:
    try:
        result = await list_direct_message_moderation_reports(
            session,
            moderator_user_id=auth.user.id,
            queue_status=queue_status,
            page=page,
            page_size=page_size,
        )
    except DirectMessageModeratorForbiddenError as error:
        raise auth_error("COMMUNITY_MODERATION_FORBIDDEN", status.HTTP_403_FORBIDDEN) from error
    return ModeratorReportPageResponse(
        reports=[_moderator_summary(entry) for entry in result.reports],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@moderation_router.get("/{report_id}", response_model=ModeratorReportDetailResponse)
async def get_moderator_report(
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationAuth,
    session: DBSession,
) -> ModeratorReportDetailResponse:
    try:
        entry = await get_direct_message_moderation_report(
            session,
            report_id=_parse_uuid(report_id, code="MODERATION_REPORT_NOT_FOUND"),
            moderator_user_id=auth.user.id,
        )
    except DirectMessageReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    return _moderator_detail(entry)


@moderation_router.post("/{report_id}/resolve", response_model=ModeratorReportDetailResponse)
async def post_moderator_report_resolution(
    payload: ModeratorResolveRequest,
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationUnsafeAuth,
    session: DBSession,
) -> ModeratorReportDetailResponse:
    try:
        async with session.begin():
            entry, created = await resolve_direct_message_report(
                session,
                report_id=_parse_uuid(report_id, code="MODERATION_REPORT_NOT_FOUND"),
                moderator_user_id=auth.user.id,
                outcome=payload.outcome,
                note=payload.note,
                request_id=getattr(request.state, "request_id", None),
            )
            if created and payload.outcome == DirectMessageReportResolutionOutcome.MESSAGE_REMOVED:
                report = await session.get(DirectMessageReport, entry.report_id)
                if report is not None:
                    await enqueue_removal_warning(session, request.app.state.settings, report)
            if not created and entry.resolution is not None:
                if entry.resolution.outcome != payload.outcome:
                    raise auth_error("MODERATION_CONFLICT", status.HTTP_409_CONFLICT)
    except DirectMessageReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except DirectMessageReportTargetUnavailableError as error:
        raise auth_error("MODERATION_CONFLICT", status.HTTP_409_CONFLICT) from error
    except DirectMessageReportValidationError as error:
        raise auth_error(
            "MODERATION_RESOLUTION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    return _moderator_detail(entry)
