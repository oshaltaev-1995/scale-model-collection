"""Private durable in-app notifications for trusted discussion events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import and_, exists, func, or_, select, update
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
    Post,
    PostAudience,
    PostComment,
    PublicItemComment,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.notification_preferences import notification_enabled
from scale_model_collection.privacy import item_visibility
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.security import utcnow


@dataclass(frozen=True)
class NotificationEntry:
    notification: Notification
    actor: PublicProfile | None
    item: CollectionItem | None
    item_owner_profile: PublicProfile | None
    post: Post | None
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
        current_public_profile_consent_predicate(actor),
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
        current_public_profile_consent_predicate(item_owner_profile),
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


def _effective_community_source_query(
    *, recipient_user_id: UUID, unread_only: bool
) -> Select[tuple[UUID]]:
    actor = aliased(PublicProfile)
    actor_user = aliased(User)
    comment = aliased(PostComment)
    post = aliased(Post)
    author_profile = aliased(PublicProfile)
    author_user = aliased(User)
    block = aliased(UserBlock)
    followed = exists(
        select(PublicProfileFollow.followed_public_profile_id).where(
            PublicProfileFollow.follower_user_id == recipient_user_id,
            PublicProfileFollow.followed_public_profile_id == author_profile.id,
        )
    )
    blocked = exists(
        select(block.blocker_user_id).where(
            or_(
                and_(
                    block.blocker_user_id == recipient_user_id,
                    block.blocked_user_id == post.author_user_id,
                ),
                and_(
                    block.blocker_user_id == post.author_user_id,
                    block.blocked_user_id == recipient_user_id,
                ),
            )
        )
    )
    statement = (
        select(Notification.id)
        .select_from(Notification)
        .join(actor, actor.id == Notification.actor_public_profile_id)
        .join(actor_user, actor_user.id == actor.owner_user_id)
        .join(comment, comment.id == Notification.community_comment_id)
        .join(post, post.id == Notification.community_post_id)
        .outerjoin(
            author_profile,
            and_(
                author_profile.id == post.author_public_profile_id,
                current_public_profile_consent_predicate(author_profile),
            ),
        )
        .outerjoin(author_user, author_user.id == post.author_user_id)
        .where(
            Notification.recipient_user_id == recipient_user_id,
            Notification.notification_type.in_(
                [
                    NotificationType.COMMUNITY_POST_COMMENT_CREATED,
                    NotificationType.COMMUNITY_COMMENT_REPLY_CREATED,
                ]
            ),
            actor.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(actor),
            actor_user.status == UserStatus.ACTIVE,
            actor_user.deleted_at.is_(None),
            comment.post_id == post.id,
            comment.author_public_profile_id == actor.id,
            comment.deleted_at.is_(None),
            comment.moderation_removed_at.is_(None),
            comment.body.is_not(None),
            post.deleted_at.is_(None),
            post.moderation_removed_at.is_(None),
            post.body.is_not(None),
            ~blocked,
            or_(
                post.author_user_id == recipient_user_id,
                and_(
                    post.author_erased_at.is_not(None),
                    post.audience == PostAudience.PUBLIC,
                ),
                and_(
                    author_profile.id.is_not(None),
                    author_profile.status == PublicProfileStatus.ACTIVE,
                    author_user.id.is_not(None),
                    author_user.status == UserStatus.ACTIVE,
                    author_user.deleted_at.is_(None),
                    or_(post.audience == PostAudience.PUBLIC, followed),
                ),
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


async def _community_notification_contexts(
    session: AsyncSession,
    *,
    notifications: list[Notification],
    recipient_user_id: UUID,
) -> dict[UUID, tuple[PublicProfile, Post]]:
    """Resolve Community notification sources set-wise and fail closed on privacy changes."""

    community = [
        row
        for row in notifications
        if row.notification_type
        in {
            NotificationType.COMMUNITY_POST_COMMENT_CREATED,
            NotificationType.COMMUNITY_COMMENT_REPLY_CREATED,
        }
        and row.community_post_id is not None
        and row.community_comment_id is not None
        and row.actor_public_profile_id is not None
    ]
    if not community:
        return {}
    post_ids = {row.community_post_id for row in community}
    comment_ids = {row.community_comment_id for row in community}
    actor_profile_ids = {row.actor_public_profile_id for row in community}
    posts = {
        row.id: row for row in await session.scalars(select(Post).where(Post.id.in_(post_ids)))
    }
    comments = {
        row.id: row
        for row in await session.scalars(select(PostComment).where(PostComment.id.in_(comment_ids)))
    }
    actors = {
        profile.id: (profile, user)
        for profile, user in (
            await session.execute(
                select(PublicProfile, User)
                .join(User, User.id == PublicProfile.owner_user_id)
                .where(
                    PublicProfile.id.in_(actor_profile_ids),
                    current_public_profile_consent_predicate(PublicProfile),
                )
            )
        ).all()
    }
    author_ids = {row.author_user_id for row in posts.values() if row.author_user_id is not None}
    author_profile_ids = {
        row.author_public_profile_id
        for row in posts.values()
        if row.author_public_profile_id is not None
    }
    author_profiles = {
        row.id: row
        for row in await session.scalars(
            select(PublicProfile).where(
                PublicProfile.id.in_(author_profile_ids),
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
    }
    author_users = {
        row.id: row for row in await session.scalars(select(User).where(User.id.in_(author_ids)))
    }
    follows = set(
        await session.scalars(
            select(PublicProfileFollow.followed_public_profile_id).where(
                PublicProfileFollow.follower_user_id == recipient_user_id,
                PublicProfileFollow.followed_public_profile_id.in_(author_profile_ids),
            )
        )
    )
    blocked_ids = set(
        await session.scalars(
            select(UserBlock.blocked_user_id).where(
                UserBlock.blocker_user_id == recipient_user_id,
                UserBlock.blocked_user_id.in_(author_ids),
            )
        )
    ) | set(
        await session.scalars(
            select(UserBlock.blocker_user_id).where(
                UserBlock.blocked_user_id == recipient_user_id,
                UserBlock.blocker_user_id.in_(author_ids),
            )
        )
    )
    result: dict[UUID, tuple[PublicProfile, Post]] = {}
    for notification in community:
        if (
            notification.community_post_id is None
            or notification.community_comment_id is None
            or notification.actor_public_profile_id is None
        ):
            continue
        post = posts.get(notification.community_post_id)
        comment = comments.get(notification.community_comment_id)
        actor_pair = actors.get(notification.actor_public_profile_id)
        if post is None or comment is None or actor_pair is None:
            continue
        actor, actor_user = actor_pair
        if (
            comment.post_id != post.id
            or comment.author_public_profile_id != actor.id
            or comment.deleted_at is not None
            or comment.moderation_removed_at is not None
            or comment.body is None
            or actor.status != PublicProfileStatus.ACTIVE
            or actor_user.status != UserStatus.ACTIVE
            or actor_user.deleted_at is not None
            or post.deleted_at is not None
            or post.moderation_removed_at is not None
            or post.body is None
            or post.author_user_id in blocked_ids
        ):
            continue
        owner_access = post.author_user_id == recipient_user_id
        erased_public = post.author_erased_at is not None and post.audience == PostAudience.PUBLIC
        profile = (
            author_profiles.get(post.author_public_profile_id)
            if post.author_public_profile_id is not None
            else None
        )
        author_user = (
            author_users.get(post.author_user_id) if post.author_user_id is not None else None
        )
        visible_active = (
            profile is not None
            and author_user is not None
            and profile.status == PublicProfileStatus.ACTIVE
            and author_user.status == UserStatus.ACTIVE
            and author_user.deleted_at is None
            and (post.audience == PostAudience.PUBLIC or profile.id in follows)
        )
        if owner_access or erased_public or visible_active:
            result[notification.id] = (actor, post)
    return result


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
            .select_from(Notification)
            .outerjoin(
                actor,
                and_(
                    actor.id == Notification.actor_public_profile_id,
                    current_public_profile_consent_predicate(actor),
                ),
            )
            .outerjoin(actor_user, actor_user.id == actor.owner_user_id)
            .outerjoin(source, source.id == Notification.source_comment_id)
            .outerjoin(item, item.id == Notification.collection_item_id)
            .outerjoin(item_owner, item_owner.id == item.owner_user_id)
            .outerjoin(
                item_owner_profile,
                and_(
                    item_owner_profile.owner_user_id == item_owner.id,
                    current_public_profile_consent_predicate(item_owner_profile),
                ),
            )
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
    community_contexts = await _community_notification_contexts(
        session,
        notifications=[row[0] for row in rows],
        recipient_user_id=recipient_user_id,
    )
    entries = []
    for row in rows:
        community_context = community_contexts.get(row[0].id)
        available = community_context is not None or _row_available(*row[:9])
        entries.append(
            NotificationEntry(
                notification=row[0],
                actor=(
                    community_context[0]
                    if community_context is not None
                    else row[1]
                    if available
                    else None
                ),
                item=row[4] if available and community_context is None else None,
                item_owner_profile=row[6] if available and community_context is None else None,
                post=community_context[1] if community_context is not None else None,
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
            .select_from(Notification)
            .outerjoin(
                actor,
                and_(
                    actor.id == Notification.actor_public_profile_id,
                    current_public_profile_consent_predicate(actor),
                ),
            )
            .outerjoin(actor_user, actor_user.id == actor.owner_user_id)
            .outerjoin(source, source.id == Notification.source_comment_id)
            .outerjoin(item, item.id == Notification.collection_item_id)
            .outerjoin(item_owner, item_owner.id == item.owner_user_id)
            .outerjoin(
                item_owner_profile,
                and_(
                    item_owner_profile.owner_user_id == item_owner.id,
                    current_public_profile_consent_predicate(item_owner_profile),
                ),
            )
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
    community_context = (
        await _community_notification_contexts(
            session,
            notifications=[row[0]],
            recipient_user_id=recipient_user_id,
        )
    ).get(row[0].id)
    available = community_context is not None or _row_available(*row[:9])
    return NotificationEntry(
        notification=row[0],
        actor=(
            community_context[0] if community_context is not None else row[1] if available else None
        ),
        item=row[4] if available and community_context is None else None,
        item_owner_profile=row[6] if available and community_context is None else None,
        post=community_context[1] if community_context is not None else None,
        available=available,
    )


async def unread_notification_count(session: AsyncSession, *, recipient_user_id: UUID) -> int:
    effective_legacy = _effective_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    ).subquery()
    effective_community = _effective_community_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    ).subquery()
    legacy = int((await session.scalar(select(func.count()).select_from(effective_legacy))) or 0)
    community = int(
        (await session.scalar(select(func.count()).select_from(effective_community))) or 0
    )
    return legacy + community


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
    effective_legacy_unread = _effective_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    )
    effective_community_unread = _effective_community_source_query(
        recipient_user_id=recipient_user_id,
        unread_only=True,
    )
    result = await session.execute(
        update(Notification)
        .where(
            Notification.recipient_user_id == recipient_user_id,
            Notification.read_at.is_(None),
            or_(
                Notification.id.in_(effective_legacy_unread),
                Notification.id.in_(effective_community_unread),
            ),
        )
        .values(read_at=utcnow())
    )
    return int(getattr(result, "rowcount", 0) or 0)
