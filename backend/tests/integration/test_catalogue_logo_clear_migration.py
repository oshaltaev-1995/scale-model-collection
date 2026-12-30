"""Clear migration preserves prior logo history and refuses destructive downgrade."""

import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_logo_clear_migration_round_trip_shape_and_history_guard() -> None:
    async with _migration_database() as database_url:
        previous = await _alembic(database_url, "upgrade", "20261211_0084")
        assert previous.returncode == 0, previous.stderr
        owner, collection, logo, activation, clear = [uuid4() for _ in range(5)]
        checksum = hashlib.sha256(b"existing reviewed logo").digest()
        fingerprint = hashlib.sha256(b"existing exact activation").digest()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id,default_collection_id,email,password_hash,preferred_locale,"
                    "preferred_currency,status) VALUES (:id,:collection,'clear-migration@example.test',"
                    "'synthetic','ru','EUR','active')"
                ),
                {"id": owner, "collection": collection},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id,owner_user_id,name,slug,is_default) "
                    "VALUES (:id,:owner,'Synthetic','synthetic',true)"
                ),
                {"id": collection, "owner": owner},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logos (id,target_kind,target_key,locale_scope,status,"
                    "original_filename,declared_media_type,quarantine_storage_key,original_storage_key,"
                    "display_storage_key,rights_basis,usage_context,legal_note,content_sha256) VALUES "
                    "(:id,'manufacturer_group','deagostini','default','active','existing.png','image/png',"
                    "'test/existing/quarantine','test/existing/original','test/existing/display',"
                    "'generated','Existing display context','Existing rights note',:sha)"
                ),
                {"id": logo, "sha": checksum},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logo_operations (id,owner_user_id,idempotency_key,operation_kind,"
                    "request_fingerprint,target_kind,target_key,locale_scope,logo_id,expected_content_sha256,"
                    "status,completed_at) VALUES (:id,:owner,:key,'activate',:fp,'manufacturer_group',"
                    "'deagostini','default',:logo,:sha,'succeeded',CURRENT_TIMESTAMP)"
                ),
                {
                    "id": activation,
                    "owner": owner,
                    "key": uuid4(),
                    "fp": fingerprint,
                    "logo": logo,
                    "sha": checksum,
                },
            )
        await database.dispose()
        upgraded = await _alembic(database_url, "upgrade", "20261213_0085")
        assert upgraded.returncode == 0, upgraded.stderr
        snapshot_upgrade = await _alembic(database_url, "upgrade", "20261213_0086")
        assert snapshot_upgrade.returncode == 0, snapshot_upgrade.stderr
        snapshot_downgrade = await _alembic(database_url, "downgrade", "20261213_0085")
        assert snapshot_downgrade.returncode == 0, snapshot_downgrade.stderr
        downgraded = await _alembic(database_url, "downgrade", "20261211_0084")
        assert downgraded.returncode == 0, downgraded.stderr
        assert (await _alembic(database_url, "upgrade", "20261213_0085")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_logos WHERE id=:id AND content_sha256=:sha "
                        "AND display_storage_key='test/existing/display' AND status='active'"
                    ),
                    {"id": logo, "sha": checksum},
                )
                == 1
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_logo_operations WHERE id=:id AND logo_id=:logo "
                        "AND request_fingerprint=:fp AND operation_kind='activate'"
                    ),
                    {"id": activation, "logo": logo, "fp": fingerprint},
                )
                == 1
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logo_operations (id,owner_user_id,idempotency_key,operation_kind,"
                    "request_fingerprint,target_kind,target_key,locale_scope,logo_id,status,completed_at) "
                    "VALUES (:id,:owner,:key,'clear',:fp,'manufacturer_group','deagostini','ru',NULL,"
                    "'succeeded',CURRENT_TIMESTAMP)"
                ),
                {
                    "id": clear,
                    "owner": owner,
                    "key": uuid4(),
                    "fp": hashlib.sha256(b"exact clear").digest(),
                },
            )
        for kind, sha in (("activate", checksum), ("disable", None)):
            with pytest.raises(IntegrityError):
                async with database.engine.begin() as connection:
                    await connection.execute(
                        text(
                            "INSERT INTO catalogue_logo_operations (id,owner_user_id,idempotency_key,operation_kind,"
                            "request_fingerprint,target_kind,target_key,locale_scope,logo_id,expected_content_sha256,status) "
                            "VALUES (:id,:owner,:key,:kind,:fp,'manufacturer_group','deagostini','ru',NULL,:sha,'failed')"
                        ),
                        {
                            "id": uuid4(),
                            "owner": owner,
                            "key": uuid4(),
                            "kind": kind,
                            "fp": fingerprint,
                            "sha": sha,
                        },
                    )
        await database.dispose()
        rejected = await _alembic(database_url, "downgrade", "20261211_0084")
        assert rejected.returncode != 0
        assert "clear operation history exists" in rejected.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "20261213_0085"
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_logo_operations WHERE id=:id"),
                    {"id": clear},
                )
                == 1
            )
        await database.dispose()
        snapshot_upgrade = await _alembic(database_url, "upgrade", "20261213_0086")
        assert snapshot_upgrade.returncode == 0, snapshot_upgrade.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT expected_clear_operation_id FROM catalogue_logo_operations WHERE id=:id"
                    ),
                    {"id": activation},
                )
                is None
            )
            await connection.execute(
                text(
                    "UPDATE catalogue_logo_operations SET expected_clear_operation_id=:clear WHERE id=:id"
                ),
                {"clear": clear, "id": activation},
            )
        await database.dispose()
        rejected_snapshot = await _alembic(database_url, "downgrade", "20261213_0085")
        assert rejected_snapshot.returncode != 0
        assert "activation clear snapshots" in rejected_snapshot.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "20261213_0086"
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT expected_clear_operation_id FROM catalogue_logo_operations WHERE id=:id"
                    ),
                    {"id": activation},
                )
                == clear
            )
        await database.dispose()

        # Compare the current ORM only after replaying the remaining revisions.
        head = await _alembic(database_url, "upgrade", "head")
        assert head.returncode == 0, head.stderr
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
