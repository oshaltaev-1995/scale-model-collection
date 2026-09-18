"""Private durable in-app notifications for trusted discussion events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.config import Settings
from scale_model_collection.mentions import MentionNotificationTarget
from scale_model_collection.models import (
    CollectionItem,
    CommentMention,
    Notification,
    NotificationType,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserStatus,
)
from scale_model_collection.notification_preferences import notification_enabled
from scale_model_collection.privacy import item_visibility
from scale_model_collection.security import utcnow


@dataclass(frozen=True)
class NotificationEntry:
    notification: Notification
    actor: PublicProfile | None
    item: CollectionItem | None
    item_owner_profile: PublicProfile | None
    available: bool


@dataclass(frozen=True)
class NotificationPage:
    entries: list[NotificationEntry]
    total: int


def _idempotency_key(
    *, notification_type: NotificationType, source_comment_id: UUID, recipient_user_id: UUID
) -> str:
    return f"{notification_type.value}:{source_comment_id}:{recipient_user_id}"


async def _emit(
    session: AsyncSession,
    *,
    notification_type: NotificationType,
    recipient_user_id: UUID,
    actor: PublicProfile,
    source_comment: PublicItemComment,
    comment_mention: CommentMention | None = None,
    preference_checked: bool = False,
    settings: Settings | None = None,
) -> UUID | None:
    if actor.owner_user_id == recipient_user_id:
        return None
    if not preference_checked and not await notification_enabled(
        session,
        user_id=recipient_user_id,
        notification_type=notification_type,
    ):
        return None
    notification_id = uuid4()
    statement = (
        pg_insert(Notification)
        .values(
            id=notification_id,
            recipient_user_id=recipient_user_id,
            notification_type=notification_type.value,
            actor_public_profile_id=actor.id,
            collection_item_id=source_comment.collection_item_id,
            source_comment_id=source_comment.id,
            comment_mention_id=comment_mention.id if comment_mention is not None else None,
            idempotency_key=_idempotency_key(
                notification_type=notification_type,
                source_comment_id=source_comment.id,
                recipient_user_id=recipient_user_id,
            ),
        )
        .on_conflict_do_nothing(constraint="uq_notifications_idempotency_key")
        .returning(Notification.id)
    )
    inserted_id = cast(UUID | None, await session.scalar(statement))
    if inserted_id is not None:
        from scale_model_collection.notification_email import enqueue_notification_email

        if settings is not None:
            await enqueue_notification_email(
                session,
                notification_id=inserted_id,
                recipient_user_id=recipient_user_id,
                settings=settings,
            )
    return inserted_id


async def emit_item_comment_created(
    session: AsyncSession,
    *,
    actor: PublicProfile,
    source_comment: PublicItemComment,
    mentions: tuple[MentionNotificationTarget, ...] = (),
    settings: Settings | None = None,
) -> UUID | None:
    """Notify the Item owner once for a foreign root comment."""

    recipient_user_id = await session.scalar(
        select(CollectionItem.owner_user_id).where(
            CollectionItem.id == source_comment.collection_item_id
        )
    )
    if recipient_user_id is None:
        raise RuntimeError("notification target Item disappeared during comment creation")
    return await _emit_discussion_event(
        session,
        base_type=NotificationType.ITEM_COMMENT_CREATED,
        base_recipient_user_id=recipient_user_id,
        actor=actor,
        source_comment=source_comment,
        mentions=mentions,
        settings=settings,
    )


async def emit_comment_reply_created(
    session: AsyncSession,
    *,
    recipient_user_id: UUID,
    actor: PublicProfile,
    source_comment: PublicItemComment,
    mentions: tuple[MentionNotificationTarget, ...] = (),
    settings: Settings | None = None,
) -> UUID | None:
    """Notify only the root author once for a foreign direct reply."""

    return await _emit_discussion_event(
        session,
        base_type=NotificationType.COMMENT_REPLY_CREATED,
        base_recipient_user_id=recipient_user_id,
        actor=actor,
        source_comment=source_comment,
        mentions=mentions,
        settings=settings,
    )


async def _emit_discussion_event(
    session: AsyncSession,
    *,
    base_type: NotificationType,
    base_recipient_user_id: UUID,
    actor: PublicProfile,
    source_comment: PublicItemComment,
    mentions: tuple[MentionNotificationTarget, ...],
    settings: Settings | None,
) -> UUID | None:
    """Emit one base event and preference-aware, non-redundant mention events."""

    base_enabled = actor.owner_user_id != base_recipient_user_id and await notification_enabled(
        session,
        user_id=base_recipient_user_id,
        notification_type=base_type,
    )
    base_notification = None
    if base_enabled:
        base_notification = await _emit(
            session,
            notification_type=base_type,
            recipient_user_id=base_recipient_user_id,
            actor=actor,
            source_comment=source_comment,
            preference_checked=True,
            settings=settings,
        )
    await emit_mentions_created(
        session,
        actor=actor,
        source_comment=source_comment,
        mentions=mentions,
        suppress_recipient_user_id=base_recipient_user_id if base_enabled else None,
        settings=settings,
    )
    return base_notification


async def emit_mentions_created(
    session: AsyncSession,
    *,
    actor: PublicProfile,
    source_comment: PublicItemComment,
    mentions: tuple[MentionNotificationTarget, ...],
    suppress_recipient_user_id: UUID | None = None,
    settings: Settings | None = None,
) -> None:
    """Emit at most one first-time mention notification per recipient/source comment."""

    for target in mentions:
        recipient_user_id = target.profile.owner_user_id
        if recipient_user_id == suppress_recipient_user_id:
            continue
        await _emit(
            session,
            notification_type=NotificationType.MENTION_CREATED,
            recipient_user_id=recipient_user_id,
            actor=actor,
            source_comment=source_comment,
            comment_mention=target.mention,
            settings=settings,
        )


def _effective_predicate(
    *,
    actor: Any,
    actor_user: Any,
    source: Any,
    item: Any,
    item_owner: Any,
    item_owner_profile: Any,
    mention: Any,
    mentioned_profile: Any,
) -> ColumnElement[bool]:
    return and_(
        Notification.actor_public_profile_id.is_not(None),
        actor.id == Notification.actor_public_profile_id,
        actor.status == PublicProfileStatus.ACTIVE,
        actor_user.id == actor.owner_user_id,
        actor_user.status == UserStatus.ACTIVE,
        actor_user.deleted_at.is_(None),
        source.id == Notification.source_comment_id,
        source.author_public_profile_id == Notification.actor_public_profile_id,
        source.deleted_at.is_(None),
        source.moderation_removed_at.is_(None),
        item.id == Notification.collection_item_id,
        item.visibility == ResourceVisibility.PUBLIC,
        item.archived_at.is_(None),
        item.deleted_at.is_(None),
        item_owner.id == item.owner_user_id,
        item_owner.status == UserStatus.ACTIVE,
        item_owner.deleted_at.is_(None),
        item_owner_profile.owner_user_id == item_owner.id,
        item_owner_profile.status == PublicProfileStatus.ACTIVE,
        (
            (
                (Notification.notification_type == NotificationType.ITEM_COMMENT_CREATED)
                & source.parent_comment_id.is_(None)
                & Notification.comment_mention_id.is_(None)
            )
            | (
                (Notification.notification_type == NotificationType.COMMENT_REPLY_CREATED)
                & source.parent_comment_id.is_not(None)
                & Notification.comment_mention_id.is_(None)
            )
            | (
                (Notification.notification_type == NotificationType.MENTION_CREATED)
                & (mention.id == Notification.comment_mention_id)
                & (mention.comment_id == source.id)
                & mention.removed_at.is_(None)
                & (mentioned_profile.id == mention.mentioned_public_profile_id)
                & (mentioned_profile.owner_user_id == Notification.recipient_user_id)
            )
        ),
    )


def _effective_source_query(*, recipient_user_id: UUID, unread_only: bool) -> Select[tuple[UUID]]:
    actor = aliased(PublicProfile)
    actor_user = aliased(User)
    source = aliased(PublicItemComment)
    item = aliased(CollectionItem)
    item_owner = aliased(User)
    item_owner_profile = aliased(PublicProfile)
    mention = aliased(CommentMention)
    mentioned_profile = aliased(PublicProfile)
    statement = (
        select(Notification.id)
        .join(actor, actor.id == Notification.actor_public_profile_id)
        .join(actor_user, actor_user.id == actor.owner_user_id)
        .join(source, source.id == Notification.source_comment_id)
        .join(item, item.id == Notification.collection_item_id)
        .join(item_owner, item_owner.id == item.owner_user_id)
        .join(item_owner_profile, item_owner_profile.owner_user_id == item_owner.id)
        .outerjoin(mention, mention.id == Notification.comment_mention_id)
        .outerjoin(
            mentioned_profile,
            mentioned_profile.id == mention.mentioned_public_profile_id,
        )
        .where(
            Notification.recipient_user_id == recipient_user_id,
            _effective_predicate(
                actor=actor,
                actor_user=actor_user,
                source=source,
                item=item,
                item_owner=item_owner,
                item_owner_profile=item_owner_profile,
                mention=mention,
                mentioned_profile=mentioned_profile,
            ),
        )
    )
    if unread_only:
        statement = statement.where(Notification.read_at.is_(None))
    return statement


def _row_available(
    notification: Notification,
    actor: PublicProfile | None,
    actor_user: User | None,
    source: PublicItemComment | None,
    item: CollectionItem | None,
    item_owner: User | None,
    item_owner_profile: PublicProfile | None,
    mention: CommentMention | None,
    mentioned_profile: PublicProfile | None,
) -> bool:
    if (
        actor is None
        or actor_user is None
        or source is None
        or item is None
        or item_owner is None
        or item_owner_profile is None
    ):
        return False
    base_shape = (
        notification.notification_type == NotificationType.ITEM_COMMENT_CREATED
        and source.parent_comment_id is None
        and notification.comment_mention_id is None
    ) or (
        notification.notification_type == NotificationType.COMMENT_REPLY_CREATED
        and source.parent_comment_id is not None
        and notification.comment_mention_id is None
    )
    mention_shape = (
        notification.notification_type == NotificationType.MENTION_CREATED
        and mention is not None
        and mentioned_profile is not None
        and notification.comment_mention_id == mention.id
        and mention.comment_id == source.id
        and mention.removed_at is None
        and mention.mentioned_public_profile_id == mentioned_profile.id
        and mentioned_profile.owner_user_id == notification.recipient_user_id
    )
    return bool(
        (base_shape or mention_shape)
        and notification.actor_public_profile_id == actor.id
        and source.author_public_profile_id == actor.id
        and source.deleted_at is None
        and source.moderation_removed_at is None
        and actor.status == PublicProfileStatus.ACTIVE
        and actor_user.status == UserStatus.ACTIVE
        and actor_user.deleted_at is None
        and item_visibility(
            item,
            owner=item_owner,
            profile=item_owner_profile,
        ).effectively_public
    )


async def list_notifications(
    session: AsyncSession,
    *,
    recipient_user_id: UUID,
    page: int,
    page_size: int,
) -> NotificationPage:
    actor = aliased(PublicProfile)
    actor_user = aliased(User)
    source = aliased(PublicItemComment)
    item = aliased(CollectionItem)
    item_owner = aliased(User)
    item_owner_profile = aliased(PublicProfile)
    mention = aliased(CommentMention)
    mentioned_profile = aliased(PublicProfile)
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.recipient_user_id == recipient_user_id)
            )
        )
        or 0
    )
    rows = (
        await session.execute(
            select(
                Notification,
                actor,
                actor_user,
                source,
                item,
                item_owner,
                item_owner_profile,
                mention,
                mentioned_profile,
            )
            .outerjoin(actor, actor.id == Notification.actor_public_profile_id)
            .outerjoin(actor_user, actor_user.id == actor.owner_user_id)
            .outerjoin(source, source.id == Notification.source_comment_id)
            .outerjoin(item, item.id == Notification.collection_item_id)
            .outerjoin(item_owner, item_owner.id == item.owner_user_id)
            .outerjoin(item_owner_profile, item_owner_profile.owner_user_id == item_owner.id)
            .outerjoin(mention, mention.id == Notification.comment_mention_id)
            .outerjoin(
                mentioned_profile,
                mentioned_profile.id == mention.mentioned_public_profile_id,
            )
            .where(Notification.recipient_user_id == recipient_user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    entries = []
    for row in rows:
        available = _row_available(*row[:9])
        entries.append(
            NotificationEntry(
                notification=row[0],
                actor=row[1] if available else None,
                item=row[4] if available else None,
                item_owner_profile=row[6] if available else None,
                available=available,
            )
        )
    return NotificationPage(entries=entries, total=total)


async def get_notification_entry(
    session: AsyncSession,
    *,
    notification_id: UUID,
    recipient_user_id: UUID,
) -> NotificationEntry | None:
    """Project one Notification through the same current-availability policy as the inbox."""

    actor = aliased(PublicProfile)
    actor_user = aliased(User)
    source = aliased(PublicItemComment)
    item = aliased(CollectionItem)
    item_owner = aliased(User)
    item_owner_profile = aliased(PublicProfile)
    mention = aliased(CommentMention)
    mentioned_profile = aliased(PublicProfile)
    row = (
        await session.execute(
            select(
                Notification,
                actor,
                actor_user,
                source,
                item,
                item_owner,
                item_owner_profile,
                mention,
                mentioned_profile,
            )
            .outerjoin(actor, actor.id == Notification.actor_public_profile_id)
            .outerjoin(actor_user, actor_user.id == actor.owner_user_id)
            .outerjoin(source, source.id == Notification.source_comment_id)
            .outerjoin(item, item.id == Notification.collection_item_id)
            .outerjoin(item_owner, item_owner.id == item.owner_user_id)
            .outerjoin(item_owner_profile, item_owner_profile.owner_user_id == item_owner.id)
            .outerjoin(mention, mention.id == Notification.comment_mention_id)
            .outerjoin(
                mentioned_profile,
                mentioned_profile.id == mention.mentioned_public_profile_id,
            )
            .where(
                Notification.id == notification_id,
                Notification.recipient_user_id == recipient_user_id,
            )
        )
    ).one_or_none()
    if row is None:
        return None
    available = _row_available(*row[:9])
    return NotificationEntry(
        notification=row[0],
        actor=row[1] if available else None,
        item=row[4] if available else None,
        item_owner_profile=row[6] if available else None,
        available=available,
    )


async def unread_notification_count(session: AsyncSession, *, recipient_user_id: UUID) -> int:
    effective = _effective_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    ).subquery()
    return int((await session.scalar(select(func.count()).select_from(effective))) or 0)


async def mark_notification_read(
    session: AsyncSession,
    *,
    recipient_user_id: UUID,
    notification_id: UUID,
) -> Notification | None:
    notification = await session.scalar(
        select(Notification)
        .where(
            Notification.id == notification_id,
            Notification.recipient_user_id == recipient_user_id,
        )
        .with_for_update()
    )
    if notification is None:
        return None
    if notification.read_at is None:
        notification.read_at = utcnow()
        await session.flush()
    return notification


async def mark_all_notifications_read(session: AsyncSession, *, recipient_user_id: UUID) -> int:
    effective_unread = _effective_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    )
    result = await session.execute(
        update(Notification).where(Notification.id.in_(effective_unread)).values(read_at=utcnow())
    )
    return int(getattr(result, "rowcount", 0) or 0)
