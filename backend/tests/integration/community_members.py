"""Authenticated readers opt into public identity via the real owner endpoint."""

from uuid import uuid4

from httpx import AsyncClient
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database


async def publish_profile(client: AsyncClient, headers: dict[str, str]) -> None:
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": f"member-{uuid4().hex[:12]}",
            "display_name": "Member",
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert created.status_code == 201, created.text


async def sign_in_member(
    client: AsyncClient, database: Database, settings: Settings, *, email: str, locale: str = "en"
) -> dict[str, str]:
    headers = await _register_verify_login(client, database, settings, email=email, locale=locale)
    profile = await client.get("/api/v1/public-profile")
    if profile.status_code == 404:
        await publish_profile(client, headers)
    else:
        assert profile.status_code == 200 and profile.json()["status"] == "active"
    return headers
