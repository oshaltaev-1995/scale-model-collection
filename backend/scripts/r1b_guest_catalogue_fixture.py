"""Seed the bounded real-API fixture used by the R1B Playwright regression."""

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.engine import make_url

from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
)

MANUFACTURER_ID = UUID("711b0000-0000-4000-8000-000000000001")
SERIES_ID = UUID("711b0000-0000-4000-8000-000000000002")
SCALE_ID = UUID("711b0000-0000-4000-8000-000000000003")
ITEM_ID = UUID("711b0000-0000-4000-8000-000000000004")

MANUFACTURER_NAME = "R1B Browser Fixture Maker"
SERIES_NAME = "R1B Browser Fixture Series"
ITEM_NAME = "R1B Browser Fixture Model"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R1B_REAL_CATALOGUE") != "1":
        raise RuntimeError("R1B fixture requires SMC_R1B_REAL_CATALOGUE=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R1B fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R1B fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R1B fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_fixture(database: Database) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id == ITEM_ID))
        await session.execute(delete(CatalogueSeries).where(CatalogueSeries.id == SERIES_ID))
        await session.execute(
            delete(CatalogueManufacturer).where(CatalogueManufacturer.id == MANUFACTURER_ID)
        )
        await session.execute(delete(CatalogueScale).where(CatalogueScale.id == SCALE_ID))


async def _seed_fixture(database: Database) -> None:
    await _remove_fixture(database)
    published_at = datetime.now(UTC)
    async with database.sessions() as session, session.begin():
        session.add_all(
            [
                CatalogueManufacturer(
                    id=MANUFACTURER_ID,
                    name=MANUFACTURER_NAME,
                    normalized_name=MANUFACTURER_NAME.casefold(),
                    display_name_en=MANUFACTURER_NAME,
                    display_name_ru=MANUFACTURER_NAME,
                    editorial_state="published",
                    published_at=published_at,
                ),
                CatalogueScale(id=SCALE_ID, denominator=71143, display_name="1:71143"),
            ]
        )
        await session.flush()
        session.add(
            CatalogueSeries(
                id=SERIES_ID,
                manufacturer_id=MANUFACTURER_ID,
                name=SERIES_NAME,
                normalized_name=SERIES_NAME.casefold(),
                display_name_en=SERIES_NAME,
                display_name_ru=SERIES_NAME,
                editorial_state="published",
                published_at=published_at,
                release_state="completed",
                catalogue_completeness="complete",
                expected_item_count=1,
            )
        )
        await session.flush()
        session.add(
            CatalogueItem(
                id=ITEM_ID,
                manufacturer_id=MANUFACTURER_ID,
                series_id=SERIES_ID,
                scale_id=SCALE_ID,
                name=ITEM_NAME,
                normalized_name=ITEM_NAME.casefold(),
                display_name_en=ITEM_NAME,
                display_name_ru=ITEM_NAME,
                normalized_display_name_ru=ITEM_NAME.casefold(),
                editorial_state="published",
                published_at=published_at,
                article_number="R1B-711",
                issue_number="711",
                prototype_model="R1B",
                colour_name="Test green",
            )
        )


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            await _seed_fixture(database)
            print(f"PASS R1B guest Catalogue fixture seeded: {ITEM_ID}", flush=True)
        else:
            await _remove_fixture(database)
            print("PASS R1B guest Catalogue fixture removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
