"""Owner title changes preserve exact v1 public authorization."""

from datetime import timedelta
from urllib.parse import urlsplit
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _jpeg,
    _ready_manual_item_publication,
    _ready_series_cohort,
    _submit,
    catalogue_media_context,  # noqa: F401
)
from tests.integration.test_catalogue_quick_publish import _authorize_upload
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_r7_order_cli import _owner_session, _request

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
)
from scale_model_collection.r7_order_cli import prepare_exact_order
from scale_model_collection.security import utcnow

Context = tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]


async def _events(database: Database, item_id: UUID) -> list[CatalogueMediaItemPublication]:
    async with database.sessions() as session:
        return list(
            await session.scalars(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                .order_by(CatalogueMediaItemPublication.event_number)
            )
        )


async def _published(context: Context) -> tuple[UUID, str, dict[str, str]]:
    owner, _, database, settings, storage = context
    headers, _, _, _ = await _authenticate(context)
    item_id, media, ready = await _ready_manual_item_publication(
        owner, database, settings, storage, headers, name="Journal V1 model", colour="navy"
    )
    response = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=headers,
        json={"expected_readiness_fingerprint": ready["readiness_fingerprint"]},
    )
    assert response.status_code == 200, response.text
    return item_id, str(media["id"]), headers


async def _artwork(client: AsyncClient, storage: MemoryStorage, item_id: UUID) -> tuple[str, bytes]:
    card = (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()
    image = card["primary_image"]
    key = urlsplit(image["url"]).path.removeprefix("/read/")
    return image["media_id"], storage.objects[key]


@pytest.mark.integration
async def test_title_edit_keeps_exact_frozen_image_with_other_media_staged(
    catalogue_media_context: Context,  # noqa: F811
) -> None:
    owner, _, database, settings, storage = catalogue_media_context
    item_id, original_media, headers = await _published(catalogue_media_context)
    (old,) = await _events(database, item_id)
    original = await _artwork(owner, storage, item_id)
    assert original[0] == original_media
    authoring = f"/api/v1/catalogue/authoring/items/{item_id}"
    version = (await owner.get(authoring, headers=headers)).json()["lock_version"]

    # Unchanged material values in an older client payload do not make the edit material.
    edited = await owner.patch(
        authoring,
        headers=headers,
        json={
            "expected_lock_version": version,
            "display_name_ru": "  ГАЗ-A  ",
            "prototype_model": None,
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["display_name_ru"] == "ГАЗ-A"
    assert await _artwork(owner, storage, item_id) == original

    asset = await _submit(owner, database, settings, storage, headers, item_id, _jpeg("orange"))
    await _approve_candidate(owner, headers, asset)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{asset['id']}/select", headers=headers, json={}
    )
    assert selected.status_code == 200, selected.text
    version = (await owner.get(authoring, headers=headers)).json()["lock_version"]
    request = {"expected_lock_version": version, "display_name_en": "GAZ-A"}
    edited = await owner.patch(authoring, headers=headers, json=request)
    assert edited.status_code == 200, edited.text
    assert await _artwork(owner, storage, item_id) == original
    assert (await owner.patch(authoring, headers=headers, json=request)).status_code == 409
    request["expected_lock_version"] = edited.json()["lock_version"]
    replay = await owner.patch(authoring, headers=headers, json=request)
    assert replay.status_code == 200, replay.text
    assert replay.json()["lock_version"] == request["expected_lock_version"]
    events = await _events(database, item_id)
    assert [event.event_number for event in events] == [1, 2, 3]
    assert [event.item_facts_fingerprint for event in events][0] == old.item_facts_fingerprint
    assert len({event.item_facts_fingerprint for event in events}) == 3
    assert {
        (event.catalogue_media_id, event.selection_id, event.decision_id) for event in events
    } == {(old.catalogue_media_id, old.selection_id, old.decision_id)}
    preview = await owner.get(f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication")
    assert preview.json()["publication_state"] == "replacement_staged"
    assert preview.json()["published_media_id"] == original_media
    assert preview.json()["selected_media_id"] == asset["id"]


@pytest.mark.integration
@pytest.mark.parametrize("stale", [False, True])
async def test_editorial_title_never_revives_an_inactive_publication(
    catalogue_media_context: Context,  # noqa: F811
    stale: bool,
) -> None:
    owner, _, database, _, _ = catalogue_media_context
    item_id, _, headers = await _published(catalogue_media_context)
    if stale:
        async with database.sessions.begin() as session:
            item = await session.get(CatalogueItem, item_id)
            assert item is not None
            item.prototype_model = "Material change"
    else:
        revoked = await owner.post(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
            headers=headers,
            json={"reason": "Historical decision"},
        )
        assert revoked.status_code == 200, revoked.text
    before = [event.id for event in await _events(database, item_id)]
    authoring = f"/api/v1/catalogue/authoring/items/{item_id}"
    version = (await owner.get(authoring, headers=headers)).json()["lock_version"]
    response = await owner.patch(
        authoring,
        headers=headers,
        json={"expected_lock_version": version, "display_name_ru": "Новое название"},
    )
    assert response.status_code == 200, response.text
    assert [event.id for event in await _events(database, item_id)] == before
    assert (await owner.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"] is None


@pytest.mark.integration
async def test_returning_to_an_old_title_cannot_reactivate_a_stale_event(
    catalogue_media_context: Context,  # noqa: F811
) -> None:
    owner, _, database, _, _ = catalogue_media_context
    item_id, _, headers = await _published(catalogue_media_context)
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None and item.display_name_en is None
        item.display_name_en = "Historical edit without continuation"
    assert (await owner.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"] is None
    authoring = f"/api/v1/catalogue/authoring/items/{item_id}"
    old = (await owner.get(authoring, headers=headers)).json()
    response = await owner.patch(
        authoring,
        headers=headers,
        json={"expected_lock_version": old["lock_version"], "display_name_en": None},
    )
    assert response.status_code == 409
    assert (await owner.get(authoring, headers=headers)).json()["lock_version"] == old[
        "lock_version"
    ]
    assert len(await _events(database, item_id)) == 1
    assert (await owner.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"] is None


@pytest.mark.integration
async def test_editorial_fields_preserve_cohort_and_optional_years_are_distinct(
    catalogue_media_context: Context,  # noqa: F811
) -> None:
    owner, _, database, settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    item_id, series_id, fingerprint = await _ready_series_cohort(
        owner, owner, database, settings, storage, headers, headers, name="Cohort journal"
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=headers,
        json={"expected_readiness_fingerprint": fingerprint},
    )
    assert published.status_code == 200, published.text
    original = await _artwork(owner, storage, item_id)
    authoring = f"/api/v1/catalogue/authoring/items/{item_id}"
    version = (await owner.get(authoring, headers=headers)).json()["lock_version"]
    invalid = await owner.patch(
        authoring,
        headers=headers,
        json={"expected_lock_version": version, "prototype_production_years": "1976–1900"},
    )
    assert invalid.status_code == 422
    edited = await owner.patch(
        authoring,
        headers=headers,
        json={
            "expected_lock_version": version,
            "display_name_ru": "Модель",
            "prototype_production_years": "1976–1984",
            "prototype_production_years_source": "Original title: (1976-1984)",
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["prototype_production_years_source"] == "Original title: (1976-1984)"
    assert await _artwork(owner, storage, item_id) == original
    assert not await _events(database, item_id)
    public = (await owner.get(f"/api/v1/catalogue/items/{item_id}")).json()
    assert public["prototype_production_years"] == "1976–1984"
    assert public["release_date"] is None
    assert "prototype_production_years_source" not in public


@pytest.mark.integration
async def test_active_upload_and_factory_intents_defer_title_update(
    catalogue_media_context: Context,  # noqa: F811
) -> None:
    owner, _, database, _, storage = catalogue_media_context
    item_id, _, headers = await _published(catalogue_media_context)
    original = await _artwork(owner, storage, item_id)
    authoring = f"/api/v1/catalogue/authoring/items/{item_id}"
    version = (await owner.get(authoring, headers=headers)).json()["lock_version"]
    await _authorize_upload(owner, item_id, headers, lock_version=version)
    patch = {"expected_lock_version": version, "display_name_ru": "Модель"}
    denied = await owner.patch(authoring, headers=headers, json=patch)
    assert denied.status_code == 409
    assert denied.json()["detail"]["code"] == "CATALOGUE_AUTHORING_MEDIA_WORK_ACTIVE"
    async with database.sessions.begin() as session:
        intent = await session.scalar(select(CatalogueMediaQuickPublishIntent))
        assert intent is not None
        media = await session.get(CatalogueMedia, intent.catalogue_media_id)
        assert media is not None
        media.upload_expires_at = utcnow() - timedelta(minutes=5)
        owner_id = intent.owner_user_id
    session_id = await _owner_session(database, owner_id)
    await prepare_exact_order(database, _request(owner_id, session_id, item_id))
    denied = await owner.patch(authoring, headers=headers, json=patch)
    assert denied.status_code == 409
    assert denied.json()["detail"]["code"] == "CATALOGUE_AUTHORING_MEDIA_WORK_ACTIVE"
    assert await _artwork(owner, storage, item_id) == original
    assert len(await _events(database, item_id)) == 1
