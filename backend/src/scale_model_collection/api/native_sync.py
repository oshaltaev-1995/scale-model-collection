"""Owner-only, explicit synchronisation of the default website collection.

Each device submits an intentional edit to one physical copy. A complete snapshot
is read from a single PostgreSQL snapshot. Omissions never mean deletion, and
only an explicit tombstone can send a model to the normal recovery window.
"""

import hashlib
from collections import defaultdict
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StrictBool, model_validator
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.collections import (
    CopyHistory,
    ItemCreate,
    ItemResponse,
    ItemUpdate,
    StrictRequest,
    _acquisition_response,
    _apply_item_fields,
    _departure,
    _insert_item,
    _item_response,
    _owned_collection,
    _owned_item,
    _packaging_current_key,
    _place_on_shelf,
    _request_id,
    _write_history,
)
from scale_model_collection.api.history import (
    SoftDeleteCommand,
    _delete_locked_item,
    _restore_locked_item,
)
from scale_model_collection.api.media import Storage, _settings
from scale_model_collection.api.sync_media import PhotoReference, apply_gallery, locked_default
from scale_model_collection.api.sync_media import router as photos_router
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_matching import clear_catalogue_match_dismissal
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.catalogue_presentation_groups import saratov_copy_ids
from scale_model_collection.catalogue_selection import InvalidChoice, resolve_choice
from scale_model_collection.create_receipts import claim_creation
from scale_model_collection.media_frame import PhotoFrame
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    CollectionItem,
    Disposition,
    LifecycleStatus,
    Media,
    MediaReplacement,
    MediaStatus,
    PackagingRecord,
)
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/sync", tags=["sync"])
router.include_router(photos_router)


class Photo(BaseModel):
    id: UUID
    filename: str
    media_type: str
    byte_size: int
    sort_order: int
    is_primary: bool
    sha256: str | None
    frame: PhotoFrame | None


class SyncItem(ItemResponse):
    created_at: datetime
    revision: str
    written_revision: str | None = Field(default=None, exclude_if=lambda value: value is None)
    media: list[Photo]
    media_pending: bool


class Snapshot(BaseModel):
    owner_id: UUID
    collection_id: UUID
    items: list[SyncItem]


class Mutation(StrictRequest):
    collection_id: UUID
    client_request_id: UUID
    id: UUID | None = None
    revision: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    deleted: StrictBool
    allow_relink: StrictBool = False
    item: ItemCreate | None = None
    media: list[PhotoReference] | None = Field(default=None, max_length=5)

    @model_validator(mode="after")
    def check_target(self) -> Mutation:
        if (self.id is None) != (self.revision is None):
            raise ValueError("updates require a base revision")
        if self.item is None and (not self.deleted or self.id is None or self.media is not None):
            raise ValueError("missing item")
        if self.item and self.item.client_request_id:
            raise ValueError("the outer request owns the receipt")
        return self


class SyncIntent(BaseModel):
    # Preserve the difference between clearing a field and omitting it.
    mutation_sha256: str


async def _photos(
    session: AsyncSession, owner: UUID, ids: list[UUID]
) -> tuple[dict[UUID, list[Photo]], set[UUID]]:
    photos: dict[UUID, list[Photo]] = defaultdict(list)
    pending = set(
        await session.scalars(
            select(MediaReplacement.collection_item_id).where(
                MediaReplacement.owner_user_id == owner,
                MediaReplacement.collection_item_id.in_(ids),
                MediaReplacement.processing_status != MediaStatus.FAILED,
            )
        )
    )
    # An existing original is immutable. A web replacement gets a new id.
    # Older uploads have no digest until the owner downloads the original.
    query = (
        select(Media, AuditEvent.metadata_json["sha256"].astext)
        .outerjoin(
            AuditEvent,
            (AuditEvent.resource_type == "media")
            & (AuditEvent.resource_id == Media.id)
            & (AuditEvent.action == "media.synced")
            & (AuditEvent.target_user_id == owner),
        )
        .where(
            Media.owner_user_id == owner,
            Media.collection_item_id.in_(ids),
            Media.deleted_at.is_(None),
        )
        .order_by(Media.sort_order, Media.created_at, Media.id)
        .execution_options(populate_existing=True)
    )
    for row, digest in await session.execute(query):
        if row.processing_status == MediaStatus.READY:
            photos[row.collection_item_id].append(
                Photo(
                    id=row.id,
                    filename=row.original_filename,
                    media_type=row.declared_media_type,
                    byte_size=row.byte_size or 0,
                    sort_order=row.sort_order,
                    is_primary=row.is_primary,
                    sha256=digest,
                    frame=row.frame,
                )
            )
        elif row.processing_status != MediaStatus.FAILED:
            pending.add(row.collection_item_id)
    return photos, pending


