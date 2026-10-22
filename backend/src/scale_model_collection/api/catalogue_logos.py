"""Owner-managed, rights-documented Catalogue navigation logos."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, status
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update

from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth, OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_presentation_groups import PUBLIC_MANUFACTURER_GROUPS
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import (
    ImageRejected,
    normalize_logo_derivative,
    process_image,
)
from scale_model_collection.models import CatalogueLogo, CatalogueManufacturer, CatalogueSeries
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/catalogue/logos", tags=["catalogue-logos"])
LogoTargetKind = Literal["manufacturer", "series", "manufacturer_group"]
LogoRightsBasis = Literal[
    "own_work",
    "generated",
    "licensed",
    "rights_holder_permission",
    "public_domain",
    "statutory_exception",
]


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LogoUploadIntentRequest(StrictRequest):
    target_kind: LogoTargetKind
    target_key: str = Field(min_length=1, max_length=200)
    filename: str = Field(min_length=1, max_length=255)
    media_type: Literal["image/jpeg", "image/png", "image/webp"]
    rights_basis: LogoRightsBasis
    source_url: AnyHttpUrl | None = None
    rights_holder: str | None = Field(default=None, max_length=300)
    author: str | None = Field(default=None, max_length=300)
    usage_context: str = Field(min_length=10, max_length=2000)
    legal_note: str = Field(min_length=10, max_length=4000)
    public_attribution: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_rights_evidence(self) -> LogoUploadIntentRequest:
        if self.rights_basis not in {"own_work", "generated"} and self.source_url is None:
            raise ValueError("external rights bases require an original source URL")
        if self.rights_basis == "statutory_exception":
            if not self.author or not self.public_attribution:
                raise ValueError(
                    "statutory_exception requires the identified author and public attribution"
                )
        elif self.rights_basis in {"licensed", "rights_holder_permission"}:
            if not self.rights_holder:
                raise ValueError("licensed or permitted use requires the identified rights holder")
        elif self.rights_basis == "own_work" and not self.author:
            raise ValueError("own_work requires the identified author")
        return self


class LogoUploadGrant(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class LogoResponse(BaseModel):
    id: UUID
    target_kind: LogoTargetKind
    target_key: str
    status: str
    original_filename: str
    rights_basis: LogoRightsBasis
    source_url: str | None
    rights_holder: str | None
    author: str | None
    usage_context: str
    legal_note: str
    public_attribution: str | None
    content_sha256: str | None
    width: int | None
    height: int | None
    url: str | None
    url_expires_at: datetime | None
    created_at: datetime


class LogoUploadIntentResponse(BaseModel):
    logo: LogoResponse
    upload: LogoUploadGrant


async def _validate_target(session: DBSession, kind: str, key: str) -> None:
    if kind == "manufacturer_group":
        if key not in PUBLIC_MANUFACTURER_GROUPS:
            raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        return
    try:
        target_id = UUID(key)
    except ValueError as exc:
        raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc
    model = CatalogueManufacturer if kind == "manufacturer" else CatalogueSeries
    if await session.get(model, target_id) is None:
        raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)


async def _response(row: CatalogueLogo, storage: ObjectStorage, settings: Settings) -> LogoResponse:
    url = None
    expires_at = None
    if row.status == "active" and row.display_storage_key:
        grant = await storage.create_read_grant(
            key=row.display_storage_key, expires_seconds=settings.s3_read_grant_seconds
        )
        url, expires_at = grant.url, grant.expires_at
    return LogoResponse(
        id=row.id,
        target_kind=cast(LogoTargetKind, row.target_kind),
        target_key=row.target_key,
        status=row.status,
        original_filename=row.original_filename,
        rights_basis=cast(LogoRightsBasis, row.rights_basis),
        source_url=row.source_url,
        rights_holder=row.rights_holder,
        author=row.author,
        usage_context=row.usage_context,
        legal_note=row.legal_note,
        public_attribution=row.public_attribution,
        content_sha256=row.content_sha256.hex() if row.content_sha256 else None,
        width=row.width,
        height=row.height,
        url=url,
        url_expires_at=expires_at,
        created_at=row.created_at,
    )


async def active_logo_projection(
    session: DBSession,
    storage: ObjectStorage,
    settings: Settings,
    targets: list[tuple[str, str]],
) -> dict[tuple[str, str], LogoResponse]:
    if not targets:
        return {}
    rows = (
        await session.scalars(
            select(CatalogueLogo).where(
                CatalogueLogo.status == "active",
                CatalogueLogo.target_kind.in_({kind for kind, _key in targets}),
            )
        )
    ).all()
    wanted = set(targets)
    matching = [row for row in rows if (row.target_kind, row.target_key) in wanted]
    try:
        projected = await asyncio.gather(*(_response(row, storage, settings) for row in matching))
    except StorageError:
        # Logos are optional presentation. A grant outage retains localized text
        # fallback rather than taking down the Catalogue read surface.
        return {}
    return {
        (row.target_kind, row.target_key): value
        for row, value in zip(matching, projected, strict=True)
    }


@router.get("", response_model=list[LogoResponse])
async def list_logos(
    request: Request, _auth: OwnerAdminAuth, session: DBSession, storage: Storage
) -> list[LogoResponse]:
    rows = (
        await session.scalars(
            select(CatalogueLogo).order_by(
                CatalogueLogo.target_kind, CatalogueLogo.target_key, CatalogueLogo.created_at.desc()
            )
        )
    ).all()
    settings = cast(Settings, request.app.state.settings)
    return list(await asyncio.gather(*(_response(row, storage, settings) for row in rows)))


@router.post("/upload-intent", response_model=LogoUploadIntentResponse, status_code=201)
async def create_logo_upload_intent(
    payload: LogoUploadIntentRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoUploadIntentResponse:
    settings = cast(Settings, request.app.state.settings)
    logo_id = uuid4()
    key = f"catalogue-logos/quarantine/{logo_id}"
    expiry = utcnow() + timedelta(seconds=settings.s3_upload_grant_seconds)
    async with session.begin():
        await _validate_target(session, payload.target_kind, payload.target_key)
        row = CatalogueLogo(
            id=logo_id,
            target_kind=payload.target_kind,
            target_key=payload.target_key,
            status="awaiting_upload",
            original_filename=payload.filename,
            declared_media_type=payload.media_type,
            quarantine_storage_key=key,
            rights_basis=payload.rights_basis,
            source_url=str(payload.source_url) if payload.source_url is not None else None,
            rights_holder=payload.rights_holder,
            author=payload.author,
            usage_context=payload.usage_context,
            legal_note=payload.legal_note,
            public_attribution=payload.public_attribution,
            uploaded_by_user_id=auth.user.id,
        )
        session.add(row)
        audit(
            session,
            action="catalogue.logo_upload_intent_created",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="catalogue_logo",
            resource_id=row.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"target_kind": payload.target_kind, "target_key": payload.target_key},
        )
    grant = await storage.create_upload_grant(
        key=key,
        max_bytes=settings.media_max_input_bytes,
        expires_seconds=settings.s3_upload_grant_seconds,
    )
    return LogoUploadIntentResponse(
        logo=await _response(row, storage, settings),
        upload=LogoUploadGrant(
            url=grant.url,
            fields=grant.fields,
            expires_at=expiry,
            maximum_bytes=settings.media_max_input_bytes,
        ),
    )


@router.post("/{logo_id}/finalize", response_model=LogoResponse)
async def finalize_logo(
    logo_id: UUID,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoResponse:
    settings = cast(Settings, request.app.state.settings)
    async with session.begin():
        row = await session.get(CatalogueLogo, logo_id)
        if row is None or row.status != "awaiting_upload":
            raise auth_error("CATALOGUE_LOGO_NOT_PENDING", status.HTTP_409_CONFLICT)
    try:
        body = await storage.get(key=row.quarantine_storage_key)
        processed = await asyncio.to_thread(process_image, body, row.declared_media_type, settings)
        display = await asyncio.to_thread(
            normalize_logo_derivative,
            next(value for value in processed.derivatives if value.kind == "gallery"),
        )
    except ImageRejected as exc:
        raise auth_error(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT) from exc
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    digest = hashlib.sha256(body).digest()
    suffix = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[
        processed.detected_media_type
    ]
    original_key = f"catalogue-logos/{logo_id}/original.{suffix}"
    display_key = f"catalogue-logos/{logo_id}/display.webp"
    await storage.put(key=original_key, body=body, content_type=processed.detected_media_type)
    await storage.put(key=display_key, body=display.body, content_type=display.media_type)
    async with session.begin():
        row = await session.scalar(
            select(CatalogueLogo).where(CatalogueLogo.id == logo_id).with_for_update()
        )
        if row is None or row.status != "awaiting_upload":
            raise auth_error("CATALOGUE_LOGO_NOT_PENDING", status.HTTP_409_CONFLICT)
        await session.execute(
            update(CatalogueLogo)
            .where(
                CatalogueLogo.target_kind == row.target_kind,
                CatalogueLogo.target_key == row.target_key,
                CatalogueLogo.status == "active",
                CatalogueLogo.id != row.id,
            )
            .values(status="disabled", disabled_at=utcnow(), disabled_by_user_id=auth.user.id)
        )
        row.status = "active"
        row.detected_media_type = processed.detected_media_type
        row.original_storage_key = original_key
        row.display_storage_key = display_key
        row.byte_size = processed.byte_size
        row.width = processed.width
        row.height = processed.height
        row.content_sha256 = digest
        audit(
            session,
            action="catalogue.logo_activated",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="catalogue_logo",
            resource_id=row.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"target_kind": row.target_kind, "target_key": row.target_key},
        )
    return await _response(row, storage, settings)


@router.post("/{logo_id}/disable", response_model=LogoResponse)
async def disable_logo(
    logo_id: UUID,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoResponse:
    async with session.begin():
        row = await session.scalar(
            select(CatalogueLogo).where(CatalogueLogo.id == logo_id).with_for_update()
        )
        if row is None:
            raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if row.status == "active":
            row.status = "disabled"
            row.disabled_at = utcnow()
            row.disabled_by_user_id = auth.user.id
            audit(
                session,
                action="catalogue.logo_disabled",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_logo",
                resource_id=row.id,
                request_id=getattr(request.state, "request_id", None),
            )
    return await _response(row, storage, cast(Settings, request.app.state.settings))
