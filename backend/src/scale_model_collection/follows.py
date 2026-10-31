"""P5.1 one-way private follow relationship services."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.messaging_blocks import lock_user_pair, user_block_exists_between
from scale_model_collection.models import (
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
    public_profile_consent_is_current,
)
from scale_model_collection.public_profiles import (
    PublicProfileValidationError,
    normalize_public_handle,
)


class FollowTargetUnavailableError(ValueError):
    """The requested public target does not currently resolve."""


class SelfFollowError(ValueError):
    """The actor owns the target PublicProfile."""


@dataclass(frozen=True)
class FollowMutationResult:
    follow: PublicProfileFollow
    profile: PublicProfile
    target_owner_id: UUID
    created: bool


@dataclass(frozen=True)
class FollowViewerState:
    profile: PublicProfile
    is_following: bool
    may_follow: bool
    self_profile: bool
    blocked: bool


@dataclass(frozen=True)
class FollowingEntry:
    follow: PublicProfileFollow
    profile: PublicProfile | None


@dataclass(frozen=True)
class FollowingPage:
    entries: list[FollowingEntry]
    total: int


@dataclass(frozen=True)
class IncomingFollowEntry:
    follow: PublicProfileFollow
    profile: PublicProfile | None


@dataclass(frozen=True)
class IncomingFollowPage:
    entries: list[IncomingFollowEntry]
    total: int
    has_more: bool


def _normalized_handle(handle: str) -> str:
    try:
        return normalize_public_handle(handle)[1]
    except PublicProfileValidationError as error:
        raise FollowTargetUnavailableError from error


async def _active_target(
    session: AsyncSession, handle: str, *, lock: bool = False
) -> tuple[PublicProfile, User]:
    statement = (
        select(PublicProfile, User)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.normalized_handle == _normalized_handle(handle),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).one_or_none()
    if row is None:
        raise FollowTargetUnavailableError
    return row[0], row[1]


async def follow_profile(
    session: AsyncSession, *, follower_user_id: UUID, handle: str
) -> FollowMutationResult:
    profile, target_owner = await _active_target(session, handle)
    if target_owner.id == follower_user_id:
        raise SelfFollowError
    await lock_user_pair(session, follower_user_id, target_owner.id)
    profile, target_owner = await _active_target(session, handle, lock=True)
    if await user_block_exists_between(
        session,
        first_user_id=follower_user_id,
        second_user_id=target_owner.id,
    ):
        raise FollowTargetUnavailableError
    existing = await session.scalar(
        select(PublicProfileFollow).where(
            PublicProfileFollow.follower_user_id == follower_user_id,
            PublicProfileFollow.followed_public_profile_id == profile.id,
        )
    )
    if existing is not None:
        return FollowMutationResult(existing, profile, target_owner.id, False)
    follow = PublicProfileFollow(
        follower_user_id=follower_user_id,
        followed_public_profile_id=profile.id,
    )
    session.add(follow)
    await session.flush()
    return FollowMutationResult(follow, profile, target_owner.id, True)


async def unfollow_profile(
    session: AsyncSession, *, follower_user_id: UUID, handle: str
) -> tuple[PublicProfileFollow | None, UUID | None]:
    normalized = _normalized_handle(handle)
    snapshot = (
        await session.execute(
            select(PublicProfileFollow, PublicProfile.owner_user_id)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.follower_user_id == follower_user_id,
                PublicProfile.normalized_handle == normalized,
            )
        )
    ).one_or_none()
    if snapshot is None:
        return None, None
    _, target_owner_id = snapshot
    await lock_user_pair(session, follower_user_id, target_owner_id)
    row = (
        await session.execute(
            select(PublicProfileFollow, PublicProfile.owner_user_id)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.follower_user_id == follower_user_id,
                PublicProfile.normalized_handle == normalized,
            )
            .with_for_update(of=PublicProfileFollow)
        )
    ).one_or_none()
    if row is None:
        return None, None
    follow, target_owner_id = row
    await session.delete(follow)
    await session.flush()
    return follow, target_owner_id


async def remove_follow_relationship(
    session: AsyncSession, *, follower_user_id: UUID, follow_id: UUID
) -> tuple[PublicProfileFollow | None, UUID | None]:
    snapshot = (
        await session.execute(
            select(PublicProfileFollow, PublicProfile.owner_user_id)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.id == follow_id,
                PublicProfileFollow.follower_user_id == follower_user_id,
            )
        )
    ).one_or_none()
    if snapshot is None:
        return None, None
    _, target_owner_id = snapshot
    await lock_user_pair(session, follower_user_id, target_owner_id)
    row = (
        await session.execute(
            select(PublicProfileFollow, PublicProfile.owner_user_id)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.id == follow_id,
                PublicProfileFollow.follower_user_id == follower_user_id,
            )
            .with_for_update(of=PublicProfileFollow)
        )
    ).one_or_none()
    if row is None:
        return None, None
    follow, target_owner_id = row
    await session.delete(follow)
    await session.flush()
    return follow, target_owner_id


async def viewer_follow_state(
    session: AsyncSession, *, viewer_user_id: UUID, handle: str
) -> FollowViewerState:
    profile, owner = await _active_target(session, handle)
    self_profile = owner.id == viewer_user_id
    is_following = False
    blocked = False
    if not self_profile:
        is_following = (
            await session.scalar(
                select(func.count())
                .select_from(PublicProfileFollow)
                .where(
                    PublicProfileFollow.follower_user_id == viewer_user_id,
                    PublicProfileFollow.followed_public_profile_id == profile.id,
                )
            )
            or 0
        ) > 0
        blocked = await user_block_exists_between(
            session,
            first_user_id=viewer_user_id,
            second_user_id=owner.id,
        )
    return FollowViewerState(
        profile=profile,
        is_following=is_following,
        may_follow=not self_profile and not blocked,
        self_profile=self_profile,
        blocked=blocked,
    )


async def list_following(
    session: AsyncSession,
    *,
    follower_user_id: UUID,
    page: int,
    page_size: int,
) -> FollowingPage:
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(PublicProfileFollow)
                .where(PublicProfileFollow.follower_user_id == follower_user_id)
            )
        )
        or 0
    )
    rows = (
        await session.execute(
            select(PublicProfileFollow, PublicProfile, User)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(PublicProfileFollow.follower_user_id == follower_user_id)
            .order_by(PublicProfileFollow.created_at.desc(), PublicProfileFollow.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    target_owner_ids = {owner.id for _, _, owner in rows}
    blocked_owner_ids: set[UUID] = set()
    if target_owner_ids:
        block_rows = (
            await session.execute(
                select(UserBlock.blocker_user_id, UserBlock.blocked_user_id).where(
                    or_(
                        and_(
                            UserBlock.blocker_user_id == follower_user_id,
                            UserBlock.blocked_user_id.in_(target_owner_ids),
                        ),
                        and_(
                            UserBlock.blocked_user_id == follower_user_id,
                            UserBlock.blocker_user_id.in_(target_owner_ids),
                        ),
                    )
                )
            )
        ).all()
        blocked_owner_ids = {
            blocked if blocker == follower_user_id else blocker for blocker, blocked in block_rows
        }
    entries: list[FollowingEntry] = []
    for follow, profile, owner in rows:
        visible = (
            profile.status == PublicProfileStatus.ACTIVE
            and owner.status == UserStatus.ACTIVE
            and owner.deleted_at is None
            and owner.id not in blocked_owner_ids
            and await public_profile_consent_is_current(session, profile)
        )
        entries.append(FollowingEntry(follow=follow, profile=profile if visible else None))
    return FollowingPage(entries=entries, total=total)


async def effective_followed_profile_ids(
    session: AsyncSession, *, follower_user_id: UUID
) -> list[UUID]:
    """Return active targets for later consumers without implementing a Feed."""

    follower = aliased(User)
    target_owner = aliased(User)
    return list(
        await session.scalars(
            select(PublicProfile.id)
            .join(
                PublicProfileFollow,
                PublicProfileFollow.followed_public_profile_id == PublicProfile.id,
            )
            .join(target_owner, target_owner.id == PublicProfile.owner_user_id)
            .join(follower, follower.id == PublicProfileFollow.follower_user_id)
            .where(
                PublicProfileFollow.follower_user_id == follower_user_id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                target_owner.status == UserStatus.ACTIVE,
                target_owner.deleted_at.is_(None),
                follower.status == UserStatus.ACTIVE,
                follower.deleted_at.is_(None),
                ~exists(
                    select(UserBlock.id).where(
                        or_(
                            and_(
                                UserBlock.blocker_user_id == follower_user_id,
                                UserBlock.blocked_user_id == PublicProfile.owner_user_id,
                            ),
                            and_(
                                UserBlock.blocked_user_id == follower_user_id,
                                UserBlock.blocker_user_id == PublicProfile.owner_user_id,
                            ),
                        )
                    )
                ),
            )
            .order_by(PublicProfileFollow.created_at.desc(), PublicProfileFollow.id)
        )
    )


async def list_incoming_follows(
    session: AsyncSession,
    *,
    target_owner_user_id: UUID,
    limit: int,
    before_created_at: datetime | None = None,
    before_id: UUID | None = None,
) -> IncomingFollowPage:
    """Return a bounded private owner projection of incoming stored relationships."""

    target_profile_id = await session.scalar(
        select(PublicProfile.id).where(PublicProfile.owner_user_id == target_owner_user_id)
    )
    if target_profile_id is None:
        return IncomingFollowPage(entries=[], total=0, has_more=False)

    target_predicate = PublicProfileFollow.followed_public_profile_id == target_profile_id
    total = int(
        (
            await session.scalar(
                select(func.count()).select_from(PublicProfileFollow).where(target_predicate)
            )
        )
        or 0
    )
    statement = select(PublicProfileFollow).where(target_predicate)
    if before_created_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                PublicProfileFollow.created_at < before_created_at,
                and_(
                    PublicProfileFollow.created_at == before_created_at,
                    PublicProfileFollow.id < before_id,
                ),
            )
        )
    follows = list(
        await session.scalars(
            statement.order_by(
                PublicProfileFollow.created_at.desc(),
                PublicProfileFollow.id.desc(),
            ).limit(limit + 1)
        )
    )
    page_rows = follows[:limit]
    follower_ids = {follow.follower_user_id for follow in page_rows}
    profiles: dict[UUID, PublicProfile] = {}
    if follower_ids:
        profile_rows = list(
            await session.scalars(
                select(PublicProfile)
                .join(User, User.id == PublicProfile.owner_user_id)
                .where(
                    PublicProfile.owner_user_id.in_(follower_ids),
                    PublicProfile.status == PublicProfileStatus.ACTIVE,
                    current_public_profile_consent_predicate(PublicProfile),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                    ~exists(
                        select(UserBlock.id).where(
                            or_(
                                and_(
                                    UserBlock.blocker_user_id == target_owner_user_id,
                                    UserBlock.blocked_user_id == PublicProfile.owner_user_id,
                                ),
                                and_(
                                    UserBlock.blocked_user_id == target_owner_user_id,
                                    UserBlock.blocker_user_id == PublicProfile.owner_user_id,
                                ),
                            )
                        )
                    ),
                )
            )
        )
        profiles = {profile.owner_user_id: profile for profile in profile_rows}
    return IncomingFollowPage(
        entries=[
            IncomingFollowEntry(follow=follow, profile=profiles.get(follow.follower_user_id))
            for follow in page_rows
        ],
        total=total,
        has_more=len(follows) > limit,
    )


async def remove_incoming_follow_relationship(
    session: AsyncSession,
    *,
    target_owner_user_id: UUID,
    follow_id: UUID,
) -> PublicProfileFollow | None:
    """Remove only the exact incoming edge targeting the current owner's profile."""

    snapshot = (
        await session.execute(
            select(PublicProfileFollow)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.id == follow_id,
                PublicProfile.owner_user_id == target_owner_user_id,
            )
        )
    ).scalar_one_or_none()
    if snapshot is None:
        return None
    await lock_user_pair(session, target_owner_user_id, snapshot.follower_user_id)
    follow = (
        await session.execute(
            select(PublicProfileFollow)
            .join(
                PublicProfile,
                PublicProfile.id == PublicProfileFollow.followed_public_profile_id,
            )
            .where(
                PublicProfileFollow.id == follow_id,
                PublicProfile.owner_user_id == target_owner_user_id,
            )
            .with_for_update(of=PublicProfileFollow)
        )
    ).scalar_one_or_none()
    if follow is None:
        return None
    await session.delete(follow)
    await session.flush()
    return follow
