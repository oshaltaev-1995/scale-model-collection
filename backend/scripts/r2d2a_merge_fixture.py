"""Seed and verify the isolated R2D.2A real browser merge fixture."""

# The verify command is an executable acceptance assertion set, analogous to an integration test.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID

from r2b2c_owner_fixture import (
    MANUFACTURER_ID,
    ORDINARY_COLLECTION_ID,
    ORDINARY_USER_ID,
    OWNER_USER_ID,
    REVIEWER_USER_ID,
    SCALE_ID,
    _remove_fixture,
    _seed_fixture,
)
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url

from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    CatalogueMerge,
    CollectionItem,
    WishlistItem,
)

SUCCESS_SURVIVOR_ID = UUID("72d2a000-0000-4000-8000-000000000101")
SUCCESS_DUPLICATE_ID = UUID("72d2a000-0000-4000-8000-000000000102")
STALE_SURVIVOR_ID = UUID("72d2a000-0000-4000-8000-000000000103")
STALE_DUPLICATE_ID = UUID("72d2a000-0000-4000-8000-000000000104")
COLLECTION_ITEM_ID = UUID("72d2a000-0000-4000-8000-000000000105")
WISHLIST_ITEM_ID = UUID("72d2a000-0000-4000-8000-000000000106")
ITEM_IDS = (
    SUCCESS_SURVIVOR_ID,
    SUCCESS_DUPLICATE_ID,
    STALE_SURVIVOR_ID,
    STALE_DUPLICATE_ID,
)
ACTOR_IDS = (OWNER_USER_ID, REVIEWER_USER_ID, ORDINARY_USER_ID)
MERGE_REASON = "R2D.2A isolated browser evidence confirms one canonical model."


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2D2A_REAL_MERGE") != "1":
        raise RuntimeError("R2D.2A fixture requires SMC_R2D2A_REAL_MERGE=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2D.2A fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2D.2A fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2D.2A fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_r2d2a_fixture(database: Database) -> None:
    async with database.sessions() as session, session.begin():
        merge_ids = list(
            await session.scalars(
                select(CatalogueMerge.id).where(
                    CatalogueMerge.duplicate_item_id.in_(ITEM_IDS)
                    | CatalogueMerge.survivor_item_id.in_(ITEM_IDS)
                )
            )
        )
        await session.execute(
            delete(AuditEvent).where(
                (AuditEvent.actor_user_id.in_(ACTOR_IDS))
                | (AuditEvent.resource_id.in_(merge_ids or [SUCCESS_SURVIVOR_ID]))
            )
        )
        await session.execute(
            delete(CatalogueMerge).where(
                CatalogueMerge.duplicate_item_id.in_(ITEM_IDS)
                | CatalogueMerge.survivor_item_id.in_(ITEM_IDS)
            )
        )
    await _remove_fixture(database)


def _item(
    item_id: UUID,
    *,
    name: str,
    article_number: str,
    prototype_model: str,
) -> CatalogueItem:
    now = datetime.now(UTC)
    return CatalogueItem(
        id=item_id,
        manufacturer_id=MANUFACTURER_ID,
        scale_id=SCALE_ID,
        name=name,
        normalized_name=name.casefold(),
        display_name_en=name,
        display_name_ru=name,
        normalized_display_name_ru=name.casefold(),
        editorial_state="published",
        published_at=now,
        lock_version=1,
        article_number=article_number,
        prototype_model=prototype_model,
        colour_name="Synthetic evidence blue",
    )


async def _seed_r2d2a_fixture(database: Database) -> None:
    await _remove_r2d2a_fixture(database)
    await _seed_fixture(database)
    async with database.sessions() as session, session.begin():
        session.add_all(
            [
                _item(
                    SUCCESS_SURVIVOR_ID,
                    name="R2D2A Merge Success Keeper",
                    article_number="R2D2A-SUCCESS",
                    prototype_model="R2D2A documented success identity",
                ),
                _item(
                    SUCCESS_DUPLICATE_ID,
                    name="R2D2A Merge Success Duplicate",
                    article_number="R2D2A-SUCCESS",
                    prototype_model="R2D2A documented success identity",
                ),
                _item(
                    STALE_SURVIVOR_ID,
                    name="R2D2A Stale Preview Keeper",
                    article_number="R2D2A-STALE",
                    prototype_model="R2D2A documented stale identity",
                ),
                _item(
                    STALE_DUPLICATE_ID,
                    name="R2D2A Stale Preview Duplicate",
                    article_number="R2D2A-STALE",
                    prototype_model="R2D2A documented stale identity",
                ),
            ]
        )
        await session.flush()
        session.add_all(
            [
                CatalogueAlias(
                    catalogue_item_id=SUCCESS_SURVIVOR_ID,
                    value="R2D2A shared success identity",
                    normalized_value="r2d2a shared success identity",
                ),
                CatalogueAlias(
                    catalogue_item_id=SUCCESS_DUPLICATE_ID,
                    value="R2D2A shared success identity",
                    normalized_value="r2d2a shared success identity",
                ),
                CatalogueAlias(
                    catalogue_item_id=STALE_SURVIVOR_ID,
                    value="R2D2A shared stale identity",
                    normalized_value="r2d2a shared stale identity",
                ),
                CatalogueAlias(
                    catalogue_item_id=STALE_DUPLICATE_ID,
                    value="R2D2A shared stale identity",
                    normalized_value="r2d2a shared stale identity",
                ),
                CollectionItem(
                    id=COLLECTION_ITEM_ID,
                    owner_user_id=ORDINARY_USER_ID,
                    collection_id=ORDINARY_COLLECTION_ID,
                    catalogue_item_id=SUCCESS_DUPLICATE_ID,
                    name="R2D2A personal boxed example",
                    condition="excellent",
                    description="Synthetic personal description must survive the merge.",
                    private_notes="Synthetic private note must remain private and unchanged.",
                ),
                WishlistItem(
                    id=WISHLIST_ITEM_ID,
                    user_id=ORDINARY_USER_ID,
                    target_collection_id=ORDINARY_COLLECTION_ID,
                    catalogue_item_id=SUCCESS_DUPLICATE_ID,
                    name="R2D2A wanted duplicate identity",
                    priority="high",
                    notes="Synthetic wishlist metadata must survive the merge.",
                ),
            ]
        )


async def _verify_r2d2a_fixture(database: Database) -> None:
    async with database.sessions() as session:
        survivor = await session.get(CatalogueItem, SUCCESS_SURVIVOR_ID)
        duplicate = await session.get(CatalogueItem, SUCCESS_DUPLICATE_ID)
        assert survivor is not None and survivor.merged_into_id is None
        assert duplicate is not None and duplicate.merged_into_id == SUCCESS_SURVIVOR_ID
        assert duplicate.merged_at is not None

        merge = await session.scalar(
            select(CatalogueMerge).where(
                CatalogueMerge.survivor_item_id == SUCCESS_SURVIVOR_ID,
                CatalogueMerge.duplicate_item_id == SUCCESS_DUPLICATE_ID,
            )
        )
        assert merge is not None and merge.reason == MERGE_REASON
        assert (
            await session.scalar(
                select(func.count(AuditEvent.id)).where(
                    AuditEvent.action == "catalogue.items_merged",
                    AuditEvent.resource_id == merge.id,
                )
            )
            == 1
        )

        personal = await session.get(CollectionItem, COLLECTION_ITEM_ID)
        assert personal is not None and personal.catalogue_item_id == SUCCESS_SURVIVOR_ID
        assert personal.description == "Synthetic personal description must survive the merge."
        assert personal.private_notes == "Synthetic private note must remain private and unchanged."
        wishlist = await session.get(WishlistItem, WISHLIST_ITEM_ID)
        assert wishlist is not None and wishlist.catalogue_item_id == SUCCESS_SURVIVOR_ID
        assert wishlist.notes == "Synthetic wishlist metadata must survive the merge."

        media = list(
            await session.scalars(
                select(CatalogueMedia).where(
                    CatalogueMedia.original_target_catalogue_item_id.in_(
                        (SUCCESS_SURVIVOR_ID, SUCCESS_DUPLICATE_ID)
                    )
                )
            )
        )
        assert len(media) == 2
        assert {row.catalogue_item_id for row in media} == {SUCCESS_SURVIVOR_ID}
        assert {row.original_target_catalogue_item_id for row in media} == {
            SUCCESS_SURVIVOR_ID,
            SUCCESS_DUPLICATE_ID,
        }
        assert (
            await session.scalar(
                select(func.count(CatalogueItemMediaSelection.id)).where(
                    CatalogueItemMediaSelection.catalogue_item_id == SUCCESS_DUPLICATE_ID
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count(CatalogueItemMediaDecision.id)).where(
                    CatalogueItemMediaDecision.catalogue_item_id == SUCCESS_DUPLICATE_ID
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count(CatalogueMediaItemPublication.id)).where(
                    CatalogueMediaItemPublication.catalogue_item_id == SUCCESS_DUPLICATE_ID
                )
            )
            == 1
        )

        stale_survivor = await session.get(CatalogueItem, STALE_SURVIVOR_ID)
        stale_duplicate = await session.get(CatalogueItem, STALE_DUPLICATE_ID)
        assert stale_survivor is not None and stale_survivor.merged_into_id is None
        assert stale_duplicate is not None and stale_duplicate.merged_into_id is None
        assert stale_duplicate.article_number == "R2D2A-STALE-CHANGED"
        assert (
            await session.scalar(
                select(func.count(CatalogueMerge.id)).where(
                    CatalogueMerge.duplicate_item_id == STALE_DUPLICATE_ID
                )
            )
            == 0
        )
    print("PASS R2D.2A merge fixture verified", flush=True)


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            await _seed_r2d2a_fixture(database)
            print("PASS R2D.2A merge fixture seeded", flush=True)
        elif command == "verify":
            await _verify_r2d2a_fixture(database)
        else:
            await _remove_r2d2a_fixture(database)
            print("PASS R2D.2A merge fixture removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "verify", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
