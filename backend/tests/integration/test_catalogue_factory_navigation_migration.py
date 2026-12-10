"""The additive navigation seed never moves or recreates canonical items."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_navigation_upgrade_downgrade_preserves_original_item_and_series_ids():
    manifest = json.loads(
        (
            Path(__file__).parents[3]
            / "reference/catalogue/catalogue-navigation-presentation-v1.json"
        ).read_text()
    )
    maker_id = UUID(manifest["manufacturer_ids"][-1])
    series_id = UUID(manifest["navigation_container_series"][0]["id"])
    kyiv_id = UUID("6bebc258-124e-4b5a-af88-3a6351ea5a06")
    kherson_id = UUID("96c44123-4381-4e57-90c7-d30952afbde0")
    item_id, old_group = uuid4(), uuid4()
    async with _migration_database() as url:
        result = await _alembic(url, "upgrade", "20261209_0082")
        assert result.returncode == 0, result.stderr
        db = Database(url)
        async with db.engine.begin() as connection:
            for maker, name in [
                (maker_id, "Советские ремейки"),
                (kyiv_id, "Kyiv original identity"),
                (kherson_id, "Электромаш (Херсон)"),
            ]:
                await connection.execute(
                    text(
                        "INSERT INTO catalogue_manufacturers(id,name,normalized_name) VALUES (:id,:name,:normalized)"
                    ),
                    {"id": maker, "name": name, "normalized": name.casefold()},
                )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_series(id,manufacturer_id,name,normalized_name) VALUES (:id,:maker,'Советские ремейки','советские ремейки')"
                ),
                {"id": series_id, "maker": maker_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items(id,manufacturer_id,series_id,name,normalized_name) VALUES (:id,:maker,:series,'Existing','existing')"
                ),
                {"id": item_id, "maker": maker_id, "series": series_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_presentation_groups(id,key,display_name_en,display_name_ru,editorial_state) VALUES (:id,'old-exact-cohort','Old','Старая','published')"
                ),
                {"id": old_group},
            )
            await connection.execute(
                text("INSERT INTO catalogue_presentation_group_items VALUES (:group,:item,1)"),
                {"group": old_group, "item": item_id},
            )
            count_before = await connection.scalar(
                text("SELECT count(*) FROM catalogue_manufacturers")
            )
        await db.dispose()
        result = await _alembic(url, "upgrade", "20261210_0083")
        assert result.returncode == 0, result.stderr
        db = Database(url)
        async with db.engine.connect() as connection:
            group = (
                await connection.execute(
                    text(
                        "SELECT key,display_name_ru,description_en,navigation_kind FROM catalogue_presentation_groups WHERE id=:id"
                    ),
                    {"id": UUID(manifest["id"])},
                )
            ).one()
            assert tuple(group) == (
                manifest["key"],
                manifest["name_ru"],
                manifest["description_en"],
                "manufacturer_children",
            )
            members = list(
                (
                    await connection.execute(
                        text(
                            "SELECT manufacturer_id FROM catalogue_presentation_group_manufacturers ORDER BY ordinal"
                        )
                    )
                ).scalars()
            )
            assert members == [kyiv_id, kherson_id, maker_id]  # absent makers are not fabricated
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_manufacturers"))
            ) == count_before
            assert await connection.scalar(
                text("SELECT is_navigation_container FROM catalogue_series WHERE id=:id"),
                {"id": series_id},
            )
            assert (
                await connection.scalar(
                    text("SELECT navigation_label_en FROM catalogue_manufacturers WHERE id=:id"),
                    {"id": kyiv_id},
                )
                == "Kyiv Toy Factory"
            )
            original = (
                await connection.execute(
                    text("SELECT id,manufacturer_id,series_id FROM catalogue_items WHERE id=:id"),
                    {"id": item_id},
                )
            ).one()
            assert tuple(original) == (item_id, maker_id, series_id)
        await db.dispose()
        result = await _alembic(url, "downgrade", "20261209_0082")
        assert result.returncode == 0, result.stderr
        db = Database(url)
        async with db.engine.connect() as connection:
            assert tuple(
                (
                    await connection.execute(
                        text(
                            "SELECT id,manufacturer_id,series_id FROM catalogue_items WHERE id=:id"
                        ),
                        {"id": item_id},
                    )
                ).one()
            ) == (item_id, maker_id, series_id)
            assert (
                await connection.scalar(
                    text(
                        "SELECT catalogue_item_id FROM catalogue_presentation_group_items WHERE presentation_group_id=:group"
                    ),
                    {"group": old_group},
                )
                == item_id
            )
            assert (
                await connection.scalar(
                    text("SELECT name FROM catalogue_manufacturers WHERE id=:id"), {"id": kyiv_id}
                )
                == "Kyiv original identity"
            )
        await db.dispose()
