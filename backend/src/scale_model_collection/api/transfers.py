"""Private exports and portable backup recovery."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.collections import _owned_collection
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    BackgroundJob,
    ExportJob,
    ExportStatus,
    JobStatus,
    PortableRestoreJob,
    RestoreStatus,
    User,
)
from scale_model_collection.portable_restore import prior_restore_present
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

router = APIRouter(prefix="/api/v1", tags=["transfers"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExportCreateRequest(StrictRequest):
    scope: Literal["all", "collection"]
    collection_id: UUID | None = None
    output_kind: Literal["portable_backup", "readable_xlsx", "account_data"] = "portable_backup"
    locale: Literal["en", "ru"] = "en"

    @model_validator(mode="after")
    def collection_matches_scope(self) -> ExportCreateRequest:
        if (self.scope == "collection") != (self.collection_id is not None):
            raise ValueError("collection scope requires exactly one collection")
        if self.output_kind == "account_data" and self.scope != "all":
            raise ValueError("account data export requires all scope")
        return self


class RestoreIntentRequest(StrictRequest):
    filename: str = Field(min_length=1, max_length=255)

    @field_validator("filename")
    @classmethod
    def clean_filename(cls, value: str) -> str:
        cleaned = value.replace("\\", "/").split("/")[-1].strip()
        if not cleaned.lower().endswith(".zip") or not cleaned[:-4].strip():
            raise ValueError("only .zip files are accepted")
        return cleaned


class RestoreApplyRequest(StrictRequest):
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    collection_name: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("collection_name")
    @classmethod
    def clean_collection_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class UploadGrantResponse(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class ExportResponse(BaseModel):
    id: UUID
    scope: str
    output_kind: str
    locale: str
    collection_id: UUID | None
    status: str
    snapshot_at: datetime | None
    byte_size: int | None
    sha256: str | None
    manifest: dict[str, object]
    warnings: list[dict[str, object]]
    error_code: str | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DownloadGrantResponse(BaseModel):
    url: str
    expires_at: datetime
    filename: str = "collection-export.zip"


class RestoreResponse(BaseModel):
    id: UUID
    filename: str
    status: str
    source_byte_size: int | None
    source_sha256: str | None
    preview: dict[str, object]
    result: dict[str, object]
    requested_collection_name: str | None
    error_code: str | None
    source_expires_at: datetime
    applied_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RestoreIntentResponse(BaseModel):
    job: RestoreResponse
    upload: UploadGrantResponse


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _enqueue_job(
    session: AsyncSession,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, str],
    run_after: datetime,
    settings: Settings,
) -> None:
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind=kind,
            payload_encrypted=encrypt_job_payload(payload, job_id=str(job_id), settings=settings),
            idempotency_key=idempotency_key,
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=run_after,
        )
    )


def _export_response(row: ExportJob) -> ExportResponse:
    return ExportResponse(
        id=row.id,
        scope=row.scope,
        output_kind=row.output_kind,
        locale=row.locale,
        collection_id=row.collection_id,
        status=row.status,
        snapshot_at=row.snapshot_at,
        byte_size=row.byte_size,
        sha256=row.sha256.hex() if row.sha256 else None,
        manifest=row.manifest_json,
        warnings=row.warnings_json,
        error_code=row.error_code,
        expires_at=row.expires_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _restore_response(row: PortableRestoreJob) -> RestoreResponse:
    return RestoreResponse(
        id=row.id,
        filename=row.original_filename,
        status=row.status,
        source_byte_size=row.source_byte_size,
        source_sha256=row.source_sha256.hex() if row.source_sha256 else None,
        preview=row.preview_json,
        result=row.result_json,
        requested_collection_name=row.requested_collection_name,
        error_code=row.error_code,
        source_expires_at=row.source_expires_at,
        applied_at=row.applied_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _owned_export(
    session: AsyncSession, owner_user_id: UUID, export_id: UUID, *, lock: bool = False
) -> ExportJob:
    statement = select(ExportJob).where(
        ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


async def _owned_restore(
    session: AsyncSession, owner_user_id: UUID, restore_id: UUID, *, lock: bool = False
) -> PortableRestoreJob:
    statement = select(PortableRestoreJob).where(
        PortableRestoreJob.id == restore_id,
        PortableRestoreJob.owner_user_id == owner_user_id,
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


@router.post("/exports", status_code=status.HTTP_201_CREATED, response_model=ExportResponse)
async def create_export(
    payload: ExportCreateRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ExportResponse:
    settings = _settings(request)
    export_id = uuid4()
    async with session.begin():
        if payload.collection_id is not None:
            await _owned_collection(session, auth.user.id, payload.collection_id, lock=True)
        row = ExportJob(
            id=export_id,
            owner_user_id=auth.user.id,
            scope=payload.scope,
            output_kind=payload.output_kind,
            locale=payload.locale,
            collection_id=payload.collection_id,
            status=ExportStatus.QUEUED,
        )
        session.add(row)
        _enqueue_job(
            session,
            kind="generate_export",
            idempotency_key=f"export-generate:{export_id}",
            payload={"export_id": str(export_id), "owner_user_id": str(auth.user.id)},
            run_after=utcnow(),
            settings=settings,
        )
        await session.flush()
        audit(
            session,
            action="export.requested",
            target_user_id=auth.user.id,
            resource_type="export_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _export_response(row)


@router.post("/restores", status_code=status.HTTP_201_CREATED, response_model=RestoreIntentResponse)
async def create_restore(
    payload: RestoreIntentRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> RestoreIntentResponse:
    settings = _settings(request)
    restore_id = uuid4()
    expiry = utcnow() + timedelta(days=settings.import_retention_days)
    storage_key = f"restores/{auth.user.id}/{restore_id}/source.zip"
    try:
        grant = await storage.create_upload_grant(
            key=storage_key,
            max_bytes=settings.restore_max_input_bytes,
            expires_seconds=settings.s3_upload_grant_seconds,
        )
    except StorageError as exc:
        raise auth_error(
            "RESTORE_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
        ) from exc
    async with session.begin():
        row = PortableRestoreJob(
            id=restore_id,
            owner_user_id=auth.user.id,
            status=RestoreStatus.AWAITING_UPLOAD,
            original_filename=payload.filename,
            source_storage_key=storage_key,
            source_expires_at=expiry,
        )
        session.add(row)
        _enqueue_job(
            session,
            kind="expire_restore",
            idempotency_key=f"restore-expiry:{restore_id}:{expiry.isoformat()}",
            payload={
                "restore_id": str(restore_id),
                "owner_user_id": str(auth.user.id),
                "source_expires_at": expiry.isoformat(),
            },
            run_after=expiry,
            settings=settings,
        )
        await session.flush()
        audit(
            session,
            action="restore.upload_intent_created",
            target_user_id=auth.user.id,
            resource_type="portable_restore_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return RestoreIntentResponse(
        job=_restore_response(row),
        upload=UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.restore_max_input_bytes,
        ),
    )


@router.post("/restores/{restore_id}/finalize", response_model=RestoreResponse)
async def finalize_restore(
    restore_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> RestoreResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_restore(session, auth.user.id, restore_id, lock=True)
        if row.status != RestoreStatus.AWAITING_UPLOAD:
            if row.status in {
                RestoreStatus.UPLOADED,
                RestoreStatus.INSPECTING,
                RestoreStatus.READY_TO_APPLY,
            }:
                return _restore_response(row)
            raise auth_error("RESTORE_STATE_CONFLICT", status.HTTP_409_CONFLICT)
        try:
            metadata = await storage.head(key=row.source_storage_key)
        except StorageNotFound as exc:
            raise auth_error("RESTORE_UPLOAD_MISSING", status.HTTP_409_CONFLICT) from exc
        except StorageError as exc:
            raise auth_error(
                "RESTORE_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
        if metadata.byte_size <= 0 or metadata.byte_size > settings.restore_max_input_bytes:
            raise auth_error("RESTORE_FILE_SIZE", status.HTTP_422_UNPROCESSABLE_CONTENT)
        row.source_byte_size = metadata.byte_size
        row.status = RestoreStatus.UPLOADED
        _enqueue_job(
            session,
            kind="inspect_restore",
            idempotency_key=f"restore-inspect:{restore_id}",
            payload={"restore_id": str(restore_id), "owner_user_id": str(auth.user.id)},
            run_after=utcnow(),
            settings=settings,
        )
        audit(
            session,
            action="restore.upload_finalized",
            target_user_id=auth.user.id,
            resource_type="portable_restore_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _restore_response(row)


@router.get("/restores", response_model=list[RestoreResponse])
async def list_restores(auth: CurrentAuth, session: DBSession) -> list[RestoreResponse]:
    rows = list(
        (
            await session.execute(
                select(PortableRestoreJob)
                .where(PortableRestoreJob.owner_user_id == auth.user.id)
                .order_by(PortableRestoreJob.created_at.desc(), PortableRestoreJob.id.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return [_restore_response(row) for row in rows]


@router.get("/restores/{restore_id}", response_model=RestoreResponse)
async def get_restore(restore_id: UUID, auth: CurrentAuth, session: DBSession) -> RestoreResponse:
    return _restore_response(await _owned_restore(session, auth.user.id, restore_id))


@router.post("/restores/{restore_id}/apply", response_model=RestoreResponse)
async def request_restore_apply(
    restore_id: UUID,
    payload: RestoreApplyRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> RestoreResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_restore(session, auth.user.id, restore_id, lock=True)
        if row.status == RestoreStatus.COMPLETED:
            return _restore_response(row)
        if (
            row.status != RestoreStatus.READY_TO_APPLY
            or row.source_sha256 is None
            or row.source_sha256.hex() != payload.source_sha256
        ):
            raise auth_error("RESTORE_PREVIEW_MISMATCH", status.HTTP_409_CONFLICT)
        # Two tabs can upload the same backup as independent jobs. Serialize
        # confirmation per owner, retaining idempotent reads for the original job.
        await session.execute(select(User.id).where(User.id == auth.user.id).with_for_update())
        if await prior_restore_present(session, auth.user.id, row.source_sha256):
            raise auth_error("RESTORE_ALREADY_APPLIED", status.HTTP_409_CONFLICT)
        preview_collections = row.preview_json.get("collections", [])
        collection_count = len(preview_collections) if isinstance(preview_collections, list) else 0
        if payload.collection_name is not None and collection_count != 1:
            raise auth_error(
                "RESTORE_COLLECTION_NAME_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        row.requested_collection_name = payload.collection_name
        row.status = RestoreStatus.APPLYING
        _enqueue_job(
            session,
            kind="apply_restore",
            idempotency_key=f"restore-apply:{restore_id}:{payload.source_sha256}",
            payload={
                "restore_id": str(restore_id),
                "owner_user_id": str(auth.user.id),
                "source_sha256": payload.source_sha256,
            },
            run_after=utcnow(),
            settings=settings,
        )
        audit(
            session,
            action="restore.apply_requested",
            target_user_id=auth.user.id,
            resource_type="portable_restore_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _restore_response(row)


@router.get("/exports", response_model=list[ExportResponse])
async def list_exports(auth: CurrentAuth, session: DBSession) -> list[ExportResponse]:
    rows = list(
        (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.owner_user_id == auth.user.id)
                .order_by(ExportJob.created_at.desc(), ExportJob.id.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return [_export_response(row) for row in rows]


@router.get("/exports/{export_id}", response_model=ExportResponse)
async def get_export(export_id: UUID, auth: CurrentAuth, session: DBSession) -> ExportResponse:
    return _export_response(await _owned_export(session, auth.user.id, export_id))


@router.post("/exports/{export_id}/download-grant", response_model=DownloadGrantResponse)
async def export_download_grant(
    export_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> DownloadGrantResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_export(session, auth.user.id, export_id, lock=True)
        if (
            row.status != ExportStatus.READY
            or row.storage_key is None
            or row.expires_at is None
            or row.expires_at <= utcnow()
        ):
            raise auth_error("EXPORT_NOT_AVAILABLE", status.HTTP_409_CONFLICT)
        try:
            grant = await storage.create_read_grant(
                key=row.storage_key, expires_seconds=settings.s3_read_grant_seconds
            )
        except StorageError as exc:
            raise auth_error(
                "EXPORT_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
        row.downloaded_at = utcnow()
        audit(
            session,
            action="export.download_grant_issued",
            target_user_id=auth.user.id,
            resource_type="export_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    filename = {
        "readable_xlsx": "collection-readable.xlsx",
        "portable_backup": "collection-backup.zip",
        "account_data": "account-data-export.zip",
    }[row.output_kind]
    return DownloadGrantResponse(url=grant.url, expires_at=grant.expires_at, filename=filename)
