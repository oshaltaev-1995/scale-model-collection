"""X1 additive ExchangeOffer migration constraints and round-trip coverage."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_exchange_offer_migration_enforces_owner_item_identity_and_cascade() -> None:
    async with _migration_database() as database_url:
        upgrade_base = await _alembic(database_url, "upgrade", "20261005_0043")
        assert upgrade_base.returncode == 0, upgrade_base.stderr
        ids = {
            "first_user": uuid4(),
            "second_user": uuid4(),
            "first_collection": uuid4(),
            "second_collection": uuid4(),
            "item": uuid4(),
            "offer": uuid4(),
        }
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, default_collection_id, email, password_hash, preferred_locale, "
                    "preferred_currency, status) VALUES "
                    "(:first_user, :first_collection, 'x1-first@example.test', 'hash', 'en', "
                    "'EUR', 'active'), "
                    "(:second_user, :second_collection, 'x1-second@example.test', 'hash', 'en', "
                    "'EUR', 'active')"
                ),
                ids,
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                    "(:first_collection, :first_user, 'First', 'first', true), "
                    "(:second_collection, :second_user, 'Second', 'second', true)"
                ),
                ids,
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role, "
                    "visibility) VALUES "
                    "(:item, :first_user, :first_collection, 'Physical item', 'owned', "
                    "'collection', 'private')"
                ),
                ids,
            )
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261005_0044")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        with pytest.raises(IntegrityError) as cross_owner:
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO collection_item_exchange_offers "
                        "(id, owner_user_id, collection_item_id) "
                        "VALUES (:id, :second_user, :item)"
                    ),
                    {**ids, "id": uuid4()},
                )
        assert (
            cross_owner.value.orig.diag.constraint_name
            == "fk_collection_item_exchange_offers_item_owner"
        )

        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO collection_item_exchange_offers "
                    "(id, owner_user_id, collection_item_id) "
                    "VALUES (:offer, :first_user, :item)"
                ),
                ids,
            )

        with pytest.raises(IntegrityError) as duplicate:
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO collection_item_exchange_offers "
                        "(id, owner_user_id, collection_item_id) "
                        "VALUES (:id, :first_user, :item)"
                    ),
                    {**ids, "id": uuid4()},
                )
        assert duplicate.value.orig.diag.constraint_name == (
            "uq_collection_item_exchange_offers_item"
        )

        async with database.engine.connect() as connection:
            indexes = set(
                await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes "
                        "WHERE tablename='collection_item_exchange_offers'"
                    )
                )
            )
        assert {
            "uq_collection_item_exchange_offers_item",
            "ix_collection_item_exchange_offers_owner_created",
        }.issubset(indexes)

        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:item"),
                ids,
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM collection_item_exchange_offers WHERE id=:offer"),
                    ids,
                )
                == 0
            )
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261005_0043")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('collection_item_exchange_offers')")
                )
                is None
            )
        await database.dispose()

        reupgrade = await _alembic(database_url, "upgrade", "head")
        assert reupgrade.returncode == 0, reupgrade.stderr
