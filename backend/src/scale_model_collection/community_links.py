"""Typed Community link validation and set-wise privacy-safe projection."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_display_names import catalogue_item_display_name
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    Collection,
    CollectionItem,
    PostLinkedObject,
    PostLinkedObjectKind,
    PublicProfile,
    ResourceVisibility,
    User,
)
from scale_model_collection.privacy import collection_visibility, item_visibility
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.storage import ObjectStorage, StorageError

LinkKind = Literal["catalogue_item", "collection_item", "collection"]
LinkRole = Literal["subject", "reference"]


class CommunityLinkError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class RequestedLink:
    kind: LinkKind
    target_id: UUID
    role: LinkRole


@dataclass(frozen=True)
class ValidatedLink:
    kind: LinkKind
    target_id: UUID
    role: LinkRole


@dataclass(frozen=True)
class LinkedObjectImageProjection:
    url: str
    expires_at: object
    media_type: str
    width: int
    height: int
    alt_text: str


@dataclass(frozen=True)
class LinkedObjectProjection:
    kind: LinkKind
    state: Literal["available", "unavailable"]
    title: str | None = None
    subtitle: str | None = None
    route: str | None = None
    image: LinkedObjectImageProjection | None = None


class CommunityLinkResolverRegistry:
    """Small explicit registry; domain resolvers remain typed and inspectable."""

    supported_kinds = frozenset(
        {
            PostLinkedObjectKind.CATALOGUE_ITEM.value,
            PostLinkedObjectKind.COLLECTION_ITEM.value,
            PostLinkedObjectKind.COLLECTION.value,
        }
    )

    async def validate_links(
        self,
        session: AsyncSession,
        *,
        author_user_id: UUID,
        requested: list[RequestedLink],
    ) -> list[ValidatedLink]:
        if len(requested) > 10:
            raise CommunityLinkError("COMMUNITY_LINK_LIMIT_REACHED")
        seen: set[tuple[str, UUID]] = set()
        for link in requested:
            key = (link.kind, link.target_id)
            if key in seen:
                raise CommunityLinkError("COMMUNITY_LINK_DUPLICATE")
            seen.add(key)

        catalogue_ids = [
            link.target_id
            for link in requested
            if link.kind == PostLinkedObjectKind.CATALOGUE_ITEM.value
        ]
        item_ids = [
            link.target_id
            for link in requested
            if link.kind == PostLinkedObjectKind.COLLECTION_ITEM.value
        ]
        collection_ids = [
            link.target_id
            for link in requested
            if link.kind == PostLinkedObjectKind.COLLECTION.value
        ]
        catalogue = await self._catalogue_rows(session, catalogue_ids)
        items = {
            row.id: row
            for row in await session.scalars(
                select(CollectionItem).where(
                    CollectionItem.id.in_(item_ids),
                    CollectionItem.owner_user_id == author_user_id,
                    CollectionItem.visibility == ResourceVisibility.PUBLIC,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                )
            )
        }
        collections = {
            row.id: row
            for row in await session.scalars(
                select(Collection).where(
                    Collection.id.in_(collection_ids),
                    Collection.owner_user_id == author_user_id,
                    Collection.visibility == ResourceVisibility.PUBLIC,
                    Collection.archived_at.is_(None),
                )
            )
        }

        result: list[ValidatedLink] = []
        for link in requested:
            if link.kind == PostLinkedObjectKind.CATALOGUE_ITEM.value:
                context = catalogue.get(link.target_id)
                target_id = context[0].id if context is not None else None
            elif link.kind == PostLinkedObjectKind.COLLECTION_ITEM.value:
                target_id = link.target_id if link.target_id in items else None
            elif link.kind == PostLinkedObjectKind.COLLECTION.value:
                target_id = link.target_id if link.target_id in collections else None
            else:  # pragma: no cover - typed callers and DB CHECK reject this
                raise CommunityLinkError("COMMUNITY_LINK_KIND_UNSUPPORTED")
            if target_id is None:
                raise CommunityLinkError("COMMUNITY_LINK_UNAVAILABLE")
            result.append(ValidatedLink(kind=link.kind, target_id=target_id, role=link.role))
        return result

    async def project_links(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
        settings: Settings,
        links: list[PostLinkedObject],
        *,
        locale: str = "en",
    ) -> dict[UUID, LinkedObjectProjection]:
        """Resolve every target kind in bounded set-wise queries."""

        catalogue_ids = [row.catalogue_item_id for row in links if row.catalogue_item_id]
        item_ids = [row.collection_item_id for row in links if row.collection_item_id]
        collection_ids = [row.collection_id for row in links if row.collection_id]

        catalogue = await self._catalogue_rows(session, list(dict.fromkeys(catalogue_ids)))
        item_rows = (
            (
                await session.execute(
                    select(CollectionItem, User, PublicProfile)
                    .select_from(CollectionItem)
                    .join(User, User.id == CollectionItem.owner_user_id)
                    .outerjoin(
                        PublicProfile,
                        and_(
                            PublicProfile.owner_user_id == User.id,
                            current_public_profile_consent_predicate(PublicProfile),
                        ),
                    )
                    .where(CollectionItem.id.in_(item_ids))
                )
            ).all()
            if item_ids
            else []
        )
        collection_rows = (
            (
                await session.execute(
                    select(Collection, User, PublicProfile)
                    .select_from(Collection)
                    .join(User, User.id == Collection.owner_user_id)
                    .outerjoin(
                        PublicProfile,
                        and_(
                            PublicProfile.owner_user_id == User.id,
                            current_public_profile_consent_predicate(PublicProfile),
                        ),
                    )
                    .where(Collection.id.in_(collection_ids))
                )
            ).all()
            if collection_ids
            else []
        )

        item_by_id = {item.id: (item, owner, profile) for item, owner, profile in item_rows}
        collection_by_id = {
            collection.id: (collection, owner, profile)
            for collection, owner, profile in collection_rows
        }
        image_catalogue_ids = list(
            dict.fromkeys(
                [item.id for item, _maker in catalogue.values()]
                + [
                    item.catalogue_item_id
                    for item, owner, profile in item_rows
                    if item.catalogue_item_id is not None
                    and item_visibility(item, owner=owner, profile=profile).effectively_public
                ]
            )
        )
        images = await self._catalogue_images(
            session, storage, settings, image_catalogue_ids, catalogue, locale
        )

        result: dict[UUID, LinkedObjectProjection] = {}
        for link in links:
            unavailable = LinkedObjectProjection(
                kind=cast(LinkKind, link.link_kind), state="unavailable"
            )
            if link.catalogue_item_id is not None:
                context = catalogue.get(link.catalogue_item_id)
                if context is None:
                    result[link.id] = unavailable
                    continue
                item, maker = context
                result[link.id] = LinkedObjectProjection(
                    kind="catalogue_item",
                    state="available",
                    title=catalogue_item_display_name(item, locale),
                    subtitle=maker.name,
                    route=f"/catalogue/items/{item.id}",
                    image=images.get(item.id),
                )
            elif link.collection_item_id is not None:
                item_context = item_by_id.get(link.collection_item_id)
                if item_context is None:
                    result[link.id] = unavailable
                    continue
                item, owner, profile = item_context
                if not item_visibility(item, owner=owner, profile=profile).effectively_public:
                    result[link.id] = unavailable
                    continue
                result[link.id] = LinkedObjectProjection(
                    kind="collection_item",
                    state="available",
                    title=item.name,
                    subtitle=item.condition,
                    route=f"/u/{profile.handle}/items/{item.id}" if profile else None,
                    image=images.get(item.catalogue_item_id) if item.catalogue_item_id else None,
                )
            elif link.collection_id is not None:
                collection_context = collection_by_id.get(link.collection_id)
                if collection_context is None:
                    result[link.id] = unavailable
                    continue
                collection, owner, profile = collection_context
                if not collection_visibility(
                    collection, owner=owner, profile=profile
                ).effectively_public:
                    result[link.id] = unavailable
                    continue
                result[link.id] = LinkedObjectProjection(
                    kind="collection",
                    state="available",
                    title=collection.name,
                    subtitle=None,
                    route=f"/u/{profile.handle}/collections/{collection.slug}" if profile else None,
                )
        return result

    async def _catalogue_rows(
        self, session: AsyncSession, requested_ids: list[UUID]
    ) -> dict[UUID, tuple[CatalogueItem, CatalogueManufacturer]]:
        if not requested_ids:
            return {}
        originals = list(
            await session.scalars(select(CatalogueItem).where(CatalogueItem.id.in_(requested_ids)))
        )
        all_nodes = {row.id: row for row in originals}
        frontier = {row.merged_into_id for row in originals if row.merged_into_id is not None}
        for _ in range(100):
            unresolved = {item_id for item_id in frontier if item_id not in all_nodes}
            if not unresolved:
                break
            fetched = list(
                await session.scalars(select(CatalogueItem).where(CatalogueItem.id.in_(unresolved)))
            )
            if not fetched:
                break
            all_nodes.update({row.id: row for row in fetched})
            frontier = {row.merged_into_id for row in fetched if row.merged_into_id is not None}
        original_to_survivor: dict[UUID, UUID] = {}
        survivor_ids: set[UUID] = set()
        for original in originals:
            current = original
            visited: set[UUID] = set()
            while current.merged_into_id is not None and current.id not in visited:
                visited.add(current.id)
                next_row = all_nodes.get(current.merged_into_id)
                if next_row is None:
                    break
                current = next_row
            if current.merged_into_id is None:
                original_to_survivor[original.id] = current.id
                survivor_ids.add(current.id)
        rows = (
            await session.execute(
                select(CatalogueItem, CatalogueManufacturer)
                .join(
                    CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id
                )
                .where(
                    CatalogueItem.id.in_(survivor_ids),
                    CatalogueItem.merged_into_id.is_(None),
                    CatalogueItem.editorial_state != "deleted",
                )
            )
        ).all()
        survivor_context = {item.id: (item, maker) for item, maker in rows}
        return {
            original_id: survivor_context[survivor_id]
            for original_id, survivor_id in original_to_survivor.items()
            if survivor_id in survivor_context
        } | survivor_context

    async def _catalogue_images(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
        settings: Settings,
        catalogue_ids: list[UUID],
        known: dict[UUID, tuple[CatalogueItem, CatalogueManufacturer]],
        locale: str,
    ) -> dict[UUID, LinkedObjectImageProjection]:
        if not catalogue_ids:
            return {}
        missing = [item_id for item_id in catalogue_ids if item_id not in known]
        contexts = dict(known)
        if missing:
            contexts.update(await self._catalogue_rows(session, missing))
        survivor_by_requested = {
            item_id: context[0].id
            for item_id in catalogue_ids
            if (context := contexts.get(item_id)) is not None
        }
        rows = await approved_primary_rows(
            session,
            list(dict.fromkeys(survivor_by_requested.values())),
            derivative_kind="gallery",
        )
        ordered: list[
            tuple[
                UUID,
                tuple[CatalogueItem, CatalogueManufacturer],
                tuple[CatalogueMedia, CatalogueMediaDerivative],
            ]
        ] = []
        for item_id, survivor_id in survivor_by_requested.items():
            context = contexts.get(item_id)
            media_row = rows.get(survivor_id)
            if context is not None and media_row is not None:
                ordered.append((item_id, context, media_row))
        try:
            grants = await asyncio.gather(
                *(
                    storage.create_read_grant(
                        key=media_row[1].storage_key,
                        expires_seconds=settings.s3_read_grant_seconds,
                    )
                    for _item_id, _context, media_row in ordered
                )
            )
        except StorageError:
            return {}
        return {
            item_id: LinkedObjectImageProjection(
                url=grant.url,
                expires_at=grant.expires_at,
                media_type=derivative.media_type,
                width=derivative.width,
                height=derivative.height,
                alt_text=f"{context[1].name} {catalogue_item_display_name(context[0], locale)}",
            )
            for (item_id, context, (_media, derivative)), grant in zip(ordered, grants, strict=True)
        }


community_link_resolvers = CommunityLinkResolverRegistry()


def linked_object_row(*, post_id: UUID, position: int, link: ValidatedLink) -> PostLinkedObject:
    return PostLinkedObject(
        post_id=post_id,
        position=position,
        role=link.role,
        link_kind=link.kind,
        catalogue_item_id=link.target_id if link.kind == "catalogue_item" else None,
        collection_item_id=link.target_id if link.kind == "collection_item" else None,
        collection_id=link.target_id if link.kind == "collection" else None,
    )
