"""Explicit locale clears are independent of legacy disable/default fallback."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event, select
from tests.integration.test_catalogue_logo_locales import (
    _finish,
    _localized_intent,
    _public_logo_asset,
)
from tests.integration.test_catalogue_logos import _intent, _manufacturer, _payload
from tests.integration.test_catalogue_media import _authenticate, _jpeg
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.api.catalogue_logos import active_logo_projection
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CatalogueLogo, CatalogueLogoOperation, User

pytest_plugins = ("tests.integration.test_catalogue_media",)
Context = tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]


def _clear_payload(scope: str, expected: str | None = None) -> dict[str, Any]:
    return {
        "locale_scope": scope,
        "expected_active_logo_id": expected,
        "idempotency_key": str(uuid4()),
    }


@pytest.mark.integration
@pytest.mark.parametrize("scope,opposite", [("ru", "en"), ("en", "ru")])
async def test_clear_disables_only_exact_locale_and_blocks_its_default_fallback(
    catalogue_media_context: Context, scope: str, opposite: str
) -> None:
    client, _, database, _, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Explicit localized clear")
    created = {}
    for language, colour in (("default", "red"), (scope, "green"), (opposite, "blue")):
        intent, _ = await _localized_intent(client, headers, storage, target, language, colour)
        assert (await _finish(client, headers, intent))["status"] == "succeeded"
        created[language] = intent
    previous = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": scope}
    )
    previous_url = previous.json()["manufacturer"]["logo_url"]
    logo_id = created[scope]["logo"]["id"]
    cleared = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
        headers=headers,
        json=_clear_payload(scope, logo_id),
    )
    assert cleared.status_code == 200, cleared.text
    result = cleared.json()
    assert result["operation_kind"] == "clear" and result["logo_id"] == logo_id
    assert result["locale_scope"] == scope and result["status"] == "succeeded"
    assert result["result_code"] == "CATALOGUE_LOGO_CLEARED"
    assert (await client.get(previous_url, follow_redirects=False)).status_code == 404
    for language in (scope, opposite):
        public = await client.get(
            f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": language}
        )
        assert public.status_code == 200
        if language == scope:
            assert public.json()["manufacturer"]["logo_url"] is None
        else:
            assert created[opposite]["operation"]["id"] in await _public_logo_asset(
                client, public.json()["manufacturer"]["logo_url"]
            )
    detail = await client.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}",
        headers=headers,
        params={"locale_scope": scope},
    )
    assert detail.json()["cleared"] is True and detail.json()["active"] is None
    assert detail.json()["latest_operation"]["id"] == result["id"]
    async with database.sessions() as session:
        rows = list(await session.scalars(select(CatalogueLogo)))
        assert {row.locale_scope: row.status for row in rows} == {
            "default": "active",
            scope: "disabled",
            opposite: "active",
        }


@pytest.mark.integration
async def test_clear_empty_slot_is_durable_idempotent_and_visible_without_exposing_other_owner_command(
    catalogue_media_context: Context,
) -> None:
    client, other_owner, database, _, _ = catalogue_media_context
    headers, other_headers, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "No fake asset for clear")
    payload = _clear_payload("ru")
    path = f"/api/v1/catalogue/logos/targets/manufacturer/{target}"
    response = await client.post(path + "/clear", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    cleared = response.json()
    assert cleared["logo_id"] is None and cleared["expected_active_logo_id"] is None
    assert cleared["verified_at"] and cleared["completed_at"]
    replay = await client.post(path + "/clear", headers=headers, json=payload)
    assert replay.status_code == 200 and replay.json()["id"] == cleared["id"]
    changed = await client.post(
        path + "/clear", headers=headers, json={**payload, "locale_scope": "en"}
    )
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT"
    own = await client.get(path, headers=headers, params={"locale_scope": "ru"})
    assert own.json()["history"] == [] and own.json()["cleared"] is True
    assert own.json()["latest_operation"]["operation_kind"] == "clear"
    another = await other_owner.get(path, headers=other_headers, params={"locale_scope": "ru"})
    assert another.json()["cleared"] is True
    assert another.json()["latest_operation"] is None
    private = await other_owner.get(
        f"/api/v1/catalogue/logos/operations/{cleared['id']}", headers=other_headers
    )
    assert private.status_code == 404
    opposite = await client.get(path, headers=headers, params={"locale_scope": "en"})
    assert opposite.json()["cleared"] is False
    async with database.sessions() as session:
        assert list(await session.scalars(select(CatalogueLogo))) == []
        operations = list(await session.scalars(select(CatalogueLogoOperation)))
        assert len(operations) == 1 and operations[0].logo_id is None
        audits = list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.action == "catalogue.logo_cleared")
            )
        )
        assert len(audits) == 1


@pytest.mark.integration
async def test_clear_default_fallback_without_exact_asset_then_exact_activation_restores_locale(
    catalogue_media_context: Context,
) -> None:
    client, _, database, _, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Clear default fallback only in Russian")
    default, _ = await _localized_intent(client, headers, storage, target, "default", "red")
    assert (await _finish(client, headers, default))["status"] == "succeeded"
    clear_payload = _clear_payload("ru")
    clear = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
        headers=headers,
        json=clear_payload,
    )
    assert clear.status_code == 200 and clear.json()["logo_id"] is None
    queries: list[str] = []

    def capture(
        _conn: Any, _cursor: Any, statement: str, _params: Any, _context: Any, _many: Any
    ) -> None:
        queries.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        async with database.sessions() as session:
            projection = await active_logo_projection(
                session, [("manufacturer", str(target))], locale="ru"
            )
            assert projection == {}
        assert len(queries) == 1  # Clear tombstone is folded into the existing projection SELECT.
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)
    replacement_default, _ = await _localized_intent(
        client,
        headers,
        storage,
        target,
        "default",
        "blue",
        expected=default["logo"]["id"],
    )
    assert (await _finish(client, headers, replacement_default))["status"] == "succeeded"
    russian_public = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": "ru"}
    )
    assert russian_public.json()["manufacturer"]["logo_url"] is None
    russian, _ = await _localized_intent(client, headers, storage, target, "ru", "green")
    assert (await _finish(client, headers, russian))["status"] == "succeeded"
    replay = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
        headers=headers,
        json=clear_payload,
    )
    assert replay.status_code == 200 and replay.json()["id"] == clear.json()["id"]
    stale = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
        headers=headers,
        json=_clear_payload("ru"),
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_LOGO_ACTIVE_STALE"
    detail = await client.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}",
        headers=headers,
        params={"locale_scope": "ru"},
    )
    assert detail.json()["cleared"] is False
    assert detail.json()["active"]["id"] == russian["logo"]["id"]
    for language, intent in (("ru", russian), ("en", replacement_default)):
        public = await client.get(
            f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": language}
        )
        assert intent["operation"]["id"] in await _public_logo_asset(
            client, public.json()["manufacturer"]["logo_url"]
        )


@pytest.mark.integration
async def test_clear_requires_owner_csrf_valid_target_and_exact_scope_cas(
    catalogue_media_context: Context,
) -> None:
    client, reviewer, database, _, storage = catalogue_media_context
    headers, reviewer_headers, _, reviewer_id = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Clear authorization and CAS")
    russian, _ = await _localized_intent(client, headers, storage, target, "ru", "green")
    assert (await _finish(client, headers, russian))["status"] == "succeeded"
    path = f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear"
    payload = _clear_payload("ru")
    for expected in (None, str(uuid4())):
        stale = await client.post(
            path, headers=headers, json={**payload, "expected_active_logo_id": expected}
        )
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "CATALOGUE_LOGO_ACTIVE_STALE"
    missing = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{uuid4()}/clear",
        headers=headers,
        json=payload,
    )
    assert missing.status_code == 404
    omitted_scope = await client.post(
        path,
        headers=headers,
        json={"idempotency_key": str(uuid4()), "expected_active_logo_id": None},
    )
    assert omitted_scope.status_code == 422
    csrf = await client.post(path, json=payload)
    assert csrf.status_code == 403
    async with database.sessions.begin() as session:
        user = await session.get(User, reviewer_id)
        assert user is not None
        user.is_owner_admin = False
    forbidden = await reviewer.post(path, headers=reviewer_headers, json=payload)
    assert forbidden.status_code == 403
    client.cookies.clear()
    anonymous = await client.post(path, headers=headers, json=payload)
    assert anonymous.status_code == 401
    async with database.sessions() as session:
        logo = await session.get(CatalogueLogo, UUID(russian["logo"]["id"]))
        assert logo is not None and logo.status == "active"
        assert not list(
            await session.scalars(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.operation_kind == "clear"
                )
            )
        )


@pytest.mark.integration
async def test_clear_general_preserves_exact_language_and_new_general_activation_wins(
    catalogue_media_context: Context,
) -> None:
    client, _, database, _, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Explicit general clear")
    default, _ = await _localized_intent(client, headers, storage, target, "default", "red")
    english, _ = await _localized_intent(client, headers, storage, target, "en", "blue")
    for intent in (default, english):
        assert (await _finish(client, headers, intent))["status"] == "succeeded"
    response = await client.post(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
        headers=headers,
        json=_clear_payload("default", default["logo"]["id"]),
    )
    assert response.status_code == 200, response.text
    public_ru = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": "ru"}
    )
    assert public_ru.json()["manufacturer"]["logo_url"] is None
    public_en = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": "en"}
    )
    assert english["operation"]["id"] in await _public_logo_asset(
        client, public_en.json()["manufacturer"]["logo_url"]
    )
    replacement, _ = await _localized_intent(client, headers, storage, target, "default", "green")
    assert (await _finish(client, headers, replacement))["status"] == "succeeded"
    public_ru = await client.get(
        f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": "ru"}
    )
    assert replacement["operation"]["id"] in await _public_logo_asset(
        client, public_ru.json()["manufacturer"]["logo_url"]
    )


@pytest.mark.integration
async def test_group_clear_stops_manufacturer_fallback_on_overview_and_landing_page(
    catalogue_media_context: Context,
) -> None:
    client, _, database, _, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "DeAgostini")
    manufacturer_mark, _ = await _localized_intent(
        client, headers, storage, target, "default", "red"
    )
    assert (await _finish(client, headers, manufacturer_mark))["status"] == "succeeded"
    english_body = _jpeg("blue")
    english = await _intent(
        client,
        headers,
        storage,
        {
            **_payload(target, english_body),
            "target_kind": "manufacturer_group",
            "target_key": "deagostini",
            "locale_scope": "en",
        },
        english_body,
    )
    assert (await _finish(client, headers, english))["status"] == "succeeded"
    cleared = await client.post(
        "/api/v1/catalogue/logos/targets/manufacturer_group/deagostini/clear",
        headers=headers,
        json=_clear_payload("ru"),
    )
    assert cleared.status_code == 200 and cleared.json()["logo_id"] is None
    for locale in ("ru", "en"):
        overview = await client.get(
            "/api/v1/catalogue/manufacturer-groups", headers={"X-OMA-Locale": locale}
        )
        assert overview.status_code == 200, overview.text
        group = next(row for row in overview.json()["items"] if row["key"] == "deagostini")
        landing = await client.get(
            f"/api/v1/catalogue/manufacturers/{target}", headers={"X-OMA-Locale": locale}
        )
        assert landing.status_code == 200, landing.text
        if locale == "ru":
            assert group["logo_url"] is None
            assert landing.json()["manufacturer"]["logo_url"] is None
        else:
            assert english["operation"]["id"] in await _public_logo_asset(client, group["logo_url"])
            assert english["operation"]["id"] in await _public_logo_asset(
                client, landing.json()["manufacturer"]["logo_url"]
            )
    # The independent manufacturer asset and its evidence were not disabled.
    async with database.sessions() as session:
        row = await session.get(CatalogueLogo, UUID(manufacturer_mark["logo"]["id"]))
        assert row is not None and row.status == "active"


@pytest.mark.integration
@pytest.mark.parametrize("scope", ["ru", "en", "default"])
async def test_clear_invalidates_pending_null_cas_authorization_but_fresh_intent_restores(
    catalogue_media_context: Context, scope: str
) -> None:
    client, other_owner, database, _, storage = catalogue_media_context
    headers, other_headers, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Pending upload cannot undo newer clear")
    if scope != "default":
        general, _ = await _localized_intent(client, headers, storage, target, "default", "red")
        assert (await _finish(client, headers, general))["status"] == "succeeded"
    pending, _ = await _localized_intent(client, headers, storage, target, scope, "green")
    path = f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear"
    cleared = await other_owner.post(path, headers=other_headers, json=_clear_payload(scope))
    assert cleared.status_code == 200 and cleared.json()["logo_id"] is None
    result = await _finish(client, headers, pending)
    assert result["status"] == "stale"
    assert result["result_code"] == result["failure_code"] == "CATALOGUE_LOGO_ACTIVE_STALE"
    assert result["retryable"] is False and result["activated_at"] is None
    # Reconciliation removes only that stale attempt's unreferenced partial writes.
    assert not any(pending["operation"]["id"] in key for key in storage.objects)
    detail = await client.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}",
        headers=headers,
        params={"locale_scope": scope},
    )
    assert detail.json()["active"] is None and detail.json()["cleared"] is True
    fresh, _ = await _localized_intent(client, headers, storage, target, scope, "blue")
    async with database.sessions() as session:
        authorized = await session.get(CatalogueLogoOperation, UUID(fresh["operation"]["id"]))
        assert authorized is not None
        assert authorized.expected_clear_operation_id == UUID(cleared.json()["id"])
    assert (await _finish(client, headers, fresh))["status"] == "succeeded"
    # A resumed pre-clear command retains its old result and cannot adopt new authorization.
    replay = await _finish(client, headers, pending)
    assert replay["status"] == "stale"
    detail = await client.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target}",
        headers=headers,
        params={"locale_scope": scope},
    )
    assert detail.json()["active"]["id"] == fresh["logo"]["id"]


@pytest.mark.integration
async def test_clear_during_processing_invalidates_the_activation_before_cutover(
    catalogue_media_context: Context, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, database, _, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    target = await _manufacturer(database, "Clear after derivative write")
    pending, _ = await _localized_intent(client, headers, storage, target, "ru", "green")
    original_put = storage.put
    cleared: dict[str, Any] | None = None

    async def put_then_clear(*, key: str, body: bytes, content_type: str) -> None:
        nonlocal cleared
        await original_put(key=key, body=body, content_type=content_type)
        if key.endswith("/display.webp"):
            response = await client.post(
                f"/api/v1/catalogue/logos/targets/manufacturer/{target}/clear",
                headers=headers,
                json=_clear_payload("ru"),
            )
            assert response.status_code == 200, response.text
            cleared = response.json()

    monkeypatch.setattr(storage, "put", put_then_clear)
    result = await _finish(client, headers, pending)
    assert cleared is not None and result["status"] == "stale"
    assert not any(pending["operation"]["id"] in key for key in storage.objects)
    async with database.sessions() as session:
        row = await session.get(CatalogueLogo, UUID(pending["logo"]["id"]))
        assert row is not None and row.status == "failed"
        assert not list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.action == "catalogue.logo_activated")
            )
        )