async def _items(
    session: AsyncSession,
    request: Request,
    auth: CurrentAuth,
    rows: list[CollectionItem],
) -> list[SyncItem]:
    if not rows:
        return []
    ids = [r.id for r in rows]
    owner = auth.user.id
    photos, pending = await _photos(session, owner, ids)
    sections = await saratov_copy_ids(session, rows)
    # Fetch history in batches, never separate requests for each visible card.
    acquisitions = {
        a.collection_item_id: a
        for a in await session.scalars(
            select(Acquisition)
            .where(Acquisition.owner_user_id == owner, Acquisition.collection_item_id.in_(ids))
            .execution_options(populate_existing=True)
        )
    }
    departures = {
        d.collection_item_id: d
        for d in await session.scalars(
            select(Disposition)
            .where(
                Disposition.owner_user_id == owner,
                Disposition.voided_at.is_(None),
                Disposition.collection_item_id.in_(ids),
            )
            .execution_options(populate_existing=True)
        )
    }
    packaging: dict[UUID, PackagingRecord] = {}
    for record in await session.scalars(
        select(PackagingRecord)
        .where(
            PackagingRecord.owner_user_id == owner,
            PackagingRecord.collection_item_id.in_(ids),
            PackagingRecord.voided_at.is_(None),
        )
        .execution_options(populate_existing=True)
    ):
        previous = packaging.get(record.collection_item_id)
        if previous is None or _packaging_current_key(previous) < _packaging_current_key(record):
            packaging[record.collection_item_id] = record

    result = []
    for row in rows:
        card = _item_response(
            row,
            saratov_ids=sections,
            settings=_settings(request),
            locale=auth.user.preferred_locale,
        )
        acquisition = acquisitions.get(row.id)
        departure = departures.get(row.id)
        box = packaging.get(row.id)
        if acquisition or departure or box:
            card.copy_history = CopyHistory(
                acquisition=_acquisition_response(acquisition) if acquisition else None,
                departure=_departure(departure),
                packaging=box.description if box else None,
            )
        images = photos[row.id]
        card.primary_media_id = next((image.id for image in images if image.is_primary), None)
        if images:
            card.personal_media_state = "ready"
        elif row.id in pending:
            card.personal_media_state = "processing"
        data = SyncItem(
            **card.model_dump(),
            created_at=row.created_at,
            media=images,
            media_pending=row.id in pending,
            revision="",
        )
        # Avoid locale-dependent labels and ephemeral delivery details. The
        # fingerprint includes history and gallery edits that do not bump the item.
        raw = data.model_dump_json(
            exclude={
                "catalogue_factory": True,
                "catalogue_section_key": True,
                "revision": True,
                "written_revision": True,
                # Keep pre-frame revisions valid until a frame is actually chosen.
                "media": {i: {"frame"} for i, photo in enumerate(images) if photo.frame is None},
            }
        )
        data.revision = hashlib.sha256(raw.encode()).hexdigest()
        result.append(data)
    return result


