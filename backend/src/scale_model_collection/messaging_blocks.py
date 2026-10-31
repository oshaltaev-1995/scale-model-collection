"""Directed User blocks with symmetric pairwise social suppression."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import User, UserBlock


class UserBlockValidationError(ValueError):
    """A block edge is self-directed or references an unavailable User."""


@dataclass(frozen=True)
class UserBlockResult:
    block: UserBlock | None
    changed: bool


def _ordered_pair(first: UUID, second: UUID) -> tuple[UUID, UUID]:
    if first == second:
        raise UserBlockValidationError("a User cannot block themselves")
    return (first, second) if first.int < second.int else (second, first)


async def lock_user_pair(session: AsyncSession, first: UUID, second: UUID) -> None:
    """Serialize pairwise Follow/Block/Messaging mutations in one UUID order."""

    ordered = _ordered_pair(first, second)
    found = tuple(
        await session.scalars(
            select(User.id).where(User.id.in_(ordered)).order_by(User.id).with_for_update()
        )
    )
    if found != ordered:
        raise UserBlockValidationError("a block participant is unavailable")


async def create_block(
    session: AsyncSession,
    *,
    blocker_user_id: UUID,
    blocked_user_id: UUID,
) -> UserBlockResult:
    """Create one directed edge while serializing against messaging sends for the pair."""

    await lock_user_pair(session, blocker_user_id, blocked_user_id)
    block_id = uuid4()
    inserted_id = await session.scalar(
        pg_insert(UserBlock)
        .values(
            id=block_id,
            blocker_user_id=blocker_user_id,
            blocked_user_id=blocked_user_id,
        )
        .on_conflict_do_nothing(
            index_elements=[UserBlock.blocker_user_id, UserBlock.blocked_user_id]
        )
        .returning(UserBlock.id)
    )
    block = await session.scalar(
        select(UserBlock).where(
            UserBlock.blocker_user_id == blocker_user_id,
            UserBlock.blocked_user_id == blocked_user_id,
        )
    )
    return UserBlockResult(block=block, changed=inserted_id is not None)


async def remove_block(
    session: AsyncSession,
    *,
    blocker_user_id: UUID,
    blocked_user_id: UUID,
) -> UserBlockResult:
    """Remove only the actor's exact directed edge; a reciprocal edge is untouched."""

    await lock_user_pair(session, blocker_user_id, blocked_user_id)
    removed = await session.scalar(
        delete(UserBlock)
        .where(
            UserBlock.blocker_user_id == blocker_user_id,
            UserBlock.blocked_user_id == blocked_user_id,
        )
        .returning(UserBlock)
    )
    return UserBlockResult(block=removed, changed=removed is not None)


async def is_blocked(
    session: AsyncSession,
    *,
    blocker_user_id: UUID,
    blocked_user_id: UUID,
) -> bool:
    """Return directed private block state."""

    if blocker_user_id == blocked_user_id:
        return False
    return (
        await session.scalar(
            select(UserBlock.id).where(
                UserBlock.blocker_user_id == blocker_user_id,
                UserBlock.blocked_user_id == blocked_user_id,
            )
        )
        is not None
    )


async def user_block_exists_between(
    session: AsyncSession,
    *,
    first_user_id: UUID,
    second_user_id: UUID,
) -> bool:
    """Return whether either directed edge suppresses pairwise social effects."""

    if first_user_id == second_user_id:
        return False
    return (
        await session.scalar(
            select(UserBlock.id)
            .where(
                or_(
                    (
                        (UserBlock.blocker_user_id == first_user_id)
                        & (UserBlock.blocked_user_id == second_user_id)
                    ),
                    (
                        (UserBlock.blocker_user_id == second_user_id)
                        & (UserBlock.blocked_user_id == first_user_id)
                    ),
                )
            )
            .limit(1)
        )
        is not None
    )


async def messaging_block_exists_between(
    session: AsyncSession,
    *,
    first_user_id: UUID,
    second_user_id: UUID,
) -> bool:
    """Backward-compatible messaging name for the shared symmetric predicate."""

    return await user_block_exists_between(
        session,
        first_user_id=first_user_id,
        second_user_id=second_user_id,
    )
