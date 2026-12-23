"""Site administrator edits to persisted Catalogue presentation-group membership."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Table, bindparam, delete, func, select, update
from sqlalchemy.sql.selectable import Subquery

from scale_model_collection.api.owner_admin_auth import SiteAdminAuth, SiteAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_content_revisions import publish_scope_revision
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.models import (
    CatalogueItem,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
)

router = APIRouter(
    prefix="/api/v1/catalogue/authoring/presentation-groups", tags=["catalogue-authoring"]
)


class GroupResponse(BaseModel):
    key: str
    display_name_en: str
    display_name_ru: str
    lock_version: int
    item_count: int
    member_position: int | None


class GroupMemberResponse(BaseModel):
    id: UUID
    name: str
    editorial_state: str
    position: int


class GroupMembersPage(BaseModel):
    group: GroupResponse
    items: list[GroupMemberResponse]
    page: int
    page_size: int
    total: int


class GroupMemberPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_lock_version: int = Field(ge=1)
    position: int | None = Field(default=None, ge=1)


def _response(
    group: CataloguePresentationGroup, count: int, position: int | None = None
) -> GroupResponse:
    return GroupResponse(
        key=group.key,
        display_name_en=group.display_name_en,
        display_name_ru=group.display_name_ru,
        lock_version=group.lock_version,
        item_count=count,
        member_position=position,
    )


def _editable_members() -> Subquery:
    return (
        select(
            CataloguePresentationGroupItem.presentation_group_id,
            CataloguePresentationGroupItem.catalogue_item_id,
            func.row_number()
            .over(
                partition_by=CataloguePresentationGroupItem.presentation_group_id,
                order_by=CataloguePresentationGroupItem.ordinal,
            )
            .label("position"),
        )
        .join(CatalogueItem)
        .where(CatalogueItem.merged_into_id.is_(None), CatalogueItem.editorial_state != "deleted")
        .subquery()
    )


async def _group(session: DBSession, key: str, *, read: bool = False) -> CataloguePresentationGroup:
    group = await session.scalar(
        select(CataloguePresentationGroup)
        .where(CataloguePresentationGroup.key == key)
        .with_for_update(read=read)
    )
    if (
        group is None
        or group.editorial_state == "archived"
        or group.navigation_kind != "item_cohort"
    ):
        raise auth_error("CATALOGUE_GROUP_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return group


async def _editable_item(session: DBSession, item_id: UUID) -> CatalogueItem:
    # FOR NO KEY UPDATE still serializes edits and lets a concurrent scope
    # revision reference this unchanged primary key through its FK.
    item = await session.get(CatalogueItem, item_id, with_for_update={"key_share": True})
    if item is None or item.merged_into_id is not None or item.editorial_state == "deleted":
        raise auth_error("CATALOGUE_GROUP_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return item


@router.get("", response_model=list[GroupResponse])
async def list_groups(
    _auth: SiteAdminAuth, session: DBSession, item_id: UUID | None = None
) -> list[GroupResponse]:
    members = _editable_members()
    counted = (
        select(
            members.c.presentation_group_id,
            func.count().label("item_count"),
            func.max(members.c.position)
            .filter(members.c.catalogue_item_id == item_id)
            .label("member_position"),
        )
        .group_by(members.c.presentation_group_id)
        .subquery()
    )
    rows = await session.execute(
        select(
            CataloguePresentationGroup,
            func.coalesce(counted.c.item_count, 0),
            counted.c.member_position,
        )
        .outerjoin(counted, counted.c.presentation_group_id == CataloguePresentationGroup.id)
        .where(
            CataloguePresentationGroup.editorial_state != "archived",
            CataloguePresentationGroup.navigation_kind == "item_cohort",
        )
        .order_by(CataloguePresentationGroup.display_order, CataloguePresentationGroup.key)
    )
    return [_response(group, count, position) for group, count, position in rows]


@router.get("/{key}/items", response_model=GroupMembersPage)
async def list_group_members(
    key: str,
    request: Request,
    auth: SiteAdminAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> GroupMembersPage:
    group = await _group(session, key, read=True)
    members = _editable_members()
    predicate = members.c.presentation_group_id == group.id
    total = await session.scalar(select(func.count()).select_from(members).where(predicate)) or 0
    rows = await session.execute(
        select(CatalogueItem, members.c.position)
        .join(members, members.c.catalogue_item_id == CatalogueItem.id)
        .where(predicate)
        .order_by(members.c.position)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    locale = requested_locale(request, auth.user.preferred_locale)
    return GroupMembersPage(
        group=_response(group, total),
        items=[
            GroupMemberResponse(
                id=item.id,
                name=catalogue_item_display_name(item, locale),
                editorial_state=item.editorial_state,
                position=position,
            )
            for item, position in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


async def _store_order(
    session: DBSession,
    group_id: UUID,
    previous_ordinals: dict[UUID, int],
    reserved_ordinals: set[int],
    next_ids: list[UUID],
) -> None:
    table = cast(Table, CataloguePresentationGroupItem.__table__)
    group_matches = table.c.presentation_group_id == group_id
    dropped = previous_ordinals.keys() - set(next_ids)
    if dropped:
        await session.execute(
            delete(table).where(group_matches, table.c.catalogue_item_id.in_(dropped))
        )

    ordinal = 0
    changed: dict[UUID, int] = {}
    for item_id in next_ids:
        ordinal += 1
        while ordinal in reserved_ordinals:
            ordinal += 1
        if item_id not in previous_ordinals:
            session.add(
                CataloguePresentationGroupItem(
                    presentation_group_id=group_id, catalogue_item_id=item_id, ordinal=ordinal
                )
            )
        elif previous_ordinals[item_id] != ordinal:
            changed[item_id] = ordinal

    if changed:
        # Move affected rows out of the occupied ordinal range first. The
        # unique constraint is immediate, including within a multi-row update.
        offset = max(ordinal, max(previous_ordinals.values()), max(reserved_ordinals, default=0))
        await session.execute(
            update(table)
            .where(group_matches, table.c.catalogue_item_id.in_(changed))
            .values(ordinal=table.c.ordinal + offset)
        )
        connection = await session.connection()
        await connection.execute(
            update(table)
            .where(group_matches, table.c.catalogue_item_id == bindparam("changed_item_id"))
            .values(ordinal=bindparam("changed_ordinal")),
            [
                {"changed_item_id": item_id, "changed_ordinal": new_ordinal}
                for item_id, new_ordinal in changed.items()
            ],
        )
    await session.flush()


async def change_group_member(
    session: DBSession,
    *,
    key: str,
    item: CatalogueItem,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    expected_version: int | None = None,
    position: int | None = None,
    remove: bool = False,
) -> GroupResponse:
    """Apply one exact membership change inside the caller's item-first transaction."""

    group = await _group(session, key)
    rows = (
        await session.execute(
            select(
                CatalogueItem.id,
                CatalogueItem.editorial_state,
                CatalogueItem.merged_into_id,
                CataloguePresentationGroupItem.ordinal,
            )
            .select_from(CataloguePresentationGroupItem)
            .join(CatalogueItem)
            .where(CataloguePresentationGroupItem.presentation_group_id == group.id)
            .order_by(CataloguePresentationGroupItem.ordinal)
        )
    ).all()
    previous = {
        member_id: ordinal
        for member_id, state, merged_into_id, ordinal in rows
        if state != "deleted" and merged_into_id is None
    }
    previous_ids = list(previous)
    previous_position = previous_ids.index(item.id) + 1 if item.id in previous else None
    already_applied = (
        previous_position is None
        if remove
        else previous_position is not None and (position is None or position == previous_position)
    )
    if already_applied:
        return _response(group, len(previous), previous_position)
    if expected_version is not None and expected_version != group.lock_version:
        raise auth_error(
            "CATALOGUE_GROUP_VERSION_STALE",
            status.HTTP_409_CONFLICT,
            current_lock_version=group.lock_version,
        )

    next_ids = [member_id for member_id in previous_ids if member_id != item.id]
    next_position = None
    if not remove:
        next_position = position if position is not None else len(next_ids) + 1
        if next_position > len(next_ids) + 1:
            raise auth_error(
                "CATALOGUE_GROUP_POSITION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        next_ids.insert(next_position - 1, item.id)
    await _store_order(
        session,
        group.id,
        previous,
        {ordinal for member_id, _, _, ordinal in rows if member_id not in previous},
        next_ids,
    )
    group.lock_version += 1
    published_ids = {member_id for member_id, state, _, _ in rows if state == "published"}
    if item.editorial_state == "published":
        published_ids.add(item.id)
    if group.editorial_state == "published" and [
        member_id for member_id in previous_ids if member_id in published_ids
    ] != [member_id for member_id in next_ids if member_id in published_ids]:
        await publish_scope_revision(session, "presentation_group", group.key, auth.user.id)

    audit(
        session,
        action="catalogue.authoring.group_membership_changed",
        actor_user_id=auth.user.id,
        target_user_id=None,
        resource_type="CataloguePresentationGroup",
        resource_id=group.id,
        request_id=getattr(request.state, "request_id", None),
        metadata={
            "catalogue_item_id": str(item.id),
            "previous_position": previous_position,
            "position": next_position,
            "lock_version": group.lock_version,
        },
    )
    return _response(group, len(next_ids), next_position)


@router.put("/{key}/items/{item_id}", response_model=GroupResponse)
async def place_group_member(
    key: str,
    item_id: UUID,
    payload: GroupMemberPlacement,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> GroupResponse:
    async with session.begin():
        return await change_group_member(
            session,
            key=key,
            item=await _editable_item(session, item_id),
            request=request,
            auth=auth,
            expected_version=payload.expected_lock_version,
            position=payload.position,
        )


@router.delete("/{key}/items/{item_id}", response_model=GroupResponse)
async def remove_group_member(
    key: str,
    item_id: UUID,
    expected_lock_version: Annotated[int, Query(ge=1)],
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> GroupResponse:
    async with session.begin():
        return await change_group_member(
            session,
            key=key,
            item=await _editable_item(session, item_id),
            request=request,
            auth=auth,
            expected_version=expected_lock_version,
            remove=True,
        )
