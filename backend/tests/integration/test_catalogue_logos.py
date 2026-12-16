"""R2D.2B durable Catalogue-logo administration contracts."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from tests.integration.test_catalogue_media import (
    ORIGIN,
    _authenticate,
    _jpeg,
)
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.api import catalogue_logos as catalogue_logos_api
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CatalogueLogo,
    CatalogueLogoOperation,
    CatalogueManufacturer,
    CatalogueSeries,
    User,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import StorageError

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def _manufacturer(database: Database, name: str) -> UUID:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        row = await mutation.resolve_or_create_manufacturer(name)
        row.editorial_state = "published"
        return row.id


def _payload(
    target_id: UUID,
    body: bytes,
    *,
    expected_active_logo_id: str | None = None,
    idempotency_key: UUID | None = None,
    filename: str = "identity.jpg",
) -> dict[str, Any]:
    return {
        "target_kind": "manufacturer",
        "target_key": str(target_id),
        "filename": filename,
        "media_type": "image/jpeg",
        "rights_basis": "own_work",
        "source_url": None,
        "rights_holder": None,
        "author": "OMA VERSTAS studio",
        "usage_context": "Small identity artwork beside the exact Catalogue target.",
        "legal_note": "Owner reviewed this exact file for this exact display context.",
        "public_attribution": "OMA VERSTAS original artwork",
        "rights_confirmed": True,
        "idempotency_key": str(idempotency_key or uuid4()),
        "expected_active_logo_id": expected_active_logo_id,
        "expected_content_sha256": hashlib.sha256(body).hexdigest(),
    }


async def _intent(
    client: AsyncClient,
    headers: dict[str, str],
    storage: MemoryStorage,
    payload: dict[str, Any],
    body: bytes,
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/catalogue/logos/upload-intent", headers=headers, json=payload
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["upload"] is not None
    storage.objects[result["upload"]["fields"]["key"]] = body
    return result


async def _activate(
    client: AsyncClient,
    headers: dict[str, str],
    storage: MemoryStorage,
    target_id: UUID,
    body: bytes,
    *,
    expected_active_logo_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    created = await _intent(
        client,
        headers,
        storage,
        _payload(target_id, body, expected_active_logo_id=expected_active_logo_id),
        body,
    )
    response = await client.post(
        f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "succeeded", response.text
    return created, response.json()


@pytest.mark.integration
async def test_logo_admin_role_csrf_and_private_projection_boundaries(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Role boundary maker")
    body = _jpeg("purple")
    payload = _payload(target_id, body)

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_catalogue_reviewer = True

    assert (
        await reviewer.get("/api/v1/catalogue/logos/targets", headers=reviewer_headers)
    ).status_code == 403
    assert (
        await reviewer.post(
            "/api/v1/catalogue/logos/upload-intent", headers=reviewer_headers, json=payload
        )
    ).status_code == 403

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = False
    assert (
        await reviewer.get("/api/v1/catalogue/logos/targets", headers=reviewer_headers)
    ).status_code == 403

    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest:
        assert (await guest.get("/api/v1/catalogue/logos/targets")).status_code == 401
        public = await guest.get("/api/v1/catalogue/manufacturer-groups")
        assert public.status_code == 200

    # The authenticated Owner session alone is insufficient for unsafe commands.
    assert (
        await owner.post("/api/v1/catalogue/logos/upload-intent", json=payload)
    ).status_code == 403
    allowed = await owner.get("/api/v1/catalogue/logos/targets", headers=owner_headers)
    assert allowed.status_code == 200

    created, _operation = await _activate(owner, owner_headers, storage, target_id, body)
    evidence = await owner.get(
        f"/api/v1/catalogue/logos/{created['logo']['id']}/evidence", headers=owner_headers
    )
    assert evidence.status_code == 200
    assert evidence.json()["legal_note"].startswith("Owner reviewed")
    detail = await owner.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target_id}", headers=owner_headers
    )
    assert detail.status_code == 200
    serialized = detail.text
    assert "legal_note" not in serialized
    assert "quarantine_storage_key" not in serialized
    assert "display_storage_key" not in serialized
    assert "request_fingerprint" not in serialized

    async with database.sessions() as session:
        actor_actions = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.actor_user_id == owner_id,
                    AuditEvent.action == "catalogue.logo_activated",
                )
            )
            or 0
        )
    assert actor_actions == 1


@pytest.mark.integration
async def test_logo_upload_resume_is_owner_only_exact_and_status_bounded(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Resume boundary maker")
    body = _jpeg("magenta")
    created = await _intent(owner, owner_headers, storage, _payload(target_id, body), body)
    operation_id = created["operation"]["id"]
    route = f"/api/v1/catalogue/logos/operations/{operation_id}/resume-upload"

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_catalogue_reviewer = True
    assert (await reviewer.post(route, headers=reviewer_headers)).status_code == 403

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = False
    assert (await reviewer.post(route, headers=reviewer_headers)).status_code == 403

    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest:
        assert (await guest.post(route)).status_code == 401

    # A valid Owner session without the unsafe-request proof is still rejected.
    assert (await owner.post(route)).status_code == 403
    resumed = await owner.post(route, headers=owner_headers)
    assert resumed.status_code == 200, resumed.text
    result = resumed.json()
    assert result["operation"]["id"] == operation_id
    assert result["operation"]["status"] == "awaiting_upload"
    assert result["logo"]["id"] == created["logo"]["id"]
    assert result["expected_content_sha256"] == hashlib.sha256(body).hexdigest()
    assert result["upload"] is not None
    assert result["upload"]["fields"]["key"] == created["upload"]["fields"]["key"]

    async with database.sessions.begin() as session:
        operation = await session.get(CatalogueLogoOperation, UUID(operation_id))
        assert operation is not None
        operation.status = "processing"
    invalid = await owner.post(route, headers=owner_headers)
    assert invalid.status_code == 409
    assert invalid.json()["detail"]["code"] == "CATALOGUE_LOGO_UPLOAD_RESUME_INVALID"


@pytest.mark.integration
async def test_logo_rights_trim_conditional_and_length_boundaries(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, _storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Rights boundary maker")
    body = _jpeg("navy")
    base = _payload(target_id, body)

    invalid_variants = [
        {**base, "idempotency_key": str(uuid4()), "usage_context": "   "},
        {**base, "idempotency_key": str(uuid4()), "legal_note": "\t\n"},
        {**base, "idempotency_key": str(uuid4()), "author": "   "},
        {
            **base,
            "idempotency_key": str(uuid4()),
            "rights_basis": "licensed",
            "source_url": "https://example.test/license",
            "rights_holder": "   ",
        },
        {
            **base,
            "idempotency_key": str(uuid4()),
            "rights_basis": "rights_holder_permission",
            "source_url": "https://example.test/permission",
            "rights_holder": "\t",
        },
        {
            **base,
            "idempotency_key": str(uuid4()),
            "rights_basis": "public_domain",
            "source_url": "   ",
        },
        {
            **base,
            "idempotency_key": str(uuid4()),
            "rights_basis": "statutory_exception",
            "source_url": "https://example.test/source",
            "author": "   ",
            "public_attribution": "Source credit",
        },
        {
            **base,
            "idempotency_key": str(uuid4()),
            "rights_basis": "statutory_exception",
            "source_url": "https://example.test/source",
            "author": "Known author",
            "public_attribution": "   ",
        },
        {**base, "idempotency_key": str(uuid4()), "rights_confirmed": False},
        {**base, "idempotency_key": str(uuid4()), "usage_context": "x" * 2001},
        {**base, "idempotency_key": str(uuid4()), "legal_note": "x" * 4001},
    ]
    for payload in invalid_variants:
        response = await owner.post(
            "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=payload
        )
        assert response.status_code == 422, response.text

    valid_rights_variants = {
        "own_work": {"source_url": None, "author": "OMA VERSTAS studio"},
        "generated": {"source_url": None, "author": None},
        "licensed": {
            "source_url": "https://example.test/license",
            "rights_holder": "Example Licensor",
        },
        "rights_holder_permission": {
            "source_url": "https://example.test/permission",
            "rights_holder": "Example Rightsholder",
        },
        "public_domain": {"source_url": "https://example.test/public-domain-source"},
        "statutory_exception": {
            "source_url": "https://example.test/statutory-source",
            "author": "Known author",
            "public_attribution": "Known author — source record",
        },
    }
    for rights_basis, fields in valid_rights_variants.items():
        response = await owner.post(
            "/api/v1/catalogue/logos/upload-intent",
            headers=owner_headers,
            json={
                **base,
                "idempotency_key": str(uuid4()),
                "rights_basis": rights_basis,
                "rights_holder": None,
                "author": None,
                "public_attribution": None,
                **fields,
            },
        )
        assert response.status_code == 201, response.text
        assert response.json()["logo"]["rights_basis"] == rights_basis

    accepted = {
        **base,
        "idempotency_key": str(uuid4()),
        "filename": f" {'f' * 251}.jpg ",
        "author": f" {'a' * 300} ",
        "usage_context": f" {'u' * 2000} ",
        "legal_note": f" {'l' * 4000} ",
        "public_attribution": f" {'p' * 1000} ",
    }
    response = await owner.post(
        "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=accepted
    )
    assert response.status_code == 201, response.text
    logo = response.json()["logo"]
    assert len(logo["author"]) == 300
    assert len(logo["usage_context"]) == 2000
    assert len(logo["legal_note"]) == 4000
    assert len(logo["public_attribution"]) == 1000
    assert not logo["original_filename"].startswith(" ")


@pytest.mark.integration
async def test_logo_exact_idempotency_double_submit_and_changed_command_conflict(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Idempotent maker")
    body = _jpeg("green")
    key = uuid4()
    payload = _payload(target_id, body, idempotency_key=key)

    first = await owner.post(
        "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=payload
    )
    second = await owner.post(
        "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=payload
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["operation"]["id"] == second.json()["operation"]["id"]
    assert first.json()["logo"]["id"] == second.json()["logo"]["id"]

    changed = await owner.post(
        "/api/v1/catalogue/logos/upload-intent",
        headers=owner_headers,
        json={**payload, "filename": "different.jpg"},
    )
    assert changed.status_code == 409

    created = first.json()
    assert created["upload"] is not None
    storage.objects[created["upload"]["fields"]["key"]] = body
    path = f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize"
    responses = await asyncio.gather(
        owner.post(path, headers=owner_headers),
        owner.post(path, headers=owner_headers),
    )
    assert {response.status_code for response in responses} == {200}
    status_response = await owner.get(
        f"/api/v1/catalogue/logos/operations/{created['operation']['id']}",
        headers=owner_headers,
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "succeeded"

    again = await owner.post(path, headers=owner_headers)
    assert again.status_code == 200
    assert again.json()["status"] == "succeeded"
    async with database.sessions() as session:
        activation_audits = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.actor_user_id == owner_id,
                    AuditEvent.action == "catalogue.logo_activated",
                )
            )
            or 0
        )
    assert activation_audits == 1


@pytest.mark.integration
async def test_logo_fresh_request_recovers_activated_and_preview_unavailable_once(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Fresh recovery maker")
    created, _completed = await _activate(owner, owner_headers, storage, target_id, _jpeg("teal"))
    operation_id = UUID(created["operation"]["id"])
    logo_id = UUID(created["logo"]["id"])

    async with database.sessions.begin() as session:
        operation = await session.get(CatalogueLogoOperation, operation_id)
        assert operation is not None
        operation.status = "activated"
        operation.result_code = "CATALOGUE_LOGO_ACTIVATED"
        operation.failure_code = None
        operation.retryable = True
        operation.verified_at = None
        operation.completed_at = None

    # A new HTTP request owns a new AsyncSession. Recovery must not dereference
    # rollback-expired ORM attributes or repeat the activation side effect.
    recovered = await owner.post(
        f"/api/v1/catalogue/logos/operations/{operation_id}/finalize",
        headers=owner_headers,
    )
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "succeeded"

    async with database.sessions.begin() as session:
        operation = await session.get(CatalogueLogoOperation, operation_id)
        logo = await session.get(CatalogueLogo, logo_id)
        assert operation is not None and logo is not None
        assert logo.display_storage_key is not None
        display_key = logo.display_storage_key
        operation.status = "succeeded_preview_unavailable"
        operation.result_code = "CATALOGUE_LOGO_ACTIVATED_PREVIEW_UNAVAILABLE"
        operation.failure_code = "CATALOGUE_LOGO_PREVIEW_UNAVAILABLE"
        operation.retryable = True
        operation.verified_at = None
        operation.completed_at = utcnow()
    display_body = storage.objects.pop(display_key)

    unavailable = await owner.post(
        f"/api/v1/catalogue/logos/operations/{operation_id}/retry-verification",
        headers=owner_headers,
    )
    assert unavailable.status_code == 200, unavailable.text
    assert unavailable.json()["status"] == "succeeded_preview_unavailable"

    storage.objects[display_key] = display_body
    verified = await owner.post(
        f"/api/v1/catalogue/logos/operations/{operation_id}/retry-verification",
        headers=owner_headers,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "succeeded"

    async with database.sessions() as session:
        active_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueLogo)
                .where(
                    CatalogueLogo.target_kind == "manufacturer",
                    CatalogueLogo.target_key == str(target_id),
                    CatalogueLogo.status == "active",
                )
            )
            or 0
        )
        activation_audits = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.actor_user_id == owner_id,
                    AuditEvent.action == "catalogue.logo_activated",
                    AuditEvent.resource_id == operation_id,
                )
            )
            or 0
        )
    assert active_count == 1
    assert activation_audits == 1


@pytest.mark.integration
async def test_logo_expired_lease_takeover_fences_the_old_attempt(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Lease fencing maker")
    body = _jpeg("olive")
    created = await _intent(owner, owner_headers, storage, _payload(target_id, body), body)
    operation_id = UUID(created["operation"]["id"])
    path = f"/api/v1/catalogue/logos/operations/{operation_id}/finalize"

    first_read_started = asyncio.Event()
    resume_first_read = asyncio.Event()
    original_get = storage.get
    calls = 0

    async def pause_first_get(*, key: str) -> bytes:
        nonlocal calls
        calls += 1
        if calls == 1:
            first_read_started.set()
            await resume_first_read.wait()
        return await original_get(key=key)

    monkeypatch.setattr(storage, "get", pause_first_get)
    attempt_a = asyncio.create_task(owner.post(path, headers=owner_headers))
    await asyncio.wait_for(first_read_started.wait(), timeout=5)

    async with database.sessions.begin() as session:
        operation = await session.get(CatalogueLogoOperation, operation_id)
        assert operation is not None
        operation.processing_lease_expires_at = utcnow() - timedelta(seconds=1)

    attempt_b = await owner.post(path, headers=owner_headers)
    assert attempt_b.status_code == 200, attempt_b.text
    assert attempt_b.json()["status"] == "succeeded"

    resume_first_read.set()
    result_a = await asyncio.wait_for(attempt_a, timeout=5)
    assert result_a.status_code == 200, result_a.text
    assert result_a.json()["status"] == "succeeded"
    assert result_a.json()["id"] == attempt_b.json()["id"]

    async with database.sessions() as session:
        operation = await session.get(CatalogueLogoOperation, operation_id)
        assert operation is not None
        assert operation.attempt_count == 2
        assert operation.execution_token is None
        active_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueLogo)
                .where(
                    CatalogueLogo.target_kind == "manufacturer",
                    CatalogueLogo.target_key == str(target_id),
                    CatalogueLogo.status == "active",
                )
            )
            or 0
        )
        activation_audits = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.actor_user_id == owner_id,
                    AuditEvent.action == "catalogue.logo_activated",
                    AuditEvent.resource_id == operation_id,
                )
            )
            or 0
        )
    assert active_count == 1
    assert activation_audits == 1


@pytest.mark.integration
async def test_logo_concurrent_first_and_replacement_are_serialized_and_stale_safe(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Concurrent maker")

    first_bodies = [_jpeg("red"), _jpeg("blue")]
    first_intents = [
        await _intent(owner, owner_headers, storage, _payload(target_id, body), body)
        for body in first_bodies
    ]
    first_results = await asyncio.gather(
        *(
            owner.post(
                f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize",
                headers=owner_headers,
            )
            for created in first_intents
        )
    )
    assert {response.status_code for response in first_results} == {200}
    assert sorted(response.json()["status"] for response in first_results) == [
        "stale",
        "succeeded",
    ]
    winner = next(
        created
        for created, response in zip(first_intents, first_results, strict=True)
        if response.json()["status"] == "succeeded"
    )

    replacement_bodies = [_jpeg("orange"), _jpeg("yellow")]
    replacement_intents = [
        await _intent(
            owner,
            owner_headers,
            storage,
            _payload(
                target_id,
                body,
                expected_active_logo_id=winner["logo"]["id"],
                filename=f"replacement-{index}.jpg",
            ),
            body,
        )
        for index, body in enumerate(replacement_bodies)
    ]
    replacement_results = await asyncio.gather(
        *(
            owner.post(
                f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize",
                headers=owner_headers,
            )
            for created in replacement_intents
        )
    )
    assert sorted(response.json()["status"] for response in replacement_results) == [
        "stale",
        "succeeded",
    ]
    replacement_winner = next(
        created
        for created, response in zip(replacement_intents, replacement_results, strict=True)
        if response.json()["status"] == "succeeded"
    )

    stale_disable_key = uuid4()
    stale_disable = await owner.post(
        f"/api/v1/catalogue/logos/{winner['logo']['id']}/disable",
        headers=owner_headers,
        json={
            "idempotency_key": str(stale_disable_key),
            "expected_active_logo_id": winner["logo"]["id"],
        },
    )
    assert stale_disable.status_code == 200
    assert stale_disable.json()["status"] == "stale"
    repeated_stale = await owner.post(
        f"/api/v1/catalogue/logos/{winner['logo']['id']}/disable",
        headers=owner_headers,
        json={
            "idempotency_key": str(stale_disable_key),
            "expected_active_logo_id": winner["logo"]["id"],
        },
    )
    assert repeated_stale.json()["id"] == stale_disable.json()["id"]

    disable_key = uuid4()
    disable_payload = {
        "idempotency_key": str(disable_key),
        "expected_active_logo_id": replacement_winner["logo"]["id"],
    }
    disabled = await owner.post(
        f"/api/v1/catalogue/logos/{replacement_winner['logo']['id']}/disable",
        headers=owner_headers,
        json=disable_payload,
    )
    repeated = await owner.post(
        f"/api/v1/catalogue/logos/{replacement_winner['logo']['id']}/disable",
        headers=owner_headers,
        json=disable_payload,
    )
    assert disabled.status_code == repeated.status_code == 200
    assert disabled.json()["id"] == repeated.json()["id"]
    assert disabled.json()["result_code"] == "CATALOGUE_LOGO_DISABLED"

    async with database.sessions() as session:
        active_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueLogo)
                .where(
                    CatalogueLogo.target_kind == "manufacturer",
                    CatalogueLogo.target_key == str(target_id),
                    CatalogueLogo.status == "active",
                )
            )
            or 0
        )
    assert active_count == 0
    assert "unrelated/sentinel" not in storage.objects


@pytest.mark.integration
async def test_logo_failure_preserves_old_active_and_preview_grant_outage_is_truthful(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Failure-safe maker")
    first, _ = await _activate(owner, owner_headers, storage, target_id, _jpeg("black"))
    unrelated_key = "catalogue-logos/unrelated/historical.webp"
    storage.objects[unrelated_key] = b"historical"

    expected = _jpeg("white")
    replacement = await _intent(
        owner,
        owner_headers,
        storage,
        _payload(
            target_id,
            expected,
            expected_active_logo_id=first["logo"]["id"],
        ),
        _jpeg("pink"),
    )
    failed = await owner.post(
        f"/api/v1/catalogue/logos/operations/{replacement['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert failed.status_code == 200
    assert failed.json()["status"] == "failed"
    assert failed.json()["failure_code"] == "CATALOGUE_LOGO_CONTENT_CHANGED"

    async with database.sessions() as session:
        old = await session.get(CatalogueLogo, UUID(first["logo"]["id"]))
        assert old is not None and old.status == "active"

    valid, operation = await _activate(
        owner,
        owner_headers,
        storage,
        target_id,
        _jpeg("silver"),
        expected_active_logo_id=first["logo"]["id"],
    )
    assert operation["status"] == "succeeded"

    async def unavailable_read_grant(*, key: str, expires_seconds: int) -> Any:
        del key, expires_seconds
        raise StorageError("controlled signing outage")

    monkeypatch.setattr(storage, "create_read_grant", unavailable_read_grant)
    detail = await owner.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target_id}", headers=owner_headers
    )
    assert detail.status_code == 200
    assert detail.json()["active"]["id"] == valid["logo"]["id"]
    assert detail.json()["active"]["preview_state"] == "temporarily_unavailable"
    status_read = await owner.get(
        f"/api/v1/catalogue/logos/operations/{valid['operation']['id']}",
        headers=owner_headers,
    )
    assert status_read.status_code == 200
    assert status_read.json()["status"] == "succeeded"
    assert unrelated_key in storage.objects


@pytest.mark.integration
async def test_logo_precommit_failures_preserve_old_and_reconcile_only_operation_keys(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Precommit failure maker")
    active, _ = await _activate(owner, owner_headers, storage, target_id, _jpeg("black"))
    active_id = active["logo"]["id"]
    unrelated_key = "catalogue-logos/unrelated/historical.webp"
    storage.objects[unrelated_key] = b"historical"

    malformed = b"not-an-image"
    malformed_intent = await _intent(
        owner,
        owner_headers,
        storage,
        _payload(target_id, malformed, expected_active_logo_id=active_id),
        malformed,
    )
    malformed_result = await owner.post(
        f"/api/v1/catalogue/logos/operations/{malformed_intent['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert malformed_result.status_code == 200
    assert malformed_result.json()["status"] == "failed"
    assert malformed_result.json()["retryable"] is False

    storage_body = _jpeg("silver")
    storage_intent = await _intent(
        owner,
        owner_headers,
        storage,
        _payload(target_id, storage_body, expected_active_logo_id=active_id),
        storage_body,
    )
    original_put = storage.put

    async def fail_display_put(*, key: str, body: bytes, content_type: str) -> None:
        if key.endswith("/display.webp"):
            raise StorageError("controlled display write failure")
        await original_put(key=key, body=body, content_type=content_type)

    monkeypatch.setattr(storage, "put", fail_display_put)
    storage_result = await owner.post(
        f"/api/v1/catalogue/logos/operations/{storage_intent['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert storage_result.status_code == 200
    assert storage_result.json()["status"] == "failed"
    assert storage_result.json()["failure_code"] == "MEDIA_STORAGE_UNAVAILABLE"
    assert storage_result.json()["retryable"] is True
    storage_prefix = f"catalogue-logos/operations/{storage_intent['operation']['id']}/"
    assert not any(key.startswith(storage_prefix) for key in storage.objects)
    monkeypatch.setattr(storage, "put", original_put)

    transaction_body = _jpeg("white")
    transaction_intent = await _intent(
        owner,
        owner_headers,
        storage,
        _payload(target_id, transaction_body, expected_active_logo_id=active_id),
        transaction_body,
    )
    original_active_logo = catalogue_logos_api._active_logo

    async def fail_activation_transaction(*_args: Any, **_kwargs: Any) -> Any:
        raise SQLAlchemyError("controlled activation transaction failure")

    monkeypatch.setattr(catalogue_logos_api, "_active_logo", fail_activation_transaction)
    transaction_result = await owner.post(
        f"/api/v1/catalogue/logos/operations/{transaction_intent['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert transaction_result.status_code == 200
    assert transaction_result.json()["status"] == "failed"
    assert (
        transaction_result.json()["failure_code"] == "CATALOGUE_LOGO_ACTIVATION_TRANSACTION_FAILED"
    )
    assert transaction_result.json()["retryable"] is True
    transaction_prefix = f"catalogue-logos/operations/{transaction_intent['operation']['id']}/"
    assert not any(key.startswith(transaction_prefix) for key in storage.objects)
    monkeypatch.setattr(catalogue_logos_api, "_active_logo", original_active_logo)

    async with database.sessions() as session:
        old = await session.get(CatalogueLogo, UUID(active_id))
        assert old is not None and old.status == "active"
        operations = list(
            await session.scalars(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.id.in_(
                        [
                            UUID(storage_intent["operation"]["id"]),
                            UUID(transaction_intent["operation"]["id"]),
                        ]
                    )
                )
            )
        )
    assert all(operation.original_storage_key is None for operation in operations)
    assert all(operation.display_storage_key is None for operation in operations)
    assert unrelated_key in storage.objects


@pytest.mark.integration
async def test_logo_target_cursor_uses_the_same_effective_label_as_the_response(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, _storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )

    expected: dict[tuple[str, str], set[str]] = {}
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer_rows: list[CatalogueManufacturer] = []
        for name, en, ru in (
            ("Alpha cursor-en", None, "Zulu"),
            ("Beta cursor-en", "Beta", None),
            ("Gamma cursor-en", "Duplicate", "Гамма"),
            ("Delta cursor-en", "Duplicate", "Дельта"),
        ):
            row = await mutation.resolve_or_create_manufacturer(name)
            row.editorial_state = "published"
            row.display_name_en = en
            row.display_name_ru = ru
            manufacturer_rows.append(row)
        expected[("manufacturer", "cursor-en")] = {str(row.id) for row in manufacturer_rows}

        ru_rows: list[CatalogueManufacturer] = []
        for name, ru in (
            ("One cursor-ru", "Ёж"),
            ("Two cursor-ru", "Якорь"),
            ("Three cursor-ru", "Ёж"),
        ):
            row = await mutation.resolve_or_create_manufacturer(name)
            row.editorial_state = "published"
            row.display_name_en = None
            row.display_name_ru = ru
            ru_rows.append(row)
        expected[("manufacturer", "cursor-ru")] = {str(row.id) for row in ru_rows}

        parent = await mutation.resolve_or_create_manufacturer("Cursor series parent")
        parent.editorial_state = "published"
        series_rows: list[CatalogueSeries] = []
        for name, en, ru in (
            ("Alpha cursor-series", None, "Zulu"),
            ("Beta cursor-series", "Beta", "Бета"),
            ("Gamma cursor-series", "Duplicate", "Ёж"),
            ("Delta cursor-series", "Duplicate", "Ёж"),
        ):
            row = await mutation.resolve_or_create_series(parent.id, name)
            row.editorial_state = "published"
            row.display_name_en = en
            row.display_name_ru = ru
            series_rows.append(row)
        expected[("series", "cursor-series")] = {str(row.id) for row in series_rows}

    async def read_every_page(kind: str, query: str, language: str) -> list[dict[str, Any]]:
        cursor: str | None = None
        seen_cursors: set[str] = set()
        items: list[dict[str, Any]] = []
        for _ in range(20):
            params = {"q": query, "target_kind": kind, "limit": 1}
            if cursor:
                params["cursor"] = cursor
            response = await owner.get(
                "/api/v1/catalogue/logos/targets",
                headers={**owner_headers, "X-OMA-Locale": language},
                params=params,
            )
            assert response.status_code == 200, response.text
            page = response.json()
            items.extend(page["items"])
            cursor = page["next_cursor"]
            if cursor is None:
                return items
            assert cursor not in seen_cursors
            seen_cursors.add(cursor)
        pytest.fail("target pagination did not terminate")

    en_manufacturers = await read_every_page("manufacturer", "cursor-en", "en")
    ru_manufacturers = await read_every_page("manufacturer", "cursor-ru", "ru")
    en_series = await read_every_page("series", "cursor-series", "en")

    for kind, query, items in (
        ("manufacturer", "cursor-en", en_manufacturers),
        ("manufacturer", "cursor-ru", ru_manufacturers),
        ("series", "cursor-series", en_series),
    ):
        keys = [item["key"] for item in items]
        assert set(keys) == expected[(kind, query)]
        assert len(keys) == len(set(keys))

    assert [item["label"] for item in en_manufacturers[:2]] == [
        "Alpha cursor-en",
        "Beta",
    ]
    assert sorted(item["label"] for item in ru_manufacturers) == ["Ёж", "Ёж", "Якорь"]
    assert all(item["parent_label"] == "Cursor series parent" for item in en_series)


@pytest.mark.integration
async def test_logo_target_and_history_reads_are_bounded_stable_and_cursor_scoped(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, _storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target_id = await _manufacturer(database, "Same label")
    now = utcnow()
    operation_count = 0
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        for index in range(35):
            manufacturer = await mutation.resolve_or_create_manufacturer(
                f"Bounded maker {index:02d}"
            )
            manufacturer.editorial_state = "published"
            series = await mutation.resolve_or_create_series(manufacturer.id, "Same label")
            series.editorial_state = "published"
        for index in range(13):
            logo = CatalogueLogo(
                id=uuid4(),
                target_kind="manufacturer",
                target_key=str(target_id),
                status="disabled",
                original_filename=f"history-{index:02d}.png",
                declared_media_type="image/png",
                quarantine_storage_key=f"catalogue-logos/quarantine/history-{uuid4()}",
                rights_basis="generated",
                usage_context="Synthetic bounded-history context.",
                legal_note="Synthetic isolated integration evidence.",
                uploaded_by_user_id=owner_id,
                disabled_at=now - timedelta(minutes=index),
                created_at=now - timedelta(minutes=index),
                updated_at=now - timedelta(minutes=index),
            )
            session.add(logo)
            for attempt in range(7):
                created_at = logo.created_at + timedelta(seconds=attempt)
                session.add(
                    CatalogueLogoOperation(
                        id=uuid4(),
                        owner_user_id=owner_id,
                        idempotency_key=uuid4(),
                        operation_kind="activate",
                        request_fingerprint=hashlib.sha256(
                            f"history-{index}-{attempt}".encode()
                        ).digest(),
                        target_kind="manufacturer",
                        target_key=str(target_id),
                        logo_id=logo.id,
                        expected_active_logo_id=None,
                        expected_content_sha256=hashlib.sha256(
                            f"content-{index}-{attempt}".encode()
                        ).digest(),
                        status="succeeded",
                        result_code=f"LATEST-{index}-{attempt}",
                        retryable=False,
                        completed_at=created_at,
                        created_at=created_at,
                        updated_at=created_at,
                    )
                )
                operation_count += 1

    statements: list[str] = []

    def record_query(_connection: object, _cursor: object, statement: str, *_args: object) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", record_query)
    try:
        first = await owner.get(
            "/api/v1/catalogue/logos/targets",
            headers=owner_headers,
            params={"q": "same label", "limit": 5},
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", record_query)
    assert first.status_code == 200, first.text
    assert len(first.json()["items"]) == 5
    assert first.json()["next_cursor"] is not None
    # Public navigation groups are loaded in one batch alongside auth, makers and series.
    navigation_group_queries = sum(
        "FROM catalogue_presentation_groups" in statement for statement in statements
    )
    assert navigation_group_queries == 1
    assert len(statements) - navigation_group_queries <= 3
    assert all(item["parent_label"] for item in first.json()["items"] if item["kind"] == "series")

    second = await owner.get(
        "/api/v1/catalogue/logos/targets",
        headers=owner_headers,
        params={
            "q": "same label",
            "limit": 5,
            "cursor": first.json()["next_cursor"],
        },
    )
    assert second.status_code == 200
    assert not (
        {item["key"] for item in first.json()["items"]}
        & {item["key"] for item in second.json()["items"]}
    )
    series_only = await owner.get(
        "/api/v1/catalogue/logos/targets",
        headers=owner_headers,
        params={"q": "same label", "target_kind": "series", "limit": 5},
    )
    assert series_only.status_code == 200
    assert series_only.json()["items"]
    assert all(item["kind"] == "series" for item in series_only.json()["items"])
    assert all(item["parent_label"] for item in series_only.json()["items"])

    manufacturer_only = await owner.get(
        "/api/v1/catalogue/logos/targets",
        headers=owner_headers,
        params={"q": "same label", "target_kind": "manufacturer", "limit": 5},
    )
    assert manufacturer_only.status_code == 200
    assert manufacturer_only.json()["items"] == [
        {
            "kind": "manufacturer",
            "key": str(target_id),
            "label": "Same label",
            "parent_label": None,
            "editorial_state": "published",
        }
    ]

    group_only = await owner.get(
        "/api/v1/catalogue/logos/targets",
        headers=owner_headers,
        params={"q": "deagostini", "target_kind": "manufacturer_group", "limit": 5},
    )
    assert group_only.status_code == 200
    assert group_only.json()["items"] == [
        {
            "kind": "manufacturer_group",
            "key": "deagostini",
            "label": "DeAgostini",
            "parent_label": None,
            "editorial_state": None,
        }
    ]
    group_detail = await owner.get(
        "/api/v1/catalogue/logos/targets/manufacturer_group/deagostini",
        headers=owner_headers,
    )
    assert group_detail.status_code == 200
    assert group_detail.json()["target"]["key"] == "deagostini"
    assert group_detail.json()["active"] is None

    mismatched = await owner.get(
        "/api/v1/catalogue/logos/targets",
        headers=owner_headers,
        params={
            "q": "different",
            "limit": 5,
            "cursor": first.json()["next_cursor"],
        },
    )
    assert mismatched.status_code == 422

    history_query_count = 0

    def count_history_query(*_args: object, **_kwargs: object) -> None:
        nonlocal history_query_count
        history_query_count += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_history_query)
    try:
        history = await owner.get(
            f"/api/v1/catalogue/logos/targets/manufacturer/{target_id}",
            headers=owner_headers,
            params={"history_limit": 5},
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_history_query)
    assert history.status_code == 200, history.text
    assert len(history.json()["history"]) == 5
    assert history.json()["history_next_cursor"] is not None
    assert history_query_count <= 6
    assert all(
        item["result_code"] is not None and item["result_code"].startswith("LATEST-")
        for item in history.json()["history"]
    )
    older = await owner.get(
        f"/api/v1/catalogue/logos/targets/manufacturer/{target_id}",
        headers=owner_headers,
        params={
            "history_limit": 5,
            "history_cursor": history.json()["history_next_cursor"],
        },
    )
    assert older.status_code == 200
    assert not (
        {item["id"] for item in history.json()["history"]}
        & {item["id"] for item in older.json()["history"]}
    )

    async with database.sessions() as session:
        operations = int(
            await session.scalar(select(func.count()).select_from(CatalogueLogoOperation)) or 0
        )
    assert operations == operation_count
