"""Append-only published Catalogue membership revisions."""

from __future__ import annotations

import hashlib
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CatalogueContentRevision,
    CatalogueContentRevisionItem,
    CatalogueItem,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
)
from scale_model_collection.security import utcnow


async def lock_item_presentation_groups(
    session: AsyncSession, item_ids: list[UUID]
) -> list[CataloguePresentationGroup]:
    """Serialize membership changes, item lifecycle changes, and merge snapshots."""

    return list(
        await session.scalars(
            select(CataloguePresentationGroup)
            .where(
                CataloguePresentationGroup.id.in_(
                    select(CataloguePresentationGroupItem.presentation_group_id).where(
                        CataloguePresentationGroupItem.catalogue_item_id.in_(item_ids)
                    )
                )
            )
            .order_by(CataloguePresentationGroup.key)
            .with_for_update()
        )
    )


async def publish_scope_revision(
    session: AsyncSession,
    scope_kind: str,
    scope_key: str,
    actor_id: UUID,
    *,
    require_existing: bool = False,
) -> CatalogueContentRevision | None:
    """Publish the current membership without mutating an earlier snapshot."""

    if scope_kind == "presentation_group":
        await session.scalar(
            select(CataloguePresentationGroup.id)
            .where(CataloguePresentationGroup.key == scope_key)
            .with_for_update()
        )
    now = utcnow()
    active = await session.scalar(
        select(CatalogueContentRevision)
        .where(
            CatalogueContentRevision.scope_kind == scope_kind,
            CatalogueContentRevision.scope_key == scope_key,
            CatalogueContentRevision.status == "published",
        )
        .with_for_update()
    )
    if require_existing and active is None:
        return None
    next_number = 1
    if active is not None:
        next_number = active.revision_number + 1
        active.status = "superseded"
        active.superseded_at = now

    if scope_kind == "presentation_group":
        ids = list(
            (
                await session.scalars(
                    select(CatalogueItem.id)
                    .join(
                        CataloguePresentationGroupItem,
                        CataloguePresentationGroupItem.catalogue_item_id == CatalogueItem.id,
                    )
                    .join(
                        CataloguePresentationGroup,
                        CataloguePresentationGroup.id
                        == CataloguePresentationGroupItem.presentation_group_id,
                    )
                    .where(
                        CataloguePresentationGroup.key == scope_key,
                        CataloguePresentationGroup.editorial_state == "published",
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                    )
                    .order_by(CataloguePresentationGroupItem.ordinal, CatalogueItem.id)
                )
            ).all()
        )
    else:
        predicate = (
            CatalogueItem.series_id == UUID(scope_key)
            if scope_kind == "series"
            else (
                (CatalogueItem.manufacturer_id == UUID(scope_key))
                & CatalogueItem.series_id.is_(None)
            )
        )
        ids = list(
            (
                await session.scalars(
                    select(CatalogueItem.id)
                    .where(
                        predicate,
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                    )
                    .order_by(CatalogueItem.display_order, CatalogueItem.id)
                )
            ).all()
        )

    fingerprint = hashlib.sha256("\n".join(str(value) for value in ids).encode()).digest()
    revision = CatalogueContentRevision(
        id=uuid4(),
        scope_kind=scope_kind,
        scope_key=scope_key,
        revision_number=next_number,
        status="published",
        item_count=len(ids),
        membership_fingerprint=fingerprint,
        created_by_user_id=actor_id,
        published_by_user_id=actor_id,
        published_at=now,
    )
    session.add(revision)
    for ordinal, item_id in enumerate(ids, 1):
        session.add(
            CatalogueContentRevisionItem(
                revision_id=revision.id,
                catalogue_item_id=item_id,
                ordinal=ordinal,
            )
        )
    return revision


async def publish_item_scope_revisions(
    session: AsyncSession, item: CatalogueItem, actor_id: UUID
) -> None:
    """Publish every current membership projection affected by one Catalogue item."""

    # Item rows are locked by callers before group rows. Take the group locks
    # before revision locks, including the item's own manufacturer/series scope.
    groups = await lock_item_presentation_groups(session, [item.id])
    await publish_scope_revision(
        session,
        "series" if item.series_id else "manufacturer",
        str(item.series_id or item.manufacturer_id),
        actor_id,
    )
    for group in groups:
        group.lock_version += 1
        if group.editorial_state == "published":
            await publish_scope_revision(session, "presentation_group", group.key, actor_id)
