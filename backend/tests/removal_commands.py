"""Exact CollectionItem removal command builders for integration tests."""

from collections.abc import Mapping
from typing import Any, Literal
from uuid import UUID, uuid4

from httpx import AsyncClient, Response

RemovalPurpose = Literal["mistaken_entry", "terminal_archive"]


def removal_payload(
    item: Mapping[str, Any],
    *,
    purpose: RemovalPurpose,
    generation_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "confirmed": True,
        "purpose": purpose,
        "deletion_generation_id": str(generation_id or uuid4()),
        "expected_previous_deletion_generation_id": item.get("deletion_generation_id"),
        "expected_item_updated_at": item["updated_at"],
    }


def restore_payload(item: Mapping[str, Any]) -> dict[str, object]:
    return {
        "confirmed": True,
        "deletion_generation_id": item.get("deletion_generation_id"),
        "expected_deleted_at": item["deleted_at"],
    }


async def remove_item(
    client: AsyncClient,
    headers: Mapping[str, str],
    item_id: UUID | str,
    *,
    purpose: RemovalPurpose,
) -> tuple[Response, dict[str, object]]:
    snapshot = await client.get(f"/api/v1/items/{item_id}")
    assert snapshot.status_code == 200
    payload = removal_payload(snapshot.json(), purpose=purpose)
    response = await client.post(
        f"/api/v1/items/{item_id}/soft-delete",
        headers=headers,
        json=payload,
    )
    return response, payload
