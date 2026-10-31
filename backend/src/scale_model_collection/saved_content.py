"""P5.5 private bookmarks for canonical public Collection and Item resources."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    Collection,
    CollectionItem,
    PublicProfile,
    SavedPublicContent,
    User,
)
from scale_model_collection.privacy import collection_visibility, item_visibility
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.public_profiles import (
    PublicProfileValidationError,
    normalize_public_handle,
)


class SavedTargetUnavailableError(ValueError):
    """The canonical target is not currently public."""


class SelfSaveError(ValueError):
    """The viewer owns the canonical target."""


@dataclass(frozen=True)
class SavedState:
    relationship: SavedPublicContent | None
    self_target: bool


@dataclass(frozen=True)
class SavedEntry:
    relationship: SavedPublicContent
    owner: User | None
    profile: PublicProfile | None
    collection: Collection | None
    item: CollectionItem | None

    @property
    def available(self) -> bool:
        return (
            self.owner is not None
            and self.profile is not None
            and (self.collection is not None or self.item is not None)
        )


@dataclass(frozen=True)
class SavedPage:
    entries: list[SavedEntry]
    total: int


def _normalized_handle(handle: str) -> str:
    try:
        return normalize_public_handle(handle)[1]
    except PublicProfileValidationError as error:
        raise SavedTargetUnavailableError from error


async def _profile_owner(session: AsyncSession, handle: str) -> tuple[PublicProfile, User]:
    row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.normalized_handle == _normalized_handle(handle),
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
    ).one_or_none()
    if row is None:
        raise SavedTargetUnavailableError
    return row[0], row[1]


async def resolve_public_collection(
    session: AsyncSession, *, handle: str, slug: str
) -> tuple[PublicProfile, User, Collection]:
    profile, owner = await _profile_owner(session, handle)
    collection = await session.scalar(
        select(Collection).where(
            Collection.owner_user_id == owner.id,
            Collection.slug == slug,
        )
    )
    if (
        collection is None
        or not collection_visibility(collection, owner=owner, profile=profile).effectively_public
    ):
        raise SavedTargetUnavailableError
    return profile, owner, collection


async def resolve_public_item(
    session: AsyncSession, *, handle: str, item_id: UUID
) -> tuple[PublicProfile, User, CollectionItem]:
    profile, owner = await _profile_owner(session, handle)
    item = await session.scalar(
        select(CollectionItem).where(
            CollectionItem.id == item_id,
            CollectionItem.owner_user_id == owner.id,
        )
    )
    if item is None or not item_visibility(item, owner=owner, profile=profile).effectively_public:
        raise SavedTargetUnavailableError
    return profile, owner, item


async def collection_saved_state(
    session: AsyncSession, *, user_id: UUID, handle: str, slug: str
) -> SavedState:
    _profile, owner, collection = await resolve_public_collection(session, handle=handle, slug=slug)
    if owner.id == user_id:
        return SavedState(None, True)
    relationship = await session.scalar(
        select(SavedPublicContent).where(
            SavedPublicContent.user_id == user_id,
            SavedPublicContent.collection_id == collection.id,
        )
    )
    return SavedState(relationship, False)


async def item_saved_state(
    session: AsyncSession, *, user_id: UUID, handle: str, item_id: UUID
) -> SavedState:
    _profile, owner, item = await resolve_public_item(session, handle=handle, item_id=item_id)
    if owner.id == user_id:
        return SavedState(None, True)
    relationship = await session.scalar(
        select(SavedPublicContent).where(
            SavedPublicContent.user_id == user_id,
            SavedPublicContent.collection_item_id == item.id,
        )
    )
    return SavedState(relationship, False)


async def _insert_saved(
    session: AsyncSession,
    *,
    user_id: UUID,
    collection_id: UUID | None = None,
    item_id: UUID | None = None,
) -> SavedPublicContent:
    constraint = (
        "uq_saved_public_content_user_collection"
        if collection_id is not None
        else "uq_saved_public_content_user_item"
    )
    await session.execute(
        insert(SavedPublicContent)
        .values(
            id=uuid4(),
            user_id=user_id,
            collection_id=collection_id,
            collection_item_id=item_id,
        )
        .on_conflict_do_nothing(constraint=constraint)
    )
    relationship = await session.scalar(
        select(SavedPublicContent).where(
            SavedPublicContent.user_id == user_id,
            (
                SavedPublicContent.collection_id == collection_id
                if collection_id is not None
                else SavedPublicContent.collection_item_id == item_id
            ),
        )
    )
    if relationship is None:
        raise RuntimeError("saved relationship insert did not resolve")
    return relationship


async def save_collection(
    session: AsyncSession, *, user_id: UUID, handle: str, slug: str
) -> SavedPublicContent:
    _profile, owner, collection = await resolve_public_collection(session, handle=handle, slug=slug)
    if owner.id == user_id:
        raise SelfSaveError
    return await _insert_saved(session, user_id=user_id, collection_id=collection.id)


async def save_item(
    session: AsyncSession, *, user_id: UUID, handle: str, item_id: UUID
) -> SavedPublicContent:
    _profile, owner, item = await resolve_public_item(session, handle=handle, item_id=item_id)
    if owner.id == user_id:
        raise SelfSaveError
    return await _insert_saved(session, user_id=user_id, item_id=item.id)


async def remove_saved(session: AsyncSession, *, user_id: UUID, saved_id: UUID) -> bool:
    relationship = await session.scalar(
        select(SavedPublicContent)
        .where(
            SavedPublicContent.id == saved_id,
            SavedPublicContent.user_id == user_id,
        )
        .with_for_update()
    )
    if relationship is None:
        return False
    await session.delete(relationship)
    await session.flush()
    return True


async def saved_relations_for_targets(
    session: AsyncSession,
    *,
    user_id: UUID,
    collection_ids: list[UUID],
    item_ids: list[UUID],
) -> tuple[dict[UUID, SavedPublicContent], dict[UUID, SavedPublicContent]]:
    predicates = []
    if collection_ids:
        predicates.append(SavedPublicContent.collection_id.in_(collection_ids))
    if item_ids:
        predicates.append(SavedPublicContent.collection_item_id.in_(item_ids))
    if not predicates:
        return {}, {}
    rows = list(
        await session.scalars(
            select(SavedPublicContent).where(
                SavedPublicContent.user_id == user_id,
                or_(*predicates),
            )
        )
    )
    return (
        {row.collection_id: row for row in rows if row.collection_id is not None},
        {row.collection_item_id: row for row in rows if row.collection_item_id is not None},
    )


async def list_saved(
    session: AsyncSession,
    *,
    user_id: UUID,
    kind: Literal["all", "collection", "item"],
    page: int,
    page_size: int,
) -> SavedPage:
    predicates = [SavedPublicContent.user_id == user_id]
    if kind == "collection":
        predicates.append(SavedPublicContent.collection_id.is_not(None))
    elif kind == "item":
        predicates.append(SavedPublicContent.collection_item_id.is_not(None))
    total = int(
        (
            await session.scalar(
                select(func.count()).select_from(SavedPublicContent).where(*predicates)
            )
        )
        or 0
    )
    relationships = list(
        await session.scalars(
            select(SavedPublicContent)
            .where(*predicates)
            .order_by(SavedPublicContent.created_at.desc(), SavedPublicContent.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    entries = await saved_entries_for_relationships(session, relationships=relationships)
    return SavedPage(entries=entries, total=total)


async def saved_entries_for_relationships(
    session: AsyncSession,
    *,
    relationships: list[SavedPublicContent],
) -> list[SavedEntry]:
    """Resolve one bounded page using the established current public policy."""

    collection_ids = [row.collection_id for row in relationships if row.collection_id]
    item_ids = [row.collection_item_id for row in relationships if row.collection_item_id]
    collections = {
        row.id: row
        for row in await session.scalars(
            select(Collection).where(Collection.id.in_(collection_ids))
        )
    }
    items = {
        row.id: row
        for row in await session.scalars(
            select(CollectionItem).where(CollectionItem.id.in_(item_ids))
        )
    }
    owner_ids = {target.owner_user_id for target in collections.values()}
    owner_ids.update(target.owner_user_id for target in items.values())
    owners = {
        row.id: row for row in await session.scalars(select(User).where(User.id.in_(owner_ids)))
    }
    profiles = {
        row.owner_user_id: row
        for row in await session.scalars(
            select(PublicProfile).where(
                PublicProfile.owner_user_id.in_(owner_ids),
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
    }
    entries: list[SavedEntry] = []
    for relationship in relationships:
        collection = (
            collections.get(relationship.collection_id) if relationship.collection_id else None
        )
        item = (
            items.get(relationship.collection_item_id) if relationship.collection_item_id else None
        )
        target_owner_id = (
            collection.owner_user_id
            if collection is not None
            else item.owner_user_id
            if item is not None
            else None
        )
        owner = owners.get(target_owner_id) if target_owner_id else None
        profile = profiles.get(target_owner_id) if target_owner_id else None
        collection_available = bool(
            collection
            and owner
            and collection_visibility(collection, owner=owner, profile=profile).effectively_public
        )
        item_available = bool(
            item
            and owner
            and item_visibility(item, owner=owner, profile=profile).effectively_public
        )
        entries.append(
            SavedEntry(
                relationship=relationship,
                owner=owner if collection_available or item_available else None,
                profile=profile if collection_available or item_available else None,
                collection=collection if collection_available else None,
                item=item if item_available else None,
            )
        )
    return entries
