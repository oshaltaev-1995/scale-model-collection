"""Locale migration retains legacy assets and refuses destructive history collapse."""

import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import (
    _alembic,
    _migration_database,
)

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_logo_locales_preserve_legacy_ids_and_guard_downgrade() -> None:
    async with _migration_database() as database_url:
        before = await _alembic(database_url, "upgrade", "20261117_0080")
        assert before.returncode == 0, before.stderr
        ids = {"owner": uuid4(), "collection": uuid4()}
        seed_database = Database(database_url)
        async with seed_database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id,default_collection_id,email,password_hash,preferred_locale,"
                    "preferred_currency,status) VALUES (:owner,:collection,'locale-migration@example.test',"
                    "'synthetic','ru','EUR','active')"
                ),
                ids,
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id,owner_user_id,name,slug,is_default) "
                    "VALUES (:collection,:owner,'Synthetic','synthetic',true)"
                ),
                ids,
            )
        await seed_database.dispose()
        logo_id, operation_id, localized_id = uuid4(), uuid4(), uuid4()
        fingerprint = hashlib.sha256(b"existing exact Owner command").digest()
        checksum = hashlib.sha256(b"existing logo artwork").digest()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logos "
                    "(id,target_kind,target_key,status,original_filename,declared_media_type,"
                    "quarantine_storage_key,original_storage_key,display_storage_key,rights_basis,"
                    "usage_context,legal_note,content_sha256) VALUES "
                    "(:id,'manufacturer_group','saratov-lineage','active','legacy.png','image/png',"
                    "'test/legacy/quarantine','test/legacy/original','test/legacy/display','generated',"
                    "'Legacy exact display context','Legacy documented rights',:sha)"
                ),
                {"id": logo_id, "sha": checksum},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logo_operations "
                    "(id,owner_user_id,idempotency_key,operation_kind,request_fingerprint,"
                    "target_kind,target_key,logo_id,expected_content_sha256,status,completed_at) "
                    "VALUES (:id,:owner,:key,'activate',:fp,'manufacturer_group','saratov-lineage',"
                    ":logo,:sha,'succeeded',CURRENT_TIMESTAMP)"
                ),
                {
                    "id": operation_id,
                    "owner": ids["owner"],
                    "key": uuid4(),
                    "fp": fingerprint,
                    "logo": logo_id,
                    "sha": checksum,
                },
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20261209_0081")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            logo = (
                (
                    await connection.execute(
                        text(
                            "SELECT id,locale_scope,status,original_storage_key,display_storage_key,"
                            "content_sha256 FROM catalogue_logos WHERE id=:id"
                        ),
                        {"id": logo_id},
                    )
                )
                .mappings()
                .one()
            )
            operation = (
                (
                    await connection.execute(
                        text(
                            "SELECT id,locale_scope,logo_id,request_fingerprint,status "
                            "FROM catalogue_logo_operations WHERE id=:id"
                        ),
                        {"id": operation_id},
                    )
                )
                .mappings()
                .one()
            )
        assert logo["locale_scope"] == operation["locale_scope"] == "default"
        assert logo["id"] == logo_id and operation["id"] == operation_id
        assert operation["logo_id"] == logo_id and operation["request_fingerprint"] == fingerprint
        assert logo["status"] == "active" and operation["status"] == "succeeded"
        assert logo["original_storage_key"] == "test/legacy/original"
        assert logo["display_storage_key"] == "test/legacy/display"
        assert logo["content_sha256"] == checksum
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logos "
                    "(id,target_kind,target_key,locale_scope,status,original_filename,declared_media_type,"
                    "quarantine_storage_key,rights_basis,usage_context,legal_note) VALUES "
                    "(:id,'manufacturer_group','saratov-lineage','ru','disabled','ru.png','image/png',"
                    "'test/ru/quarantine','generated','Russian display context','Documented language rights')"
                ),
                {"id": localized_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE catalogue_logos SET locale_scope='fi' WHERE id=:id"),
                    {"id": localized_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO catalogue_logo_operations "
                        "(id,owner_user_id,idempotency_key,operation_kind,request_fingerprint,"
                        "target_kind,target_key,locale_scope,logo_id,expected_content_sha256,status) "
                        "VALUES (:id,:owner,:key,'activate',:fp,'manufacturer_group',"
                        "'saratov-lineage','en',:logo,:sha,'awaiting_upload')"
                    ),
                    {
                        "id": uuid4(),
                        "owner": ids["owner"],
                        "key": uuid4(),
                        "fp": fingerprint,
                        "logo": localized_id,
                        "sha": checksum,
                    },
                )
        await database.dispose()
        refused = await _alembic(database_url, "downgrade", "20261117_0080")
        assert refused.returncode != 0
        assert "Cannot downgrade Catalogue logo locales" in refused.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "20261209_0081"
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_logos WHERE id=:id AND locale_scope='ru'"),
                    {"id": localized_id},
                )
                == 1
            )
            # Only this disposable test's own synthetic row is removed to exercise
            # the explicitly supported legacy-only downgrade path.
            await connection.execute(
                text("DELETE FROM catalogue_logos WHERE id=:id"), {"id": localized_id}
            )
        await database.dispose()
        downgraded = await _alembic(database_url, "downgrade", "20261117_0080")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_logos WHERE id=:id AND content_sha256=:sha"
                    ),
                    {"id": logo_id, "sha": checksum},
                )
                == 1
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_logo_operations "
                        "WHERE id=:id AND logo_id=:logo AND request_fingerprint=:fp"
                    ),
                    {"id": operation_id, "logo": logo_id, "fp": fingerprint},
                )
                == 1
            )
        await database.dispose()
        reupgraded = await _alembic(database_url, "upgrade", "head")
        assert reupgraded.returncode == 0, reupgraded.stderr
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