@router.get("")
async def snapshot(request: Request, auth: CurrentAuth, session: DBSession) -> Snapshot:
    async with session.begin():
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        owner = auth.user.id
        cid = auth.user.default_collection_id
        collection = await _owned_collection(session, owner, cid, active_required=True)
        if not collection.is_default:
            raise auth_error("SYNC_COLLECTION_CHANGED", 409)
        rows = await session.scalars(
            select(CollectionItem)
            .where(
                CollectionItem.owner_user_id == owner,
                CollectionItem.collection_id == cid,
                CollectionItem.deleted_at.is_(None) | (CollectionItem.purge_after > utcnow()),
            )
            .order_by(CollectionItem.id)
        )
        return Snapshot(
            owner_id=owner,
            collection_id=cid,
            items=await _items(session, request, auth, list(rows)),
        )


async def _edit(
    session: AsyncSession,
    request: Request,
    auth: UnsafeAuth,
    item: CollectionItem,
    previous: SyncItem,
    data: ItemCreate,
    *,
    allow_relink: bool,
) -> None:
    link_changed = (
        "catalogue_item_id" in data.model_fields_set
        and data.catalogue_item_id != item.catalogue_item_id
    )
    selected = previous.catalogue_selection
    choice_changed = data.catalogue_selection is not None and (
        not selected
        or any(
            getattr(selected, k) != v
            for k, v in data.catalogue_selection.model_dump(exclude_unset=True).items()
        )
    )
    relink = link_changed or choice_changed
    if relink:
        # Relinking needs an explicit local-wins decision AND the latest revision.
        if not allow_relink:
            raise auth_error("SYNC_CATALOGUE_LINK_CHANGED", 409)
        resolved = None
        if data.catalogue_item_id:
            resolved = await resolve_catalogue_item(session, data.catalogue_item_id, lock=True)
            if resolved is None or resolved[0].editorial_state != "published":
                raise auth_error("CATALOGUE_ITEM_NOT_FOUND", 422)
            await clear_catalogue_match_dismissal(
                session, item=item, catalogue_item_id=resolved[0].id
            )
        item.catalogue_item_id = resolved[0].id if resolved else None
        item.catalogue_selection = None
        new_selection = None
        if data.catalogue_selection:
            if not resolved:
                raise auth_error("INVALID_CATALOGUE_SELECTION", 422)
            try:
                chosen, _ = await resolve_choice(
                    session, _settings(request), resolved[0], data.catalogue_selection
                )
            except InvalidChoice as exc:
                raise auth_error("INVALID_CATALOGUE_SELECTION", 422) from exc
            # Apply the resolved choice after ordinary fields. A colour change
            # clears old artwork but must not strip an explicitly chosen variant.
            new_selection = chosen.model_dump(mode="json")
        audit(
            session,
            action="item.catalogue_linked" if resolved else "item.catalogue_unlinked",
            target_user_id=auth.user.id,
            actor_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=item.id,
            request_id=_request_id(request),
        )
    edits = ItemUpdate.model_validate(
        data.model_dump(
            exclude_unset=True,
            exclude={"catalogue_item_id", "catalogue_selection", "shelf_section"},
        )
    )
    await _apply_item_fields(session, item, edits, auth.user.id)
    if relink:
        item.catalogue_selection = new_selection
    history = edits.copy_history
    if history:
        # Omitting acquisition (e.g. legacy imports) preserves it. Only a
        # deliberate null with a matching revision clears this owner's record.
        if "acquisition" in history.model_fields_set and history.acquisition is None:
            removed = await session.scalar(
                delete(Acquisition)
                .where(
                    Acquisition.collection_item_id == item.id,
                    Acquisition.owner_user_id == auth.user.id,
                )
                .returning(Acquisition.id)
            )
            if removed:
                audit(
                    session,
                    action="acquisition.cleared",
                    actor_user_id=auth.user.id,
                    target_user_id=auth.user.id,
                    request_id=_request_id(request),
                    resource_type="acquisition",
                    resource_id=removed,
                )
        await _write_history(session, request, item, history)
    if "shelf_section" in data.model_fields_set:
        departure = history.departure if history else None
        if previous.copy_history and departure == previous.copy_history.departure:
            departure = None
        await _place_on_shelf(
            session,
            request,
            item,
            data.shelf_section,
            undo_disposition=True,
            departure_data=departure,
        )
    item.updated_at = utcnow()


