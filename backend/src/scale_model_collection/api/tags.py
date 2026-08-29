"""Private owner-scoped personal Tag commands and Item assignments."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from scale_model_collection.api.collections import _owned_item
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, auth_error
from scale_model_collection.models import CollectionItemTag, Tag
from scale_model_collection.tag_domain import (
    TAG_ASSIGNMENT_MAX_COUNT,
    normalize_tag_name,
)

router = APIRouter(prefix="/api/v1", tags=["tags"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TagWrite(StrictRequest):
    name: str = Field(min_length=1, max_length=400)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return normalize_tag_name(value)[0]


class ItemTagSetWrite(StrictRequest):
    tag_ids: list[UUID] = Field(max_length=TAG_ASSIGNMENT_MAX_COUNT)

    @field_validator("tag_ids")
    @classmethod
    def reject_duplicates(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("tag_ids must be unique")
        return value


class TagSummary(BaseModel):
    id: UUID
    name: str


class TagResponse(TagSummary):
    created_at: datetime
    updated_at: datetime
    usage_count: int


def _tag_summary(row: Tag) -> TagSummary:
    return TagSummary(id=row.id, name=row.name)


def _tag_response(row: Tag, usage_count: int = 0) -> TagResponse:
    return TagResponse(
        id=row.id,
        name=row.name,
        created_at=row.created_at,
        updated_at=row.updated_at,
        usage_count=usage_count,
    )


def _tag_integrity_error(error: IntegrityError) -> HTTPException:
    constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", "")
    code = (
        "TAG_NAME_CONFLICT"
        if constraint == "uq_tags_owner_normalized_name"
        else "RESOURCE_CONFLICT"
    )
    return auth_error(code, status.HTTP_409_CONFLICT)


async def _owned_tag(
    session: DBSession,
    owner_user_id: UUID,
    tag_id: UUID,
    *,
    lock: bool = False,
) -> Tag:
    statement = select(Tag).where(Tag.id == tag_id, Tag.owner_user_id == owner_user_id)
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


@router.get("/tags", response_model=list[TagResponse])
async def list_tags(auth: CurrentAuth, session: DBSession) -> list[TagResponse]:
    rows = (
        await session.execute(
            select(Tag, func.count(CollectionItemTag.tag_id))
            .outerjoin(
                CollectionItemTag,
                (CollectionItemTag.tag_id == Tag.id)
                & (CollectionItemTag.owner_user_id == auth.user.id),
            )
            .where(Tag.owner_user_id == auth.user.id)
            .group_by(Tag.id)
            .order_by(Tag.normalized_name, Tag.id)
        )
    ).all()
    return [_tag_response(tag, int(usage_count)) for tag, usage_count in rows]


@router.post("/tags", status_code=status.HTTP_201_CREATED, response_model=TagResponse)
async def create_tag(payload: TagWrite, auth: UnsafeAuth, session: DBSession) -> TagResponse:
    display_name, normalized_name = normalize_tag_name(payload.name)
    try:
        async with session.begin():
            row = Tag(
                owner_user_id=auth.user.id,
                name=display_name,
                normalized_name=normalized_name,
            )
            session.add(row)
            await session.flush()
    except IntegrityError as exc:
        raise _tag_integrity_error(exc) from exc
    return _tag_response(row)


@router.patch("/tags/{tag_id}", response_model=TagResponse)
async def rename_tag(
    tag_id: UUID,
    payload: TagWrite,
    auth: UnsafeAuth,
    session: DBSession,
) -> TagResponse:
    display_name, normalized_name = normalize_tag_name(payload.name)
    try:
        async with session.begin():
            row = await _owned_tag(session, auth.user.id, tag_id, lock=True)
            row.name = display_name
            row.normalized_name = normalized_name
            await session.flush()
            usage_count = int(
                (
                    await session.scalar(
                        select(func.count())
                        .select_from(CollectionItemTag)
                        .where(
                            CollectionItemTag.owner_user_id == auth.user.id,
                            CollectionItemTag.tag_id == row.id,
                        )
                    )
                )
                or 0
            )
    except IntegrityError as exc:
        raise _tag_integrity_error(exc) from exc
    return _tag_response(row, usage_count)


@router.delete("/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag(tag_id: UUID, auth: UnsafeAuth, session: DBSession) -> None:
    async with session.begin():
        row = await _owned_tag(session, auth.user.id, tag_id, lock=True)
        await session.delete(row)


@router.get("/items/{item_id}/tags", response_model=list[TagSummary])
async def list_item_tags(item_id: UUID, auth: CurrentAuth, session: DBSession) -> list[TagSummary]:
    await _owned_item(session, auth.user.id, item_id)
    rows = (
        await session.execute(
            select(Tag)
            .join(
                CollectionItemTag,
                (CollectionItemTag.tag_id == Tag.id)
                & (CollectionItemTag.owner_user_id == auth.user.id),
            )
            .where(
                Tag.owner_user_id == auth.user.id,
                CollectionItemTag.collection_item_id == item_id,
            )
            .order_by(Tag.normalized_name, Tag.id)
        )
    ).scalars()
    return [_tag_summary(row) for row in rows]


@router.put("/items/{item_id}/tags", response_model=list[TagSummary])
async def replace_item_tags(
    item_id: UUID,
    payload: ItemTagSetWrite,
    auth: UnsafeAuth,
    session: DBSession,
) -> list[TagSummary]:
    requested_ids = set(payload.tag_ids)
    requested_tags: list[Tag] = []
    try:
        async with session.begin():
            await _owned_item(session, auth.user.id, item_id, lock=True)
            requested_tags = list(
                (
                    await session.execute(
                        select(Tag)
                        .where(
                            Tag.owner_user_id == auth.user.id,
                            Tag.id.in_(requested_ids),
                        )
                        .with_for_update()
                    )
                ).scalars()
            )
            if len(requested_tags) != len(requested_ids):
                raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            existing_ids = set(
                (
                    await session.execute(
                        select(CollectionItemTag.tag_id)
                        .where(
                            CollectionItemTag.owner_user_id == auth.user.id,
                            CollectionItemTag.collection_item_id == item_id,
                        )
                        .with_for_update()
                    )
                ).scalars()
            )
            removed_ids = existing_ids - requested_ids
            if removed_ids:
                await session.execute(
                    delete(CollectionItemTag).where(
                        CollectionItemTag.owner_user_id == auth.user.id,
                        CollectionItemTag.collection_item_id == item_id,
                        CollectionItemTag.tag_id.in_(removed_ids),
                    )
                )
            for tag_id in requested_ids - existing_ids:
                session.add(
                    CollectionItemTag(
                        owner_user_id=auth.user.id,
                        collection_item_id=item_id,
                        tag_id=tag_id,
                    )
                )
            await session.flush()
    except IntegrityError as exc:
        raise _tag_integrity_error(exc) from exc
    return [
        _tag_summary(row)
        for row in sorted(requested_tags, key=lambda row: (row.normalized_name, row.id))
    ]
