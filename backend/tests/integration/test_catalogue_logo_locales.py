"""Independent localized logo operations, public fallback, and legacy compatibility."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue_logos import _intent, _manufacturer, _payload
from tests.integration.test_catalogue_media import _authenticate, _jpeg
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.api.catalogue_logos import _request_fingerprint
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueLogo,
    CatalogueLogoOperation,
    CatalogueManufacturer,
    CataloguePresentationGroup,
)
from scale_model_collection.storage import ReadGrant

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def _localized_intent(
    client: AsyncClient,
    headers: dict[str, str],
    storage: MemoryStorage,
    target: UUID,
    scope: str,
    colour: str,
    *,
    expected: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    body = _jpeg(colour)
    payload = {
        **_payload(target, body, expected_active_logo_id=expected),
        "locale_scope": scope,
    }
    created = await _intent(client, headers, storage, payload, body)
    return created, payload


async def _finish(
    client: AsyncClient, headers: dict[str, str], created: dict[str, Any]
) -> dict[str, Any]:
    response = await client.post(
        f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _public_logo_asset(client: AsyncClient, url: str) -> str:
    assert url.startswith("/api/v1/catalogue/logos/display/")
    display = await client.get(url, follow_redirects=False)
    assert display.status_code == 307, display.text
    assert display.headers["Cache-Control"] == "no-store"
    return display.headers["Location"]


@pytest.mark.integration
async def test_public_logo_grants_start_when_an_image_is_requested(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, database, settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    maker_id = await _manufacturer(database, "Delayed logo maker")
    async with database.sessions.begin() as session:
        series = await CatalogueMutationService(session).create_series(maker_id, "Delayed series")
        group = CataloguePresentationGroup(
            key="delayed-logo-group",
            display_name_ru="Заводские модели",
            display_name_en="Factory Models",
            editorial_state="published",
            navigation_kind="manufacturer_children",
        )
        session.add(group)
        await session.flush()

    operations: list[str] = []
    for kind, key in (
        ("manufacturer", str(maker_id)),
        ("series", str(series.id)),
        ("manufacturer_group", group.key),
    ):
        body = _jpeg("green")
        intent = await _intent(
            client,
            headers,
            storage,
            {**_payload(maker_id, body), "target_kind": kind, "target_key": key},
            body,
        )
        assert (await _finish(client, headers, intent))["status"] == "succeeded"
        operations.append(intent["operation"]["id"])

    now = datetime.now(UTC)
    grants: list[tuple[str, datetime]] = []

    async def timed_grant(*, key: str, expires_seconds: int) -> ReadGrant:
        expiry = now + timedelta(seconds=expires_seconds)
        grants.append((key, expiry))
        return ReadGrant(url=f"https://storage.test/read/{key}", expires_at=expiry)

    monkeypatch.setattr(storage, "create_read_grant", timed_grant)
    client.cookies.clear()
    root = "/api/v1/catalogue"
    maker = (await client.get(f"{root}/manufacturers/{maker_id}")).json()["manufacturer"]
    series_detail = (await client.get(f"{root}/series/{series.id}")).json()["series"]
    groups = (await client.get(f"{root}/manufacturer-groups")).json()["items"]
    group_detail = next(item for item in groups if item["key"] == group.key)
    urls = [row["logo_url"] for row in (maker, series_detail, group_detail)]
    assert grants == []

    lease = timedelta(seconds=settings.s3_read_grant_seconds)
    now += lease + timedelta(seconds=1)
    for url, operation_id in zip(urls, operations, strict=True):
        assert f"/{operation_id}/display.webp" in await _public_logo_asset(client, url)
        assert grants[-1][1] == now + lease

    # Reloading an unchanged page later can request the same image address again.
    now += lease + timedelta(seconds=1)
    await _public_logo_asset(client, urls[0])
    assert len(grants) == 4 and grants[-1][1] == now + lease

    # Previously rendered links no longer resolve when their public surface is withdrawn.
    async with database.sessions.begin() as session:
        stored_maker = await session.get(CatalogueManufacturer, maker_id)
        stored_group = await session.get(CataloguePresentationGroup, group.id)
        assert stored_maker is not None and stored_group is not None
        stored_maker.editorial_state = "archived"
        stored_group.editorial_state = "draft"
    for url in urls:
        assert (await client.get(url, follow_redirects=False)).status_code == 404
    assert len(grants) == 4


@pytest.mark.integration
async def test_locales_coexist_and_public_language_falls_back_only_to_default(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, _reviewer, database, _settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Localized identity")
    creations: dict[str, dict[str, Any]] = {}
    for scope, colour in (("default", "red"), ("ru", "green"), ("en", "blue")):
        created, _ = await _localized_intent(client, headers, storage, target, scope, colour)
        result = await _finish(client, headers, created)
        assert result["status"] == "succeeded", result
        assert result["locale_scope"] == scope
        assert created["logo"]["locale_scope"] == scope
        creations[scope] = created

    async with database.sessions() as session:
        rows = list(await session.scalars(select(CatalogueLogo)))
        assert len(rows) == 3
        assert {row.locale_scope for row in rows if row.status == "active"} == {
            "default",
            "ru",
            "en",
        }
        assert next(row for row in rows if row.locale_scope == "default").id == UUID(
            creations["default"]["logo"]["id"]
        )

    for locale in ("ru", "en"):
        public = await client.get(
            f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": locale}
        )
        assert public.status_code == 200, public.text
        assert creations[locale]["operation"]["id"] in await _public_logo_asset(
            client, public.json()["manufacturer"]["logo_url"]
        )
        history = await client.get(
            f"/api/v1/catalogue/logos/targets/manufacturer/{target}",
            headers=headers,
            params={"locale_scope": locale},
        )
        assert history.status_code == 200, history.text
        assert history.json()["locale_scope"] == locale
        assert history.json()["active"]["id"] == creations[locale]["logo"]["id"]
        assert {row["locale_scope"] for row in history.json()["history"]} == {locale}
        assert history.json()["latest_operation"]["locale_scope"] == locale

    english = creations["en"]["logo"]["id"]
    disabled = await client.post(
        f"/api/v1/catalogue/logos/{english}/disable",
        headers=headers,
        json={"idempotency_key": str(uuid4()), "expected_active_logo_id": english},
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["locale_scope"] == "en"
    public = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": "en"}
    )
    assert creations["default"]["operation"]["id"] in await _public_logo_asset(
        client, public.json()["manufacturer"]["logo_url"]
    )
    public_ru = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": "ru"}
    )
    assert creations["ru"]["operation"]["id"] in await _public_logo_asset(
        client, public_ru.json()["manufacturer"]["logo_url"]
    )
    # Existing administration clients still address the language-unspecified slot.
    legacy = await client.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}", headers=headers
    )
    assert legacy.json()["active"]["id"] == creations["default"]["logo"]["id"]


@pytest.mark.integration
async def test_localized_cas_idempotency_and_history_cursors_are_scope_bound(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, _reviewer, database, _settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Scope-bound commands")
    legacy, _ = await _localized_intent(client, headers, storage, target, "default", "red")
    assert (await _finish(client, headers, legacy))["status"] == "succeeded"
    body = _jpeg("blue")
    invalid = {
        **_payload(target, body, expected_active_logo_id=legacy["logo"]["id"]),
        "locale_scope": "en",
    }
    stale = await client.post(
        "/api/v1/catalogue/logos/upload-intent", headers=headers, json=invalid
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_LOGO_ACTIVE_STALE"
    russian, request_ru = await _localized_intent(client, headers, storage, target, "ru", "green")
    english, _ = await _localized_intent(client, headers, storage, target, "en", "blue")
    ru_result, en_result = await asyncio.gather(
        _finish(client, headers, russian), _finish(client, headers, english)
    )
    assert ru_result["status"] == en_result["status"] == "succeeded"
    replay = await client.post(
        "/api/v1/catalogue/logos/upload-intent", headers=headers, json=request_ru
    )
    assert replay.status_code == 201
    assert replay.json()["operation"]["id"] == russian["operation"]["id"]
    changed = await client.post(
        "/api/v1/catalogue/logos/upload-intent",
        headers=headers,
        json={**request_ru, "locale_scope": "en"},
    )
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT"
    for scope, previous, colour in (("default", legacy, "orange"), ("en", english, "purple")):
        replacement, _ = await _localized_intent(
            client, headers, storage, target, scope, colour, expected=previous["logo"]["id"]
        )
        assert (await _finish(client, headers, replacement))["status"] == "succeeded"
    target_url = f"/api/v1/catalogue/logos/targets/manufacturer/{target}"
    first = await client.get(target_url, headers=headers, params={"history_limit": 1})
    cursor = first.json()["history_next_cursor"]
    assert cursor
    # A default-scope cursor emitted before the language feature still works.
    decoded = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
    decoded.pop("locale_scope")
    historical_cursor = base64.urlsafe_b64encode(json.dumps(decoded).encode()).decode().rstrip("=")
    old_page = await client.get(
        target_url,
        headers=headers,
        params={"history_limit": 1, "history_cursor": historical_cursor},
    )
    assert old_page.status_code == 200, old_page.text
    wrong_scope = await client.get(
        target_url,
        headers=headers,
        params={"locale_scope": "en", "history_limit": 1, "history_cursor": cursor},
    )
    assert wrong_scope.status_code == 422
    en_first = await client.get(
        target_url, headers=headers, params={"locale_scope": "en", "history_limit": 1}
    )
    wrong_default = await client.get(
        target_url,
        headers=headers,
        params={"history_cursor": en_first.json()["history_next_cursor"]},
    )
    assert wrong_default.status_code == 422
    async with database.sessions() as session:
        operations = list(await session.scalars(select(CatalogueLogoOperation)))
        assert len(operations) == 5
        audits = list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.action == "catalogue.logo_activated")
            )
        )
        assert len(audits) == 5
        assert {row.metadata_json["locale_scope"] for row in audits} == {"default", "ru", "en"}


@pytest.mark.integration
async def test_rejected_localized_bytes_preserve_default_and_existing_language(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, _reviewer, database, _settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Protected language bytes")
    russian, _ = await _localized_intent(client, headers, storage, target, "ru", "green")
    assert (await _finish(client, headers, russian))["status"] == "succeeded"
    english, payload = await _localized_intent(client, headers, storage, target, "en", "blue")
    storage.objects[english["upload"]["fields"]["key"]] = _jpeg("purple")
    failed = await _finish(client, headers, english)
    assert failed["status"] == "failed"
    assert failed["failure_code"] == "CATALOGUE_LOGO_CONTENT_CHANGED"
    public_en = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": "en"}
    )
    assert public_en.json()["manufacturer"]["logo_url"] is None
    public_ru = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": "ru"}
    )
    assert russian["operation"]["id"] in await _public_logo_asset(
        client, public_ru.json()["manufacturer"]["logo_url"]
    )
    invalid_scope = await client.post(
        "/api/v1/catalogue/logos/upload-intent",
        headers=headers,
        json={**payload, "locale_scope": "fi", "idempotency_key": str(uuid4())},
    )
    assert invalid_scope.status_code == 422


def test_default_scope_preserves_the_historical_command_fingerprint() -> None:
    payload = _payload(uuid4(), _jpeg("blue"))
    legacy = hashlib.sha256(
        json.dumps(
            {"schema": "catalogue-logo-command-v1", "kind": "activate", **payload},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).digest()
    assert _request_fingerprint("activate", payload) == legacy
    assert _request_fingerprint("activate", {**payload, "locale_scope": "default"}) == legacy
    assert _request_fingerprint("activate", {**payload, "locale_scope": "en"}) != legacy


@pytest.mark.integration
@pytest.mark.parametrize("kind", ["series", "manufacturer_group"])
async def test_series_and_group_choose_exact_locale_without_replacing_default(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    kind: str,
) -> None:
    client, _reviewer, database, _settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    maker = await _manufacturer(database, "DeAgostini")
    if kind == "series":
        async with database.sessions.begin() as session:
            series = await CatalogueMutationService(session).resolve_or_create_series(
                maker, "Localized series"
            )
            series.editorial_state = "published"
            key = str(series.id)
    else:
        key = "deagostini"
        # A landing manufacturer's artwork must not override an explicit group slot.
        manufacturer_en, _ = await _localized_intent(
            client, headers, storage, maker, "en", "purple"
        )
        assert (await _finish(client, headers, manufacturer_en))["status"] == "succeeded"

    created_by_scope = {}
    for scope, colour in (("default", "red"), ("en", "blue")):
        body = _jpeg(colour)
        created = await _intent(
            client,
            headers,
            storage,
            {
                **_payload(maker, body),
                "target_kind": kind,
                "target_key": key,
                "locale_scope": scope,
            },
            body,
        )
        assert (await _finish(client, headers, created))["status"] == "succeeded"
        created_by_scope[scope] = created

    endpoint = "series" if kind == "series" else "manufacturer-groups"
    for locale, scope in (("ru", "default"), ("en", "en")):
        localized_headers = {"X-OMA-Locale": locale}
        listing = await client.get(f"/api/v1/catalogue/{endpoint}", headers=localized_headers)
        assert listing.status_code == 200, listing.text
        row = next(row for row in listing.json()["items"] if row.get("id", row.get("key")) == key)
        operation_id = created_by_scope[scope]["operation"]["id"]
        assert operation_id in await _public_logo_asset(client, row["logo_url"])
        if kind == "series":
            detail = await client.get(f"/api/v1/catalogue/series/{key}", headers=localized_headers)
            assert detail.status_code == 200, detail.text
            assert operation_id in await _public_logo_asset(
                client, detail.json()["series"]["logo_url"]
            )

    default_slot = await client.get(
        f"/api/v1/catalogue/logos/targets/{kind}/{key}", headers=headers
    )
    assert default_slot.status_code == 200, default_slot.text
    assert default_slot.json()["active"]["id"] == created_by_scope["default"]["logo"]["id"]
    assert len(default_slot.json()["history"]) == 1


@pytest.mark.integration
@pytest.mark.parametrize(
    ("name", "group_key"), (("DeAgostini", "deagostini"), ("Наш Автопром", "nash-avtoprom"))
)
async def test_landing_manufacturer_and_overview_share_localized_group_logo(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    name: str,
    group_key: str,
) -> None:
    client, _reviewer, database, _settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, name)
    unrelated = await _manufacturer(database, "Independent factory")
    legacy, _ = await _localized_intent(client, headers, storage, target, "default", "orange")
    independent, _ = await _localized_intent(
        client, headers, storage, unrelated, "default", "purple"
    )
    assert (await _finish(client, headers, legacy))["status"] == "succeeded"
    assert (await _finish(client, headers, independent))["status"] == "succeeded"
    group_logos = {}
    for scope, colour in (("default", "red"), ("ru", "green"), ("en", "blue")):
        body = _jpeg(colour)
        payload = {
            **_payload(target, body),
            "target_kind": "manufacturer_group",
            "target_key": group_key,
            "locale_scope": scope,
        }
        created = await _intent(client, headers, storage, payload, body)
        assert (await _finish(client, headers, created))["status"] == "succeeded"
        group_logos[scope] = created

    async def visible_operation(locale: str) -> str:
        public = await client.get(
            f"/api/v1/catalogue/manufacturers/{target}", headers={"X-Oma-Locale": locale}
        )
        groups = await client.get(
            "/api/v1/catalogue/manufacturer-groups", headers={"X-Oma-Locale": locale}
        )
        assert public.status_code == groups.status_code == 200
        group = next(row for row in groups.json()["items"] if row["key"] == group_key)
        maker_url = public.json()["manufacturer"]["logo_url"]
        assert maker_url == group["logo_url"]
        other = await client.get(
            f"/api/v1/catalogue/manufacturers/{unrelated}", headers={"X-Oma-Locale": locale}
        )
        assert independent["operation"]["id"] in await _public_logo_asset(
            client, other.json()["manufacturer"]["logo_url"]
        )
        return await _public_logo_asset(client, maker_url)

    for locale in ("ru", "en"):
        assert group_logos[locale]["operation"]["id"] in await visible_operation(locale)

    # Disabling a language slot retains the pre-existing default-then-maker fallback.
    for scope, expected in (("en", group_logos["default"]), ("default", legacy)):
        logo_id = group_logos[scope]["logo"]["id"]
        disabled = await client.post(
            f"/api/v1/catalogue/logos/{logo_id}/disable",
            headers=headers,
            json={"idempotency_key": str(uuid4()), "expected_active_logo_id": logo_id},
        )
        assert disabled.status_code == 200, disabled.text
        assert expected["operation"]["id"] in await visible_operation("en")
        assert group_logos["ru"]["operation"]["id"] in await visible_operation("ru")
