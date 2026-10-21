"""Owner-only bounded Catalogue material export coverage."""

from __future__ import annotations

import asyncio
import hashlib
import json
import zipfile
from collections.abc import AsyncIterator
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_catalogue_media import (
    _approve_primary,
    _catalogue_item_with_series,
    _jpeg,
    _submit,
)
from tests.integration.test_private_media import MemoryStorage, _register_login

from scale_model_collection.api.catalogue_exports import router as catalogue_exports_router
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    User,
)
from scale_model_collection.storage import StorageNotFound

ORIGIN = "http://testserver"
EXPORT_PATH = "/api/v1/catalogue/exports/materials"


class ExportMemoryStorage(MemoryStorage):
    async def download_to_path(self, *, key: str, path: Path) -> None:
        if key not in self.objects:
            raise StorageNotFound("missing")
        await asyncio.to_thread(path.write_bytes, self.objects[key])


@pytest.fixture
async def catalogue_export_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, ExportMemoryStorage]
]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers, catalogue_presentation_groups "
                "RESTART IDENTITY CASCADE"
            )
        )
    storage = ExportMemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    if not any(getattr(route, "path", None) == EXPORT_PATH for route in app.routes):
        app.include_router(catalogue_exports_router)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
    ):
        yield guest, reviewer, owner, database, settings, storage
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers, catalogue_presentation_groups "
                "RESTART IDENTITY CASCADE"
            )
        )
    await database.dispose()


async def _authenticated_users(
    context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, ExportMemoryStorage],
) -> tuple[dict[str, str], dict[str, str]]:
    _guest, reviewer, owner, database, settings, _storage = context
    reviewer_headers = await _register_login(
        reviewer, database, settings, "catalogue-export-reviewer@example.com"
    )
    owner_headers = await _register_login(
        owner, database, settings, "catalogue-export-owner@example.com"
    )
    async with database.sessions.begin() as session:
        users = {
            row.email: row
            for row in await session.scalars(
                select(User).where(
                    User.email.in_(
                        (
                            "catalogue-export-reviewer@example.com",
                            "catalogue-export-owner@example.com",
                        )
                    )
                )
            )
        }
        users["catalogue-export-reviewer@example.com"].is_catalogue_reviewer = True
        owner_user = users["catalogue-export-owner@example.com"]
        owner_user.is_catalogue_reviewer = True
        owner_user.is_owner_admin = True
    return reviewer_headers, owner_headers


