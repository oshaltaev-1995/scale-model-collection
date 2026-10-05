"""Migration and database-invariant coverage for M1 direct messaging."""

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
async def test_m1_migration_constraints_indexes_and_downgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261004_0041")).returncode == 0
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('direct_conversations')")) is None
            )
            assert await connection.scalar(text("SELECT to_regclass('direct_messages')")) is None
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261005_0042")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        first = UUID(int=101)
        second = UUID(int=202)
        conversation_id = uuid4()
        message_id = uuid4()
        client_message_id = uuid4()
        first_collection = uuid4()
        second_collection = uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, default_collection_id, email, password_hash, preferred_locale, "
                    "preferred_currency, status) VALUES "
                    "(:first, :first_collection, 'm1-first@example.test', 'hash', 'en', 'EUR', "
                    "'active'), "
                    "(:second, :second_collection, 'm1-second@example.test', 'hash', 'en', 'EUR', "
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
                    "VALUES (:id, :conversation, 1, 1, :client_message_id, 'first message')"
                ),
                {
                    "id": message_id,
                    "conversation": conversation_id,
                    "client_message_id": client_message_id,
                },
            )

        async with database.sessions() as session, session.begin():
            base_conversation = {
                "id": uuid4(),
                "first": first,
                "second": second,
            }
            await _expect_constraint(
                session,
                "INSERT INTO direct_conversations "
                "(id, participant_1_user_id, participant_2_user_id, last_sequence, "
                "last_message_at) VALUES (:id, :second, :first, 1, CURRENT_TIMESTAMP)",
                base_conversation,
                "ck_direct_conversations_canonical_pair",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_conversations "
                "(id, participant_1_user_id, participant_2_user_id, last_sequence, "
                "last_message_at) VALUES (:id, :first, :first, 1, CURRENT_TIMESTAMP)",
                base_conversation,
                "ck_direct_conversations_canonical_pair",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_conversations "
                "(id, participant_1_user_id, participant_2_user_id, last_sequence, "
                "last_message_at) VALUES (:id, :first, :second, 1, CURRENT_TIMESTAMP)",
                base_conversation,
                "uq_direct_conversations_live_pair",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_conversations "
                "(id, participant_1_user_id, participant_2_user_id, last_sequence, "
                "last_message_at) VALUES (:id, NULL, :second, 1, CURRENT_TIMESTAMP)",
                base_conversation,
                "ck_direct_conversations_participant_1_shape",
            )
            await _expect_constraint(
                session,
                "UPDATE direct_conversations SET participant_1_last_read_sequence=2 "
                "WHERE id=:conversation",
                {"conversation": conversation_id},
                "ck_direct_conversations_participant_1_read_sequence",
            )

            base_message = {
                "id": uuid4(),
                "conversation": conversation_id,
                "client": uuid4(),
            }
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 0, 1, :client, 'invalid')",
                base_message,
                "ck_direct_messages_sequence",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 2, 3, :client, 'invalid')",
                base_message,
                "ck_direct_messages_sender_slot",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 2, 1, :client, E'  \\n  ')",
                base_message,
                "ck_direct_messages_body_shape",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 2, 1, :client, repeat('x', 4001))",
                base_message,
                "ck_direct_messages_body_shape",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 1, 2, :client, 'duplicate sequence')",
                base_message,
                "uq_direct_messages_conversation_sequence",
            )
            await _expect_constraint(
                session,
                "INSERT INTO direct_messages "
                "(id, conversation_id, sequence_no, sender_slot, client_message_id, body) "
                "VALUES (:id, :conversation, 2, 1, :client, 'duplicate client id')",
                {
                    **base_message,
                    "client": client_message_id,
                },
                "uq_direct_messages_sender_client_id",
            )
            await session.execute(
                text(
                    "UPDATE direct_messages SET body=NULL, moderation_removed_at=CURRENT_TIMESTAMP "
                    "WHERE id=:id"
                ),
                {"id": message_id},
            )
            await session.execute(
                text(
                    "UPDATE direct_conversations SET participant_1_user_id=NULL, "
                    "participant_1_erased_at=CURRENT_TIMESTAMP WHERE id=:id"
                ),
                {"id": conversation_id},
            )

        async with database.engine.connect() as connection:
            index_names = set(
                await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes "
                        "WHERE tablename IN ('direct_conversations', 'direct_messages')"
                    )
                )
            )
            erased_shape = (
                await connection.execute(
                    text(
                        "SELECT participant_1_user_id, participant_1_erased_at "
                        "FROM direct_conversations WHERE id=:id"
                    ),
                    {"id": conversation_id},
                )
            ).one()
            removed_shape = (
                await connection.execute(
                    text("SELECT body, moderation_removed_at FROM direct_messages WHERE id=:id"),
                    {"id": message_id},
                )
            ).one()
        assert {
            "uq_direct_conversations_live_pair",
            "ix_direct_conversations_participant_1_inbox",
            "ix_direct_conversations_participant_2_inbox",
            "uq_direct_messages_conversation_sequence",
            "uq_direct_messages_sender_client_id",
        }.issubset(index_names)
        assert erased_shape[0] is None and erased_shape[1] is not None
        assert removed_shape[0] is None and removed_shape[1] is not None
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261004_0041")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('direct_conversations')")) is None
            )
            assert await connection.scalar(text("SELECT to_regclass('direct_messages')")) is None
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
