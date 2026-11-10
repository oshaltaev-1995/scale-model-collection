"""Bounded operator revalidation against real publication/selection services and PostgreSQL."""

import hashlib
from pathlib import Path
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_catalogue_media import _authenticate, _ready_manual_item_publication
from tests.integration.test_catalogue_media import (
    catalogue_media_context as _catalogue_media_context_fixture,  # noqa: F401
)
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    User,
)
from scale_model_collection.saratov_review_revalidation import (
    revalidate_accepted_reviews,
    verify_manifest,
)

Context = tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]


async def _published(context: Context, *, legacy: bool = False) -> tuple[UUID, UUID, UUID, bytes]:
    owner, _, database, settings, storage = context
    headers, _, owner_id, _ = await _authenticate(context)
    item_id, media, preview = await _ready_manual_item_publication(
        owner, database, settings, storage, headers, name="Synthetic accepted review", colour="blue"
    )
    if legacy:
        async with database.sessions.begin() as session:
            row = await session.get(CatalogueMedia, UUID(str(media["id"])))
            assert row is not None
            row.rights_declaration_version = "catalogue-prototype-illustration-v1"
            row.review_fingerprint = review_fingerprint(row)
        fresh = await owner.get(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication", headers=headers
        )
        assert fresh.status_code == 200 and fresh.json()["ready"]
        preview = fresh.json()
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    media_id = UUID(str(media["id"]))
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None and row.content_sha256
        checksum = row.content_sha256
        row.review_fingerprint = b"s" * 32
    return owner_id, item_id, media_id, checksum


@pytest.mark.integration
@pytest.mark.parametrize("legacy", [False, True])
async def test_revalidation_preserves_exact_history_and_restores_existing_public_authorization(
    _catalogue_media_context_fixture: Context,  # noqa: F811
    legacy: bool,
) -> None:
    context = _catalogue_media_context_fixture
    owner_id, item_id, media_id, checksum = await _published(context, legacy=legacy)
    _, _, database, settings, storage = context
    async with database.sessions() as session:
        identities = [
            set(await session.scalars(select(model.id)))
            for model in (
                CatalogueItemMediaSelection,
                CatalogueItemMediaDecision,
                CatalogueMediaItemPublication,
            )
        ]
        before_audits = await session.scalar(select(func.count()).select_from(AuditEvent))
        plan = await revalidate_accepted_reviews(
            session,
            storage=storage,
            settings=settings,
            owner_id=owner_id,
            targets={item_id: checksum},
        )
        assert plan["stale_media_ids"] == [str(media_id)]
        assert (await session.get(CatalogueMedia, media_id)).review_fingerprint == b"s" * 32  # type: ignore[union-attr]
    async with database.sessions.begin() as session:
        result = await revalidate_accepted_reviews(
            session,
            storage=storage,
            settings=settings,
            owner_id=owner_id,
            targets={item_id: checksum},
            apply=True,
            expected_plan_sha256=str(plan["plan_sha256"]),
        )
        assert result["reviews_refreshed"] == 1
        assert result["public_thumbnail"] == result["public_detail"] == 1
        if legacy:
            row = await session.get(CatalogueMedia, media_id)
            assert (
                row is not None
                and row.rights_declaration_version == "catalogue-prototype-illustration-v1"
            )
    async with database.sessions() as session:
        assert identities == [
            set(await session.scalars(select(model.id)))
            for model in (
                CatalogueItemMediaSelection,
                CatalogueItemMediaDecision,
                CatalogueMediaItemPublication,
            )
        ]
        assert (
            await session.scalar(select(func.count()).select_from(AuditEvent)) == before_audits + 1
        )
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.request_id == "PROD-UAT-CLOSEOUT-20261110")
        )
        assert event is not None and event.actor_user_id == owner_id
        assert event.metadata_json["prior_review"]["review_fingerprint"] == (b"s" * 32).hex()
        repeat = await revalidate_accepted_reviews(
            session,
            storage=storage,
            settings=settings,
            owner_id=owner_id,
            targets={item_id: checksum},
        )
    async with database.sessions.begin() as session:
        repeated = await revalidate_accepted_reviews(
            session,
            storage=storage,
            settings=settings,
            owner_id=owner_id,
            targets={item_id: checksum},
            apply=True,
            expected_plan_sha256=str(repeat["plan_sha256"]),
        )
        assert repeated["reviews_refreshed"] == 0


@pytest.mark.integration
@pytest.mark.parametrize("failure", ["checksum", "rights", "owner", "plan", "object", "facts"])
async def test_revalidation_fails_closed_without_partial_changes(
    _catalogue_media_context_fixture: Context,  # noqa: F811
    failure: str,
) -> None:
    context = _catalogue_media_context_fixture
    owner_id, item_id, media_id, checksum = await _published(context)
    _, _, database, settings, storage = context
    async with database.sessions() as session:
        before_audits = await session.scalar(select(func.count()).select_from(AuditEvent))
        plan = await revalidate_accepted_reviews(
            session,
            storage=storage,
            settings=settings,
            owner_id=owner_id,
            targets={item_id: checksum},
        )
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None
        if failure == "rights":
            row.rights_basis = "licensed"
        elif failure == "owner":
            user = await session.get(User, owner_id)
            assert user is not None
            user.is_owner_admin = False
        elif failure == "object":
            assert row.original_storage_key
            storage.objects[row.original_storage_key] = b"not the accepted image"
        elif failure == "facts":
            item = await session.get(CatalogueItem, item_id)
            assert item is not None
            item.name = "Changed after the operator preview"
    with pytest.raises(ValueError):
        async with database.sessions.begin() as session:
            await revalidate_accepted_reviews(
                session,
                storage=storage,
                settings=settings,
                owner_id=owner_id,
                targets={item_id: b"x" * 32 if failure == "checksum" else checksum},
                apply=True,
                expected_plan_sha256="0" * 64 if failure == "plan" else str(plan["plan_sha256"]),
            )
    async with database.sessions() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None and row.review_fingerprint == b"s" * 32
        assert await session.scalar(select(func.count()).select_from(AuditEvent)) == before_audits


def test_saratov_manifest_is_byte_pinned_and_matches_public_registry(tmp_path: Path) -> None:
    manifest = (
        Path(__file__).parents[3] / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json"
    )
    assert len(verify_manifest(manifest)) == 52
    changed = tmp_path / "changed.json"
    changed.write_bytes(manifest.read_bytes() + b"\n")
    assert (
        hashlib.sha256(changed.read_bytes()).digest()
        != hashlib.sha256(manifest.read_bytes()).digest()
    )
    with pytest.raises(ValueError, match="SARATOV_MANIFEST_CHANGED"):
        verify_manifest(changed)