@pytest.mark.integration
async def test_material_export_is_owner_only_and_contains_real_selected_files(
    catalogue_export_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, ExportMemoryStorage
    ],
) -> None:
    guest, reviewer, owner, database, settings, storage = catalogue_export_context
    reviewer_headers, owner_headers = await _authenticated_users(catalogue_export_context)
    item_id, series_id = await _catalogue_item_with_series(database, "Exported review model")
    submitted = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("purple"),
        rights={
            "rights_basis": "licensed",
            "rights_confirmed": True,
            "source_url": "https://example.test/source",
            "licence_name": "Example licence",
            "licence_url": "https://example.test/licence",
        },
    )
    await _approve_primary(reviewer, reviewer_headers, submitted)
    review_page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series_id)},
    )
    fingerprint = review_page.json()["items"][0]["selection"]["selection_fingerprint"]
    decision = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": fingerprint,
            "expected_item_lock_version": review_page.json()["items"][0]["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200, decision.text

    params = {
        "scope_kind": "series",
        "scope_key": str(series_id),
        "derivative_kind": "detail",
    }
    unauthenticated = await guest.get(EXPORT_PATH, params=params)
    assert unauthenticated.status_code == 401
    forbidden = await reviewer.get(EXPORT_PATH, headers=reviewer_headers, params=params)
    assert forbidden.status_code == 403

    response = await owner.get(EXPORT_PATH, headers=owner_headers, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["cache-control"] == "no-store"
    assert "catalogue-materials-series" in response.headers["content-disposition"]
    with zipfile.ZipFile(BytesIO(response.content)) as archive:
        names = set(archive.namelist())
        assert "manifest.json" in names
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "oma-verstas-catalogue-material-export"
        assert manifest["scope"] == {"kind": "series", "key": str(series_id)}
        assert manifest["item_count"] == 1
        assert manifest["selected_item_count"] == 1
        record = manifest["items"][0]
        assert record["catalogue_item_id"] == str(item_id)
        assert record["selection"]["selected_media"]["rights"] == {
            "basis": "licensed",
            "declaration_version": "catalogue-media-rights-v1",
            "declared_at": record["selection"]["selected_media"]["rights"]["declared_at"],
            "confirmed": True,
            "source_url": "https://example.test/source",
            "licence_name": "Example licence",
            "licence_url": "https://example.test/licence",
            "permission_reference": None,
            "evidence_note": None,
            "attribution_required": False,
            "public_attribution": None,
        }
        assert record["decision"]["decision"] == "suitable"
        original_name = record["selection"]["files"]["original"]
        derivative_name = record["selection"]["files"]["selected_derivative"]
        assert {original_name, derivative_name} <= names
        for filename in (original_name, derivative_name):
            payload = archive.read(filename)
            assert manifest["file_integrity"][filename] == {
                "byte_size": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        serialized = json.dumps(manifest, sort_keys=True)
        assert "storage_key" not in serialized
        assert "signature=" not in serialized

    async with database.sessions() as session:
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "catalogue.material_exported")
        )
    assert event is not None
    assert event.actor_user_id is not None
    assert event.metadata_json["item_count"] == 1

    group_id = uuid4()
    async with database.sessions.begin() as session:
        session.add(
            CataloguePresentationGroup(
                id=group_id,
                key="owner-export-fixture",
                display_name_en="Owner export fixture",
                display_name_ru="Тест выгрузки владельца",
                editorial_state="draft",
            )
        )
        session.add(
            CataloguePresentationGroupItem(
                presentation_group_id=group_id,
                catalogue_item_id=item_id,
                ordinal=1,
            )
        )
    group_response = await owner.get(
        EXPORT_PATH,
        headers=owner_headers,
        params={
            "scope_kind": "presentation_group",
            "scope_key": "owner-export-fixture",
            "derivative_kind": "detail",
        },
    )
    assert group_response.status_code == 200, group_response.text
    with zipfile.ZipFile(BytesIO(group_response.content)) as archive:
        group_manifest = json.loads(archive.read("manifest.json"))
    assert group_manifest["scope"] == {
        "kind": "presentation_group",
        "key": "owner-export-fixture",
    }
    assert [row["catalogue_item_id"] for row in group_manifest["items"]] == [str(item_id)]


@pytest.mark.integration
async def test_material_export_rejects_unknown_and_pages_over_limit_scopes(
    catalogue_export_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, ExportMemoryStorage
    ],
) -> None:
    _guest, _reviewer, owner, database, _settings, _storage = catalogue_export_context
    _reviewer_headers, owner_headers = await _authenticated_users(catalogue_export_context)

    unknown = await owner.get(
        EXPORT_PATH,
        headers=owner_headers,
        params={"scope_kind": "presentation_group", "scope_key": "not-a-group"},
    )
    assert unknown.status_code == 404
    assert unknown.json()["detail"]["code"] == "CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN"

    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Oversized export maker")
        for index in range(501):
            await mutation.create_item(
                manufacturer_id=manufacturer.id,
                name=f"Oversized export model {index:03d}",
            )
        manufacturer_id = manufacturer.id
    plan = await owner.get(
        f"{EXPORT_PATH}/plan",
        headers=owner_headers,
        params={"scope_kind": "manufacturer", "scope_key": str(manufacturer_id)},
    )
    assert plan.status_code == 200, plan.text
    assert plan.json() == {
        "scope_item_count": 501,
        "part_count": 2,
        "part_size": 500,
    }

    first = await owner.get(
        EXPORT_PATH,
        headers=owner_headers,
        params={"scope_kind": "manufacturer", "scope_key": str(manufacturer_id)},
    )
    second = await owner.get(
        EXPORT_PATH,
        headers=owner_headers,
        params={
            "scope_kind": "manufacturer",
            "scope_key": str(manufacturer_id),
            "part": 2,
        },
    )
    assert first.status_code == second.status_code == 200
    with zipfile.ZipFile(BytesIO(first.content)) as archive:
        first_manifest = json.loads(archive.read("manifest.json"))
    with zipfile.ZipFile(BytesIO(second.content)) as archive:
        second_manifest = json.loads(archive.read("manifest.json"))
    assert first_manifest["scope_item_count"] == second_manifest["scope_item_count"] == 501
    assert first_manifest["part"] == 1
    assert second_manifest["part"] == 2
    assert first_manifest["part_count"] == second_manifest["part_count"] == 2
    exported_ids = {
        row["catalogue_item_id"]
        for manifest in (first_manifest, second_manifest)
        for row in manifest["items"]
    }
    assert len(exported_ids) == 501

    missing_part = await owner.get(
        EXPORT_PATH,
        headers=owner_headers,
        params={
            "scope_kind": "manufacturer",
            "scope_key": str(manufacturer_id),
            "part": 3,
        },
    )
    assert missing_part.status_code == 404
    assert missing_part.json()["detail"]["code"] == "CATALOGUE_MATERIAL_EXPORT_PART_INVALID"
