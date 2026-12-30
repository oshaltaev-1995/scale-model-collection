"""Site administrator edits to persisted Catalogue presentation-group membership."""

from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Table, bindparam, delete, func, select, true, update
from sqlalchemy.sql.selectable import Subquery

from scale_model_collection.api.owner_admin_auth import SiteAdminAuth, SiteAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_content_revisions import publish_scope_revision
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.create_receipts import claim_creation
from scale_model_collection.models import (
    CatalogueContentRevision,
    CatalogueItem,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
)
from scale_model_collection.security import utcnow

router = APIRouter(
    prefix="/api/v1/catalogue/authoring/presentation-groups", tags=["catalogue-authoring"]
)


class GroupResponse(BaseModel):
    key: str
    display_name_en: str
    display_name_ru: str
    description_en: str | None
    description_ru: str | None
    lock_version: int
    item_count: int
    member_position: int | None
    editorial_state: str


class GroupLifecycle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["archive", "restore", "delete"]
    expected_lock_version: int = Field(ge=1)


class GroupDetails(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name_en: str = Field(min_length=1, max_length=200)
    display_name_ru: str = Field(min_length=1, max_length=200)
    description_en: str | None = Field(default=None, max_length=4000)
    description_ru: str | None = Field(default=None, max_length=4000)


class GroupCreate(GroupDetails):
    client_request_id: UUID | None = Field(default=None, exclude=True)


class GroupUpdate(GroupDetails):
    expected_lock_version: int = Field(ge=1)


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
        editorial_state=group.editorial_state,
        display_name_en=group.display_name_en,
        display_name_ru=group.display_name_ru,
        description_en=group.description_en,
        description_ru=group.description_ru,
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


async def _group(
    session: DBSession, key: str, *, read: bool = False, include_archived: bool = False
) -> CataloguePresentationGroup:
    group = await session.scalar(
        select(CataloguePresentationGroup)
        .where(CataloguePresentationGroup.key == key)
        .with_for_update(read=read)
    )
    if (
        group is None
        or (not include_archived and group.editorial_state == "archived")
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


def _record_change(
    session: DBSession,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    group: CataloguePresentationGroup,
    action: str,
) -> None:
    audit(
        session,
        action=action,
        actor_user_id=auth.user.id,
        target_user_id=None,
        resource_type="CataloguePresentationGroup",
        resource_id=group.id,
        request_id=getattr(request.state, "request_id", None),
        metadata={"lock_version": group.lock_version},
    )


async def _current_response(session: DBSession, group: CataloguePresentationGroup) -> GroupResponse:
    members = _editable_members()
    count = await session.scalar(
        select(func.count()).select_from(members).where(members.c.presentation_group_id == group.id)
    )
    return _response(group, count or 0)


@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(
    payload: GroupCreate,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> GroupResponse:
    async with session.begin():
        creation = await claim_creation(
            session,
            actor_user_id=auth.user.id,
            operation="presentation_group",
            client_request_id=payload.client_request_id,
            payload=payload,
        )
        if creation.replay:
            existing = await session.get(
                CataloguePresentationGroup, creation.resource_id, with_for_update={"read": True}
            )
            if existing is None or existing.navigation_kind != "item_cohort":
                raise auth_error("CATALOGUE_GROUP_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            return await _current_response(session, existing)

        last = await session.scalar(select(func.max(CataloguePresentationGroup.display_order)))
        group = CataloguePresentationGroup(
            id=creation.resource_id,
            **payload.model_dump(),
            key=f"set-{uuid4().hex}",
            navigation_kind="item_cohort",
            display_order=(last or 0) + 1,
            editorial_state="published",
            published_at=utcnow(),
        )
        session.add(group)
        await session.flush()
        _record_change(session, request, auth, group, "catalogue.authoring.group_created")
        return _response(group, 0)


@router.put("/{key}", response_model=GroupResponse)
async def update_group(
    key: str,
    payload: GroupUpdate,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> GroupResponse:
    async with session.begin():
        group = await _group(session, key)
        if payload.expected_lock_version != group.lock_version:
            raise auth_error(
                "CATALOGUE_GROUP_VERSION_STALE",
                status.HTTP_409_CONFLICT,
                current_lock_version=group.lock_version,
            )
        group.display_name_en = payload.display_name_en
        group.display_name_ru = payload.display_name_ru
        group.description_en = payload.description_en
        group.description_ru = payload.description_ru
        group.lock_version += 1
        _record_change(session, request, auth, group, "catalogue.authoring.group_updated")
        return await _current_response(session, group)


@router.post("/{key}/lifecycle", status_code=status.HTTP_204_NO_CONTENT)
async def change_group_state(
    key: str,
    payload: GroupLifecycle,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        group = await _group(session, key, include_archived=True)
        if payload.expected_lock_version != group.lock_version:
            raise auth_error(
                "CATALOGUE_GROUP_VERSION_STALE",
                status.HTTP_409_CONFLICT,
                current_lock_version=group.lock_version,
            )
        now = utcnow()
        group.lock_version += 1
        if payload.action == "delete":
            # Only the membership links cascade. Keep historical revision snapshots.
            await session.execute(
                update(CatalogueContentRevision)
                .where(
                    CatalogueContentRevision.scope_kind == "presentation_group",
                    CatalogueContentRevision.scope_key == key,
                    CatalogueContentRevision.status == "published",
                )
                .values(status="superseded", superseded_at=now)
            )
            _record_change(session, request, auth, group, "catalogue.authoring.group_deleted")
            await session.delete(group)
            return
        if payload.action == "archive":
            if group.editorial_state == "archived":
                raise auth_error("CATALOGUE_GROUP_ALREADY_ARCHIVED", status.HTTP_409_CONFLICT)
            if group.editorial_state == "published" and not group.published_at:
                group.published_at = now
            group.editorial_state = "archived"
            group.archived_at = now
            _record_change(session, request, auth, group, "catalogue.authoring.group_archived")
        else:
            if group.editorial_state != "archived":
                raise auth_error("CATALOGUE_GROUP_NOT_ARCHIVED", status.HTTP_409_CONFLICT)
            group.editorial_state = "published" if group.published_at else "draft"
            group.archived_at = None
            if group.editorial_state == "published":
                await session.flush()
                await publish_scope_revision(session, "presentation_group", key, auth.user.id)
            _record_change(session, request, auth, group, "catalogue.authoring.group_restored")


@router.get("", response_model=list[GroupResponse])
async def list_groups(
    _auth: SiteAdminAuth,
    session: DBSession,
    item_id: UUID | None = None,
    include_archived: bool = False,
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
            true()
            if include_archived
            else CataloguePresentationGroup.editorial_state != "archived",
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
    group = await _group(session, key, read=True, include_archived=True)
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
