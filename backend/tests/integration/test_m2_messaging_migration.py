"""Migration and database-invariant coverage for M2 messaging controls."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


async def _expect_constraint(
    session: AsyncSession,
    statement: str,
    parameters: dict[str, object],
    constraint_name: str,
) -> None:
    with pytest.raises(IntegrityError) as error:
        async with session.begin_nested():
            await session.execute(text(statement), parameters)
    assert constraint_name in str(error.value.orig)


@pytest.mark.integration
async def test_m2_migration_constraints_indexes_and_downgrade_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261005_0042")).returncode == 0
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('user_blocks')")) is None
            assert (
                await connection.scalar(text("SELECT to_regclass('direct_message_reports')"))
                is None
            )
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261005_0043")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        first, second = UUID(int=101), UUID(int=202)
        first_collection, second_collection = uuid4(), uuid4()
        conversation_id, message_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, default_collection_id, email, password_hash, preferred_locale, "
                    "preferred_currency, status) VALUES "
                    "(:first, :first_collection, 'm2-first@example.test', 'hash', 'en', 'EUR', "
                    "'active'), "
                    "(:second, :second_collection, 'm2-second@example.test', 'hash', 'en', 'EUR', "
                    "'active')"
                ),
                {
                    "first": first,
                    "second": second,
                    "first_collection": first_collection,
                    "second_collection": second_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                    "(:first_collection, :first, 'First', 'first', true), "
                    "(:second_collection, :second, 'Second', 'second', true)"
                ),
                {
                    "first": first,
                    "second": second,
                    "first_collection": first_collection,
                    "second_collection": second_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO direct_conversations "
                    "(id, participant_1_user_id, participant_2_user_id, last_sequence, "
                    "last_message_at, participant_2_last_incoming_sequence) VALUES "
                    "(:conversation, :first, :second, 1, CURRENT_TIMESTAMP, 1)"
                ),
                {"conversation": conversation_id, "first": first, "second": second},
            )
            await connection.execute(
                text(
                    "INSERT INTO direct_messages "
                    "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                    "VALUES (:message, :conversation, 1, 1, :client, 'migration evidence')"
                ),
                {
                    "message": message_id,
                    "conversation": conversation_id,
                    "client": uuid4(),
                },
            )

        report_id = uuid4()
        async with database.sessions() as session, session.begin():
            await _expect_constraint(
                session,
                "INSERT INTO user_blocks (id, blocker_user_id, blocked_user_id) "
                "VALUES (:id, :first, :first)",
                {"id": uuid4(), "first": first},
                "ck_user_blocks_distinct_users",
            )
            await session.execute(
                text(
                    "INSERT INTO user_blocks (id, blocker_user_id, blocked_user_id) "
                    "VALUES (:id, :first, :second)"
                ),
                {"id": uuid4(), "first": first, "second": second},
            )
            await _expect_constraint(
                session,
                "INSERT INTO user_blocks (id, blocker_user_id, blocked_user_id) "
                "VALUES (:id, :first, :second)",
                {"id": uuid4(), "first": first, "second": second},
                "uq_user_blocks_blocker_blocked",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_message_reports "
                "(id, reporter_user_id, direct_message_id, reporter_slot, sender_slot, reason, "
                "evidence_message_body, evidence_message_created_at, "
                "evidence_conversation_created_at) VALUES "
                "(:id, :second, :message, 1, 1, 'spam', 'evidence', CURRENT_TIMESTAMP, "
                "CURRENT_TIMESTAMP)",
                {"id": uuid4(), "second": second, "message": message_id},
                "ck_direct_message_reports_slots",
            )
            await session.execute(
                text(
                    "INSERT INTO direct_message_reports "
                    "(id, reporter_user_id, direct_message_id, reporter_slot, sender_slot, reason, "
                    "reporter_details, evidence_message_body, evidence_message_created_at, "
                    "evidence_conversation_created_at) VALUES "
                    "(:id, :second, :message, 2, 1, 'other', 'context', 'migration evidence', "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                ),
                {"id": report_id, "second": second, "message": message_id},
            )
            await _expect_constraint(
                session,
                "UPDATE direct_message_reports SET evidence_message_body=NULL, "
                "evidence_purged_at=CURRENT_TIMESTAMP WHERE id=:id",
                {"id": report_id},
                "ck_direct_message_reports_evidence_shape",
            )
            await session.execute(
                text(
                    "INSERT INTO community_abuse_events (id, user_id, event_type) "
                    "VALUES (:id, :first, 'direct_message_sent')"
                ),
                {"id": uuid4(), "first": first},
            )

        async with database.engine.connect() as connection:
            indexes = set(
                await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes WHERE tablename IN "
                        "('user_blocks', 'direct_message_reports', "
                        "'direct_message_report_resolutions')"
                    )
                )
            )
        assert {
            "uq_user_blocks_blocker_blocked",
            "ix_user_blocks_blocked",
            "uq_direct_message_reports_reporter_message",
            "ix_direct_message_reports_purge_due",
            "uq_direct_message_report_resolutions_report",
        }.issubset(indexes)
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261005_0042")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('user_blocks')")) is None
            assert (
                await connection.scalar(text("SELECT to_regclass('direct_message_reports')"))
                is None
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM community_abuse_events "
                        "WHERE event_type='direct_message_sent'"
                    )
                )
                == 0
            )
        await database.dispose()
        reupgrade = await _alembic(database_url, "upgrade", "head")
        assert reupgrade.returncode == 0, reupgrade.stderr