async def _view_locked(
    session: AsyncSession, request: Request, auth: UnsafeAuth, item: CollectionItem
) -> SyncItem:
    await session.flush()
    await session.refresh(item)
    return (await _items(session, request, auth, [item]))[0]


@router.post("/items")
async def apply_change(
    change: Mutation, request: Request, auth: UnsafeAuth, session: DBSession, storage: Storage
) -> SyncItem:
    owner = auth.user.id
    async with session.begin():
        if await locked_default(session, owner) != change.collection_id:
            raise auth_error("SYNC_COLLECTION_CHANGED", 409)
        await _owned_collection(
            session, owner, change.collection_id, lock=True, active_required=True
        )
        # Reuse creation receipts for every command, including an update or
        # deletion. A retry returns today's projection and the exact revision
        # written when acknowledged, even if a different device has since edited.
        command = await claim_creation(
            session,
            actor_user_id=owner,
            operation="collection_item",
            client_request_id=change.client_request_id,
            parent_id=change.collection_id,
            payload=SyncIntent(
                mutation_sha256=hashlib.sha256(
                    change.model_dump_json(exclude_unset=True).encode()
                ).hexdigest()
            ),
        )
        if change.id is None and not command.replay:
            if not change.item:
                raise auth_error("REQUEST_INVALID", 422)
            item = await _insert_item(
                session, request, auth, change.collection_id, command.resource_id, change.item
            )
        else:
            item = await _owned_item(
                session, owner, change.id or command.resource_id, lock=True, include_deleted=True
            )
            if item.collection_id != change.collection_id:
                raise auth_error("RESOURCE_NOT_FOUND", 404)
            if item.deleted_at and (not item.purge_after or item.purge_after <= utcnow()):
                raise auth_error("RECOVERY_WINDOW_EXPIRED", 409)
            current = await _view_locked(session, request, auth, item)
            if command.replay:
                receipt = await session.scalar(
                    select(AuditEvent).where(
                        AuditEvent.id == command.resource_id,
                        AuditEvent.resource_id == item.id,
                        AuditEvent.action == "item.synced",
                        AuditEvent.actor_user_id == owner,
                    )
                )
                if not receipt:
                    raise auth_error("SYNC_RECEIPT_MISSING", 409)
                current.written_revision = str(receipt.metadata_json["revision"])
                return current
            if current.revision != change.revision:
                raise auth_error("SYNC_ITEM_CHANGED", 409)
            if current.media_pending and (change.media is not None or change.deleted):
                raise auth_error("SYNC_MEDIA_PENDING", 409)
            if item.deleted_at and not change.deleted:
                await _restore_locked_item(session, request, auth, item)
            if change.item:
                await _edit(
                    session,
                    request,
                    auth,
                    item,
                    current,
                    change.item,
                    allow_relink=change.allow_relink,
                )
        if change.media is not None:
            await apply_gallery(session, request, item, change.media, storage)
            item.updated_at = utcnow()
        if change.deleted and item.deleted_at is None:
            await _delete_locked_item(
                session,
                request,
                auth,
                item,
                SoftDeleteCommand(
                    confirmed=True,
                    deletion_generation_id=uuid4(),
                    expected_item_updated_at=item.updated_at,
                    expected_previous_deletion_generation_id=item.deletion_generation_id,
                    purpose="mistaken_entry"
                    if item.lifecycle_status == LifecycleStatus.OWNED
                    else "terminal_archive",
                ),
            )
        result = await _view_locked(session, request, auth, item)
        result.written_revision = result.revision
        session.add(
            AuditEvent(
                id=command.resource_id,
                actor_user_id=owner,
                target_user_id=owner,
                action="item.synced",
                resource_type="collection_item",
                resource_id=item.id,
                request_id=_request_id(request),
                metadata_json={"revision": result.revision},
            )
        )
        return result
