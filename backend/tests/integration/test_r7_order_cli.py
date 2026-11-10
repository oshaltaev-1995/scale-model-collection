"""Real PostgreSQL coverage for the bounded operator-assisted R7 order entry point."""

from __future__ import annotations

import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_r7_foundation import _owner_and_item

from scale_model_collection.catalogue_illustration_visual_standard import (
    VISUAL_STANDARD_CHECKSUM,
    VISUAL_STANDARD_VERSION,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    Session,
    User,
)
from scale_model_collection.r7_handoff import R7HandoffCommand, R7HandoffService
from scale_model_collection.r7_media_recovery import R7AuthorityDenied, R7Conflict
from scale_model_collection.r7_models import (
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_order_cli import R7OrderRequest, prepare_exact_order
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_r7_foundation",)


def _settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7-order-test-worker",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl("http://garage:3900"),
        s3_public_endpoint_url=AnyHttpUrl("http://127.0.0.1:13900"),
        s3_region="garage",
        s3_bucket="smc-r7-order-test",
        s3_access_key=SecretStr("r7-order-test-access"),
        s3_secret_key=SecretStr("r7-order-test-secret"),
    )


async def _owner_session(database, owner_id: UUID) -> UUID:  # type: ignore[no-untyped-def]
    now = utcnow()
    stored = Session(
        user_id=owner_id,
        token_hash=uuid4().bytes + uuid4().bytes,
        csrf_hash=uuid4().bytes + uuid4().bytes,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=2),
    )
    async with database.sessions.begin() as session:
        session.add(stored)
        await session.flush([stored])
    return stored.id


def _request(owner_id: UUID, session_id: UUID, item_id: UUID) -> R7OrderRequest:
    return R7OrderRequest(
        schema_version=1,
        request_id=uuid4(),
        catalogue_item_id=item_id,
        authorized_owner_user_id=owner_id,
        owner_session_id=session_id,
        normalized_identity="Rights-cleared R7 operator pilot sedan",
        subject_facts={
            "canonical_name": "Rights-cleared R7 operator pilot sedan",
            "manufacturer": "OMA VERSTAS synthetic fixture",
            "model_number": "R7-PILOT-1",
            "scale": "1:43",
            "colour": "terracotta",
            "vehicle_type": "passenger_car",
        },
        instruction=(
            "Create a new fully synthetic museum-catalogue illustration of the described "
            "mid-century passenger sedan. Do not reproduce or refer to third-party imagery."
        ),
        negative_constraints=[
            "no people",
            "no registration number",
            "no text",
            "no logos",
            "no crop",
        ],
        model="operator_selected",
        model_version="recorded-at-render",
    )


@pytest.mark.integration
async def test_owner_order_prepares_exact_text_only_handoff_and_replays(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    owner_session_id = await _owner_session(r7_database, owner_id)
    request = _request(owner_id, owner_session_id, item_id)

    first = await prepare_exact_order(r7_database, request)
    second = await prepare_exact_order(r7_database, request)

    assert first["ok"] is True and first["replayed"] is False
    assert second == {**first, "replayed": True}
    assert first["visual_standard_version"] == VISUAL_STANDARD_VERSION
    assert first["visual_standard_checksum"] == VISUAL_STANDARD_CHECKSUM

    command = R7HandoffCommand(
        job_id=UUID(str(first["job_id"])),
        attempt_id=UUID(str(first["attempt_id"])),
        handoff_id=UUID(str(first["handoff_id"])),
    )
    bundle = await R7HandoffService(
        r7_database.sessions, MemoryStorage(), _settings()
    ).prepare_export(command)
    document = json.loads(bundle.body)
    assert document["evidence_mode"] == "research_grounded_text_only"
    assert document["provider"] == "interactive_file_v1"
    assert VISUAL_STANDARD_VERSION in document["rendering_instructions"]["instruction"]
    assert VISUAL_STANDARD_CHECKSUM in document["rendering_instructions"]["instruction"]
    serialized = bundle.body.decode("utf-8")
    assert "http://" not in serialized and "https://" not in serialized
    assert "storage_key" not in serialized and "private_media" not in serialized

    async with r7_database.sessions() as session:
        counts = {
            model.__name__: await session.scalar(select(func.count()).select_from(model))
            for model in (
                R7MediaRecoveryJob,
                R7SubjectIdentityVersion,
                R7GenerationPacket,
                R7RenderAttempt,
                R7RenderHandoff,
            )
        }
        assert counts == {
            "R7MediaRecoveryJob": 1,
            "R7SubjectIdentityVersion": 1,
            "R7GenerationPacket": 1,
            "R7RenderAttempt": 1,
            "R7RenderHandoff": 1,
        }
        packet = await session.get(R7GenerationPacket, UUID(str(first["packet_id"])))
        assert packet is not None and packet.assembly_state == "sealed"
        assert packet.platform_reference_pixels_supplied is False
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaDecision)) == 0
        )
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0


@pytest.mark.integration
@pytest.mark.parametrize("denial", ["revoked_session", "owner_role_removed"])
async def test_owner_order_denies_stale_authority_before_graph(r7_database, denial: str) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    owner_session_id = await _owner_session(r7_database, owner_id)
    async with r7_database.sessions.begin() as session:
        if denial == "revoked_session":
            stored = await session.get(Session, owner_session_id)
            assert stored is not None
            stored.revoked_at = utcnow()
        else:
            owner = await session.get(User, owner_id)
            assert owner is not None
            owner.is_owner_admin = False

    with pytest.raises(R7AuthorityDenied, match="fresh_owner_session_required"):
        await prepare_exact_order(r7_database, _request(owner_id, owner_session_id, item_id))

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7MediaRecoveryJob)) == 0
        assert await session.scalar(select(func.count()).select_from(R7OperationActor)) == 0


@pytest.mark.integration
async def test_owner_order_fails_closed_when_item_changes_before_replay(r7_database) -> None:  # type: ignore[no-untyped-def]
    owner_id, item_id = await _owner_and_item(r7_database)
    owner_session_id = await _owner_session(r7_database, owner_id)
    request = _request(owner_id, owner_session_id, item_id)
    await prepare_exact_order(r7_database, request)

    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        item.name = f"{item.name} changed"
        item.normalized_name = f"{item.normalized_name} changed"
        item.lock_version += 1

    with pytest.raises(R7Conflict, match="idempotency_conflict"):
        await prepare_exact_order(r7_database, request)

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7MediaRecoveryJob)) == 1
        assert await session.scalar(select(func.count()).select_from(R7RenderHandoff)) == 1
