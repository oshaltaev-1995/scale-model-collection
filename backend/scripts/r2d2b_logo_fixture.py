"""Seed, verify, and clean the isolated R2D.2B real logo fixture."""

# The verify command is an executable acceptance assertion set, analogous to an integration test.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import os

from r2b2c_owner_fixture import (
    MANUFACTURER_ID,
    OWNER_USER_ID,
    _remove_fixture,
    _seed_fixture,
)
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CatalogueLogo, CatalogueLogoOperation
from scale_model_collection.storage import ObjectStorage, build_object_storage

TARGET_KIND = "manufacturer"
TARGET_KEY = str(MANUFACTURER_ID)


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2D2B_REAL_LOGOS") != "1":
        raise RuntimeError("R2D.2B fixture requires SMC_R2D2B_REAL_LOGOS=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2D.2B fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2D.2B fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2D.2B fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _fixture_rows(
    database: Database,
) -> tuple[list[CatalogueLogo], list[CatalogueLogoOperation]]:
    async with database.sessions() as session:
        logos = list(
            await session.scalars(
                select(CatalogueLogo).where(
                    CatalogueLogo.target_kind == TARGET_KIND,
                    CatalogueLogo.target_key == TARGET_KEY,
                )
            )
        )
        operations = list(
            await session.scalars(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.owner_user_id == OWNER_USER_ID,
                    CatalogueLogoOperation.target_kind == TARGET_KIND,
                    CatalogueLogoOperation.target_key == TARGET_KEY,
                )
            )
        )
    return logos, operations


async def _remove_logo_fixture(database: Database, storage: ObjectStorage) -> None:
    logos, operations = await _fixture_rows(database)
    exact_keys = {
        key
        for key in (
            *(
                value
                for row in logos
                for value in (
                    row.quarantine_storage_key,
                    row.original_storage_key,
                    row.display_storage_key,
                )
            ),
            *(
                value
                for row in operations
                for value in (row.original_storage_key, row.display_storage_key)
            ),
        )
        if key
    }
    for key in sorted(exact_keys):
        await storage.delete(key=key)

    operation_ids = [row.id for row in operations]
    logo_ids = [row.id for row in logos]
    async with database.sessions() as session, session.begin():
        if operation_ids:
            await session.execute(
                delete(AuditEvent).where(
                    AuditEvent.resource_type == "catalogue_logo_operation",
                    AuditEvent.resource_id.in_(operation_ids),
                )
            )
            await session.execute(
                delete(CatalogueLogoOperation).where(CatalogueLogoOperation.id.in_(operation_ids))
            )
        if logo_ids:
            await session.execute(delete(CatalogueLogo).where(CatalogueLogo.id.in_(logo_ids)))


async def _seed_r2d2b_fixture(database: Database, storage: ObjectStorage) -> None:
    await _remove_logo_fixture(database, storage)
    await _remove_fixture(database)
    await _seed_fixture(database)


async def _verify_r2d2b_fixture(database: Database, storage: ObjectStorage) -> None:
    logos, operations = await _fixture_rows(database)
    assert len(logos) == 2
    assert {row.status for row in logos} == {"disabled"}
    assert all(
        row.content_sha256 and row.original_storage_key and row.display_storage_key for row in logos
    )
    assert len({row.content_sha256 for row in logos}) == 2

    activate = [row for row in operations if row.operation_kind == "activate"]
    disable = [row for row in operations if row.operation_kind == "disable"]
    assert len(activate) == 2
    assert all(row.status == "succeeded" and row.verified_at for row in activate)
    assert len(disable) == 1
    assert disable[0].status == "succeeded"
    assert disable[0].result_code == "CATALOGUE_LOGO_DISABLED"

    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count(CatalogueLogo.id)).where(
                    CatalogueLogo.target_kind == TARGET_KIND,
                    CatalogueLogo.target_key == TARGET_KEY,
                    CatalogueLogo.status == "active",
                )
            )
            == 0
        )
        assert (
            await session.scalar(
                select(func.count(AuditEvent.id)).where(
                    AuditEvent.resource_id.in_([row.id for row in operations]),
                    AuditEvent.action == "catalogue.logo_activated",
                )
            )
            == 2
        )
        assert (
            await session.scalar(
                select(func.count(AuditEvent.id)).where(
                    AuditEvent.resource_id.in_([row.id for row in operations]),
                    AuditEvent.action == "catalogue.logo_disabled",
                )
            )
            == 1
        )

    for row in logos:
        original = await storage.head(key=row.original_storage_key or "")
        derivative = await storage.head(key=row.display_storage_key or "")
        assert original.byte_size > 0
        assert derivative.byte_size > 0
        assert derivative.content_type == "image/webp"
    print("PASS R2D.2B logo fixture verified", flush=True)


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    storage = build_object_storage(Settings())
    try:
        if command == "seed":
            await _seed_r2d2b_fixture(database, storage)
            print("PASS R2D.2B logo fixture seeded", flush=True)
        elif command == "verify":
            await _verify_r2d2b_fixture(database, storage)
        else:
            await _remove_logo_fixture(database, storage)
            await _remove_fixture(database)
            print("PASS R2D.2B logo fixture and exact objects removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "verify", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
