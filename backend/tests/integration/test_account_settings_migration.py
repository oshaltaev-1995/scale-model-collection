"""Round-trip only the account migration on a disposable automation database."""

import asyncio
import os
from pathlib import Path

import pytest
from sqlalchemy import text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_identity import _register

pytest_plugins = "tests.integration.test_identity"
BACKEND_ROOT = Path(__file__).resolve().parents[2]


async def migration(command: str, revision: str) -> None:
    isolated_database_url()  # Fail closed before any schema mutation.
    process = await asyncio.create_subprocess_exec(
        "uv",
        "run",
        "alembic",
        command,
        revision,
        cwd=BACKEND_ROOT,
        env=os.environ.copy(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _out, error = await process.communicate()
    assert process.returncode == 0, error.decode()[-1500:]


@pytest.mark.integration
async def test_account_migration_round_trip_preserves_existing_identity_and_default_collection(
    identity_context,
):
    client, database, _settings = identity_context
    await _register(client, "migration-preservation@example.com")
    async with database.sessions() as session:
        before_users = (
            await session.execute(
                text(
                    "SELECT id,email,password_hash,status,default_collection_id FROM users ORDER BY id"
                )
            )
        ).all()
        before_collections = (
            await session.execute(
                text("SELECT id,owner_user_id,name,is_default FROM collections ORDER BY id")
            )
        ).all()
    assert len(before_users) == len(before_collections) == 1
    try:
        await migration("downgrade", "20261210_0083")
        async with database.sessions() as session:
            assert (
                await session.execute(
                    text(
                        "SELECT id,email,password_hash,status,default_collection_id FROM users ORDER BY id"
                    )
                )
            ).all() == before_users
            assert await session.scalar(text("SELECT to_regclass('account_email_changes')")) is None
        await migration("upgrade", "20261211_0084")
        async with database.sessions() as session:
            assert (
                await session.execute(
                    text(
                        "SELECT id,email,password_hash,status,default_collection_id FROM users ORDER BY id"
                    )
                )
            ).all() == before_users
            assert (
                await session.execute(
                    text("SELECT id,owner_user_id,name,is_default FROM collections ORDER BY id")
                )
            ).all() == before_collections
            assert (
                await session.scalar(text("SELECT version_num FROM alembic_version"))
                == "20261211_0084"
            )
            assert await session.scalar(text("SELECT account_name FROM users")) is None
    finally:
        await migration("upgrade", "head")
