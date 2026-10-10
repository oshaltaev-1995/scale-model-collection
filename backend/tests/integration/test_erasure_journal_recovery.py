"""Journal-first account erasure and restore-replay integration coverage."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_public_collection_views import MemoryStorage

from scale_model_collection import account_erasure as account_erasure_module
from scale_model_collection.account_erasure import (
    journaled_permanently_erase_account,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.erasure_journal import (
    ErasureJournalError,
    ErasureMandate,
    JournalInventory,
    build_mandate,
)
from scale_model_collection.models import Collection, User
from scale_model_collection.privacy_quarantine import enter_privacy_quarantine
from scale_model_collection.privacy_recovery import (
    reconcile_privacy_restore,
    release_reconciled_privacy_restore,
)

pytest_plugins = "tests.integration.test_public_collection_views"


class MemoryJournal:
    def __init__(self, *, key: bytes = b"j" * 32, fail: bool = False) -> None:
        self.key = key
        self.fail = fail
        self.entries: dict[UUID, tuple[ErasureMandate, bytes]] = {}

    async def append(
        self, *, operation_id: UUID, user_id: UUID, mandated_at: datetime
    ) -> ErasureMandate:
        if self.fail:
            raise ErasureJournalError("unavailable")
        candidate = build_mandate(
            operation_id=operation_id,
            user_id=user_id,
            mandated_at=mandated_at,
            integrity_key=self.key,
            integrity_key_id="v1",
        )
        existing = self.entries.setdefault(operation_id, candidate)
        if existing[0] != candidate[0]:
            raise ErasureJournalError("operation conflict")
        return existing[0]

    async def get(self, *, operation_id: UUID) -> ErasureMandate | None:
        value = self.entries.get(operation_id)
        return None if value is None else value[0]

    async def inventory(self) -> JournalInventory:
        import hashlib

        digest = hashlib.sha256()
        mandates = []
        for operation_id in sorted(self.entries, key=str):
            mandate, body = self.entries[operation_id]
            digest.update(mandate.object_key.encode() + b"\0" + body)
            mandates.append(mandate)
        return JournalInventory(mandates=tuple(mandates), sha256=digest.hexdigest())


async def _user(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
) -> UUID:
    await _register_verify_login(client, database, settings, email=email)
    async with database.sessions() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.id


@pytest.mark.integration
async def test_journal_failure_aborts_before_account_mutation(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_views_context
    user_id = await _user(
        client,
        database,
        settings,
        email="journal-unavailable@example.com",
    )

    with pytest.raises(ErasureJournalError, match="unavailable"):
        await journaled_permanently_erase_account(
            database.sessions,
            storage,
            settings,
            MemoryJournal(fail=True),
            user_id=user_id,
            confirmation=f"ERASE:{user_id}",
            operator_label="integration",
            reason="synthetic test",
            operation_id=uuid4(),
        )

    async with database.sessions() as session:
        surviving = await session.get(User, user_id)
        assert surviving is not None
        assert surviving.deleted_at is None


@pytest.mark.integration
async def test_local_erasure_failure_leaves_durable_mandate_for_retry(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, storage = public_views_context
    user_id = await _user(
        client,
        database,
        settings,
        email="journal-local-failure@example.com",
    )
    journal = MemoryJournal()
    operation_id = uuid4()
    authoritative_erasure = account_erasure_module.permanently_erase_account

    async def fail_after_journal(*args: object, **kwargs: object) -> object:
        raise RuntimeError("synthetic local erasure failure")

    monkeypatch.setattr(
        account_erasure_module,
        "permanently_erase_account",
        fail_after_journal,
    )
    with pytest.raises(RuntimeError, match="synthetic local erasure failure"):
        await journaled_permanently_erase_account(
            database.sessions,
            storage,
            settings,
            journal,
            user_id=user_id,
            confirmation=f"ERASE:{user_id}",
            operator_label="integration",
            reason="synthetic failure",
            operation_id=operation_id,
        )

    assert (await journal.get(operation_id=operation_id)) is not None
    async with database.sessions() as session:
        assert await session.get(User, user_id) is not None

    monkeypatch.setattr(
        account_erasure_module,
        "permanently_erase_account",
        authoritative_erasure,
    )
    retried = await journaled_permanently_erase_account(
        database.sessions,
        storage,
        settings,
        journal,
        user_id=user_id,
        confirmation=f"ERASE:{user_id}",
        operator_label="integration",
        reason="synthetic retry",
        operation_id=operation_id,
    )
    assert retried.erasure.already_erased is False
    assert len(journal.entries) == 1


@pytest.mark.integration
async def test_journaled_erasure_is_retry_safe_and_replay_reerases_restored_user(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    tmp_path: Path,
) -> None:
    client, database, settings, storage = public_views_context
    user_id = await _user(
        client,
        database,
        settings,
        email="journal-replay@example.com",
    )
    journal = MemoryJournal()
    operation_id = uuid4()
    now = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)
    async with database.sessions() as session:
        original = await session.get(User, user_id)
        assert original is not None
        default_collection_id = original.default_collection_id

    first = await journaled_permanently_erase_account(
        database.sessions,
        storage,
        settings,
        journal,
        user_id=user_id,
        confirmation=f"ERASE:{user_id}",
        operator_label="integration",
        reason="synthetic test",
        operation_id=operation_id,
        now=now,
    )
    repeated = await journaled_permanently_erase_account(
        database.sessions,
        storage,
        settings,
        journal,
        user_id=user_id,
        confirmation=f"ERASE:{user_id}",
        operator_label="integration",
        reason="synthetic retry",
        operation_id=operation_id,
        now=now,
    )

    assert first.erasure.already_erased is False
    assert repeated.erasure.already_erased is True
    assert len(journal.entries) == 1

    # Simulate restoration of the pre-erasure database identity without touching
    # any manual environment: the isolated test database receives the same UUID.
    async with database.sessions.begin() as session:
        session.add(
            User(
                id=user_id,
                default_collection_id=default_collection_id,
                email="restored-journal-replay@example.com",
                password_hash="synthetic",
                status="active",
                email_verified_at=now,
            )
        )
        await session.flush()
        session.add(
            Collection(
                id=default_collection_id,
                owner_user_id=user_id,
                name="Restored synthetic collection",
                slug="restored-synthetic-collection",
                is_default=True,
                visibility="private",
            )
        )
    marker = tmp_path / "privacy" / "active"
    enter_privacy_quarantine(marker, entered_at=now)
    evidence_path = tmp_path / "evidence" / "reconciliation.json"
    evidence = await reconcile_privacy_restore(
        database,
        storage,
        journal,
        settings,
        marker=marker,
        evidence_path=evidence_path,
        now=now,
    )

    assert evidence.status == "verified"
    assert evidence.mandates_reapplied == 1
    assert evidence.journaled_users_remaining == 0
    assert evidence_path.stat().st_mode & 0o777 == 0o600
    assert marker.exists(), "reconciliation must not automatically release quarantine"
    async with database.sessions() as session:
        assert await session.get(User, user_id) is None
    await release_reconciled_privacy_restore(
        database,
        journal,
        marker=marker,
        evidence_path=evidence_path,
    )
    assert not marker.exists()
