"""Transactional retries for deliberate, repeatable creation of items, groups and photos."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4

from fastapi import status
from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.auth import auth_error
from scale_model_collection.models import CreateRequestReceipt


@dataclass(frozen=True)
class Creation:
    resource_id: UUID
    replay: bool = False


async def claim_creation(
    session: AsyncSession,
    *,
    actor_user_id: UUID,
    operation: Literal["collection_item", "presentation_group", "collection_media"],
    client_request_id: UUID | None,
    payload: BaseModel,
    parent_id: UUID | None = None,
) -> Creation:
    """Reserve the ID in the same transaction as creation, audit and associated records."""
    resource_id = uuid4()
    if client_request_id is None:
        return Creation(resource_id)

    # Store only a fingerprint of the validated fields. Include the target collection
    # or item because the same POST body on a different parent is a different command.
    fingerprint = sha256(client_request_id.bytes)
    if parent_id is not None:
        fingerprint.update(parent_id.bytes)
    fingerprint.update(payload.model_dump_json(exclude_defaults=True).encode())
    key = {
        "actor_user_id": actor_user_id,
        "operation": operation,
        "client_request_id": client_request_id,
    }
    # PostgreSQL waits for a concurrent creator to finish. If it rolls back we
    # claim the key ourselves, otherwise the next statement sees its committed receipt.
    claimed = await session.scalar(
        insert(CreateRequestReceipt)
        .values(**key, resource_id=resource_id, request_fingerprint=fingerprint.digest())
        .on_conflict_do_nothing()
        .returning(CreateRequestReceipt.resource_id)
    )
    if claimed is not None:
        return Creation(resource_id)

    receipt = await session.get(CreateRequestReceipt, key)
    if receipt is None or receipt.request_fingerprint != fingerprint.digest():
        raise auth_error("CREATE_REQUEST_CONFLICT", status.HTTP_409_CONFLICT)
    return Creation(receipt.resource_id, replay=True)
