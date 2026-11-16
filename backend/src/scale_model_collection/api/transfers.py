"""Tenant-safe tabular import and portable export job API."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.collections import _owned_collection
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    BackgroundJob,
    CharacteristicDefinition,
    CollectionCategory,
    ExportJob,
    ExportStatus,
    ImportJob,
    ImportRow,
    ImportStatus,
    JobStatus,
    PortableRestoreJob,
    RestoreStatus,
)
from scale_model_collection.personal_item_values import normalize_currency
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

router = APIRouter(prefix="/api/v1", tags=["transfers"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImportIntentRequest(StrictRequest):
    target_collection_id: UUID
    filename: str = Field(min_length=1, max_length=255)
    delimiter_mode: Literal["auto", "comma", "semicolon", "tab"] = "auto"

    @field_validator("filename")
    @classmethod
    def clean_filename(cls, value: str) -> str:
        cleaned = value.replace("\\", "/").split("/")[-1].strip()
        lowered = cleaned.lower()
        suffix = next(
            (value for value in (".xlsx", ".csv", ".docx") if lowered.endswith(value)), ""
        )
        if not suffix or not cleaned[: -len(suffix)].strip():
            raise ValueError("only .xlsx, .csv and .docx files are accepted")
        return cleaned

    @model_validator(mode="after")
    def delimiter_matches_format(self) -> ImportIntentRequest:
        if not self.filename.lower().endswith(".csv") and self.delimiter_mode != "auto":
            raise ValueError("delimiter selection is only available for CSV")
        return self


class MappingColumn(StrictRequest):
    column: int = Field(ge=1)
    target: str = Field(min_length=1, max_length=200)


class NewCharacteristic(StrictRequest):
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    name: str = Field(min_length=1, max_length=100)
    value_type: Literal["text", "number", "boolean", "date", "select", "multi_select"]
    options: list[str] | None = Field(default=None, max_length=100)

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [option.strip() for option in value]
        if any(not option or len(option) > 100 for option in cleaned):
            raise ValueError("options must contain 1-100 characters")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("options must be unique")
        return cleaned

    @model_validator(mode="after")
    def options_match_type(self) -> NewCharacteristic:
        option_type = self.value_type in {"select", "multi_select"}
        if option_type and not self.options:
            raise ValueError("select characteristics require options")
        if not option_type and self.options is not None:
            raise ValueError("only select characteristics have options")
        return self


class CategoryChoice(StrictRequest):
    category_id: UUID | None = None
    new_name: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def exactly_one_choice(self) -> CategoryChoice:
        if (self.category_id is None) == (self.new_name is None):
            raise ValueError("choose an existing or new category")
        return self


class CatalogueRowDecision(StrictRequest):
    source_row_number: int = Field(ge=1)
    action: Literal["auto", "link", "unlinked", "exclude"] = "auto"
    catalogue_item_id: UUID | None = None

    @model_validator(mode="after")
    def item_matches_action(self) -> CatalogueRowDecision:
        if (self.action == "link") != (self.catalogue_item_id is not None):
            raise ValueError("catalogue_item_id is required only for link decisions")
        return self


class ImportRowOverride(StrictRequest):
    source_row_number: int = Field(ge=1)
    target: str = Field(min_length=1, max_length=200)
    value: str | int | float | bool | None = None

    @field_validator("value")
    @classmethod
    def bounded_value(
        cls, value: str | int | float | bool | None
    ) -> str | int | float | bool | None:
        if isinstance(value, str) and len(value) > 50_000:
            raise ValueError("row override value is too long")
        return value


class ImportMappingRequest(StrictRequest):
    sheet_name: str = Field(min_length=1, max_length=255)
    header_row: int = Field(ge=1)
    columns: list[MappingColumn] = Field(min_length=1, max_length=200)
    category_values: dict[str, CategoryChoice] = Field(default_factory=dict)
    new_characteristics: list[NewCharacteristic] = Field(default_factory=list, max_length=100)
    default_currency: str | None = Field(default=None, min_length=3, max_length=3)
    default_acquisition_type: Literal["purchase", "gift", "exchange", "inheritance", "other"] = (
        "purchase"
    )
    default_packaging_status: Literal["present", "none", "unknown"] | None = None
    skip_invalid_rows: bool = False
    catalogue_mode: Literal["auto", "unlinked"] = "auto"
    catalogue_decisions: list[CatalogueRowDecision] = Field(default_factory=list, max_length=20_000)
    row_overrides: list[ImportRowOverride] = Field(default_factory=list, max_length=20_000)

    @field_validator("default_currency")
    @classmethod
    def currency(cls, value: str | None) -> str | None:
        return normalize_currency(value) if value is not None else None

    @field_validator("catalogue_decisions")
    @classmethod
    def unique_catalogue_rows(cls, value: list[CatalogueRowDecision]) -> list[CatalogueRowDecision]:
        if len({row.source_row_number for row in value}) != len(value):
            raise ValueError("catalogue decisions must identify unique source rows")
        return value

    @field_validator("row_overrides")
    @classmethod
    def unique_row_overrides(cls, value: list[ImportRowOverride]) -> list[ImportRowOverride]:
        identities = {(entry.source_row_number, entry.target) for entry in value}
        if len(identities) != len(value):
            raise ValueError("row overrides must identify unique row and target pairs")
        return value


class PreviewApprovalRequest(StrictRequest):
    preview_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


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


class ImportResponse(BaseModel):
    id: UUID
    target_collection_id: UUID
    filename: str
    status: str
    source_byte_size: int | None
    source_format: Literal["xlsx", "csv", "docx"]
    encoding: str | None
    delimiter_mode: Literal["auto", "comma", "semicolon", "tab"] | None
    delimiter: Literal["comma", "semicolon", "tab"] | None
    sheets: list[dict[str, object]]
    selected_sheet: str | None
    header_row: int | None
    mapping: dict[str, object] | None
    mapping_revision: int
    approved_at: datetime | None
    applied_at: datetime | None
    summary: dict[str, object]
    error_code: str | None
    source_expires_at: datetime
    created_at: datetime
    updated_at: datetime


class ImportIntentResponse(BaseModel):
    job: ImportResponse
    upload: UploadGrantResponse


class ImportPreviewRowResponse(BaseModel):
    source_row_number: int
    status: str
    source: dict[str, object]
    normalized: dict[str, object]
    issues: list[dict[str, object]]


class ImportPreviewPage(BaseModel):
    rows: list[ImportPreviewRowResponse]
    page: int
    page_size: int
    total: int
    counts: dict[str, int]
    details_retained: bool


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


def _import_response(row: ImportJob) -> ImportResponse:
    source_format: Literal["xlsx", "csv", "docx"] = (
        "csv"
        if row.source_storage_key.endswith(".csv")
        else "docx"
        if row.source_storage_key.endswith(".docx")
        else "xlsx"
    )
    metadata = (
        row.sheet_metadata_json[0]
        if row.sheet_metadata_json and isinstance(row.sheet_metadata_json[0], dict)
        else {}
    )
    delimiter_mode = metadata.get("delimiter_mode")
    delimiter = metadata.get("delimiter")
    return ImportResponse(
        id=row.id,
        target_collection_id=row.target_collection_id,
        filename=row.original_filename,
        status=row.status,
        source_byte_size=row.source_byte_size,
        source_format=source_format,
        encoding=str(metadata["encoding"]) if isinstance(metadata.get("encoding"), str) else None,
        delimiter_mode=(
            delimiter_mode if delimiter_mode in {"auto", "comma", "semicolon", "tab"} else None
        ),
        delimiter=delimiter if delimiter in {"comma", "semicolon", "tab"} else None,
        sheets=row.sheet_metadata_json,
        selected_sheet=row.selected_sheet,
        header_row=row.header_row,
        mapping=row.mapping_json,
        mapping_revision=row.mapping_revision,
        approved_at=row.approved_at,
        applied_at=row.applied_at,
        summary=row.result_summary_json,
        error_code=row.error_code,
        source_expires_at=row.source_expires_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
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


async def _owned_import(
    session: AsyncSession, owner_user_id: UUID, import_id: UUID, *, lock: bool = False
) -> ImportJob:
    statement = select(ImportJob).where(
        ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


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


@router.post("/imports", status_code=status.HTTP_201_CREATED, response_model=ImportIntentResponse)
async def create_import(
    payload: ImportIntentRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> ImportIntentResponse:
    settings = _settings(request)
    now = utcnow()
    import_id = uuid4()
    expiry = now + timedelta(days=settings.import_retention_days)
    source_format = (
        "csv"
        if payload.filename.lower().endswith(".csv")
        else "docx"
        if payload.filename.lower().endswith(".docx")
        else "xlsx"
    )
    storage_key = f"imports/{auth.user.id}/{import_id}/source.{source_format}"
    try:
        grant = await storage.create_upload_grant(
            key=storage_key,
            max_bytes=settings.import_max_input_bytes,
            expires_seconds=settings.s3_upload_grant_seconds,
        )
    except StorageError as exc:
        raise auth_error("IMPORT_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    async with session.begin():
        await _owned_collection(
            session,
            auth.user.id,
            payload.target_collection_id,
            lock=True,
            active_required=True,
        )
        row = ImportJob(
            id=import_id,
            owner_user_id=auth.user.id,
            target_collection_id=payload.target_collection_id,
            original_filename=payload.filename,
            source_storage_key=storage_key,
            sheet_metadata_json=[
                {"source_format": source_format, "delimiter_mode": payload.delimiter_mode}
            ],
            status=ImportStatus.AWAITING_UPLOAD,
            source_expires_at=expiry,
        )
        session.add(row)
        _enqueue_job(
            session,
            kind="expire_import",
            idempotency_key=f"import-expiry:{import_id}:{expiry.isoformat()}",
            payload={
                "import_id": str(import_id),
                "owner_user_id": str(auth.user.id),
                "source_expires_at": expiry.isoformat(),
            },
            run_after=expiry,
            settings=settings,
        )
        await session.flush()
        audit(
            session,
            action="import.upload_intent_created",
            target_user_id=auth.user.id,
            resource_type="import_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return ImportIntentResponse(
        job=_import_response(row),
        upload=UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.import_max_input_bytes,
        ),
    )


@router.post("/imports/{import_id}/finalize", response_model=ImportResponse)
async def finalize_import(
    import_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> ImportResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_import(session, auth.user.id, import_id, lock=True)
        if row.status != ImportStatus.AWAITING_UPLOAD:
            if row.status in {ImportStatus.UPLOADED, ImportStatus.PARSING}:
                return _import_response(row)
            raise auth_error("IMPORT_STATE_CONFLICT", status.HTTP_409_CONFLICT)
        try:
            metadata = await storage.head(key=row.source_storage_key)
        except StorageNotFound as exc:
            raise auth_error("IMPORT_UPLOAD_MISSING", status.HTTP_409_CONFLICT) from exc
        except StorageError as exc:
            raise auth_error(
                "IMPORT_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
        if metadata.byte_size <= 0 or metadata.byte_size > settings.import_max_input_bytes:
            raise auth_error("IMPORT_FILE_SIZE", status.HTTP_422_UNPROCESSABLE_CONTENT)
        row.source_byte_size = metadata.byte_size
        row.status = ImportStatus.UPLOADED
        _enqueue_job(
            session,
            kind="parse_import",
            idempotency_key=f"import-parse:{import_id}",
            payload={"import_id": str(import_id), "owner_user_id": str(auth.user.id)},
            run_after=utcnow(),
            settings=settings,
        )
        audit(
            session,
            action="import.upload_finalized",
            target_user_id=auth.user.id,
            resource_type="import_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _import_response(row)


@router.get("/imports", response_model=list[ImportResponse])
async def list_imports(auth: CurrentAuth, session: DBSession) -> list[ImportResponse]:
    rows = list(
        (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.owner_user_id == auth.user.id)
                .order_by(ImportJob.created_at.desc(), ImportJob.id.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return [_import_response(row) for row in rows]


@router.get("/imports/{import_id}", response_model=ImportResponse)
async def get_import(import_id: UUID, auth: CurrentAuth, session: DBSession) -> ImportResponse:
    return _import_response(await _owned_import(session, auth.user.id, import_id))


@router.put("/imports/{import_id}/mapping", response_model=ImportResponse)
async def map_import(
    import_id: UUID,
    payload: ImportMappingRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ImportResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_import(session, auth.user.id, import_id, lock=True)
        if row.status not in {ImportStatus.MAPPING_REQUIRED, ImportStatus.READY_TO_APPLY}:
            raise auth_error("IMPORT_STATE_CONFLICT", status.HTTP_409_CONFLICT)
        sheet = next(
            (item for item in row.sheet_metadata_json if item.get("name") == payload.sheet_name),
            None,
        )
        if sheet is None or payload.header_row > int(str(sheet["rows"])):
            raise auth_error(
                "IMPORT_SHEET_SELECTION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        if any(
            decision.source_row_number <= payload.header_row
            or decision.source_row_number > int(str(sheet["rows"]))
            for decision in payload.catalogue_decisions
        ):
            raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        if any(
            override.source_row_number <= payload.header_row
            or override.source_row_number > int(str(sheet["rows"]))
            for override in payload.row_overrides
        ):
            raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        targets = [column.target for column in payload.columns if column.target != "ignore"]
        mapped_columns = [column.column for column in payload.columns]
        expected_columns = set(range(1, int(str(sheet["columns"])) + 1))
        if set(mapped_columns) != expected_columns:
            raise auth_error("IMPORT_MAPPING_INCOMPLETE", status.HTTP_422_UNPROCESSABLE_CONTENT)
        if (
            len(mapped_columns) != len(set(mapped_columns))
            or len(targets) != len(set(targets))
            or "item.name" not in targets
            or any(target == "unresolved" for target in targets)
        ):
            raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        overridable_targets = {
            target
            for target in targets
            if target != "catalogue.id" and target not in {"category", "tags"}
        }
        if any(target.startswith("packaging.") for target in targets):
            overridable_targets.add("packaging.status")
        if any(override.target not in overridable_targets for override in payload.row_overrides):
            raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        existing_ids: list[UUID] = []
        for target in targets:
            if target.startswith("custom:"):
                try:
                    existing_ids.append(UUID(target.split(":", 1)[1]))
                except ValueError as exc:
                    raise auth_error(
                        "IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
                    ) from exc
        existing_definitions: list[CharacteristicDefinition] = []
        if existing_ids:
            existing_definitions = list(
                (
                    await session.execute(
                        select(CharacteristicDefinition).where(
                            CharacteristicDefinition.id.in_(existing_ids),
                            CharacteristicDefinition.collection_id == row.target_collection_id,
                            CharacteristicDefinition.owner_user_id == auth.user.id,
                            CharacteristicDefinition.is_active.is_(True),
                        )
                    )
                )
                .scalars()
                .all()
            )
            if {definition.id for definition in existing_definitions} != set(existing_ids):
                raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        category_ids = [
            choice.category_id
            for choice in payload.category_values.values()
            if choice.category_id is not None
        ]
        if category_ids:
            found_categories = set(
                (
                    await session.execute(
                        select(CollectionCategory.id).where(
                            CollectionCategory.id.in_(category_ids),
                            CollectionCategory.collection_id == row.target_collection_id,
                            CollectionCategory.owner_user_id == auth.user.id,
                            CollectionCategory.is_active.is_(True),
                        )
                    )
                ).scalars()
            )
            if found_categories != set(category_ids):
                raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        new_category_names = {
            choice.new_name.strip().casefold()
            for choice in payload.category_values.values()
            if choice.new_name is not None
        }
        if new_category_names:
            existing_category_names = {
                str(name).strip().casefold()
                for name in (
                    await session.execute(
                        select(CollectionCategory.name).where(
                            CollectionCategory.collection_id == row.target_collection_id,
                            CollectionCategory.owner_user_id == auth.user.id,
                        )
                    )
                ).scalars()
            }
            if new_category_names & existing_category_names:
                raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        new_keys = {definition.key for definition in payload.new_characteristics}
        new_names = {
            definition.name.strip().casefold() for definition in payload.new_characteristics
        }
        referenced_new_keys = {
            target.split(":", 1)[1] for target in targets if target.startswith("custom-new:")
        }
        if (
            len(new_keys) != len(payload.new_characteristics)
            or len(new_names) != len(payload.new_characteristics)
            or referenced_new_keys != new_keys
        ):
            raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        if new_names:
            existing_names = {
                str(name).strip().casefold()
                for name in (
                    await session.execute(
                        select(CharacteristicDefinition.name).where(
                            CharacteristicDefinition.collection_id == row.target_collection_id,
                            CharacteristicDefinition.owner_user_id == auth.user.id,
                        )
                    )
                ).scalars()
            }
            if new_names & existing_names:
                raise auth_error("IMPORT_MAPPING_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
        row.mapping_revision += 1
        row.selected_sheet = payload.sheet_name
        row.header_row = payload.header_row
        mapping_json = payload.model_dump(mode="json", exclude={"sheet_name", "header_row"})
        mapping_json["source_format"] = sheet.get("source_format", "xlsx")
        if sheet.get("source_format") == "csv":
            mapping_json["csv_encoding"] = sheet.get("encoding")
            mapping_json["csv_delimiter_mode"] = sheet.get("delimiter_mode")
            mapping_json["csv_delimiter"] = sheet.get("delimiter")
        mapping_json["custom_types"] = {
            f"custom:{definition.id}": {
                "value_type": definition.value_type,
                "options": definition.options_json,
            }
            for definition in existing_definitions
        }
        mapping_json["custom_types"].update(
            {
                f"custom-new:{definition.key}": {
                    "value_type": definition.value_type,
                    "options": definition.options,
                }
                for definition in payload.new_characteristics
            }
        )
        row.mapping_json = mapping_json
        row.approved_snapshot_hash = None
        row.approved_at = None
        row.error_code = None
        row.result_summary_json = {
            "same_source_duplicate": bool(row.result_summary_json.get("same_source_duplicate")),
            "source_retained": True,
        }
        row.status = ImportStatus.PREVIEWING
        await session.execute(
            delete(ImportRow).where(
                ImportRow.import_job_id == import_id,
                ImportRow.owner_user_id == auth.user.id,
            )
        )
        _enqueue_job(
            session,
            kind="preview_import",
            idempotency_key=f"import-preview:{import_id}:{row.mapping_revision}",
            payload={
                "import_id": str(import_id),
                "owner_user_id": str(auth.user.id),
                "mapping_revision": str(row.mapping_revision),
            },
            run_after=utcnow(),
            settings=settings,
        )
        audit(
            session,
            action="import.mapping_updated",
            target_user_id=auth.user.id,
            resource_type="import_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _import_response(row)


@router.get("/imports/{import_id}/preview", response_model=ImportPreviewPage)
async def get_import_preview(
    import_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    preview_filter: Annotated[
        Literal["all", "attention", "errors", "warnings", "ready", "unlinked", "excluded"],
        Query(alias="filter"),
    ] = "all",
) -> ImportPreviewPage:
    row = await _owned_import(session, auth.user.id, import_id)
    base_conditions = (
        ImportRow.import_job_id == import_id,
        ImportRow.owner_user_id == auth.user.id,
        ImportRow.mapping_revision == row.mapping_revision,
    )
    catalogue_state = ImportRow.normalized_json["catalogue_match"]["state"].as_string()
    filter_conditions = {
        "all": None,
        "attention": ImportRow.status.in_(("warning", "error")),
        "errors": ImportRow.status == "error",
        "warnings": ImportRow.status == "warning",
        "ready": ImportRow.status == "ready",
        "unlinked": catalogue_state == "unlinked",
        "excluded": ImportRow.status == "skipped",
    }
    selected_filter = filter_conditions[preview_filter]
    statement = select(ImportRow).where(*base_conditions)
    if selected_filter is not None:
        statement = statement.where(selected_filter)
    rows = list(
        (
            await session.execute(
                statement.order_by(ImportRow.source_row_number)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    count_row = (
        await session.execute(
            select(
                func.count().label("all"),
                func.count().filter(ImportRow.status.in_(("warning", "error"))).label("attention"),
                func.count().filter(ImportRow.status == "error").label("errors"),
                func.count().filter(ImportRow.status == "warning").label("warnings"),
                func.count().filter(ImportRow.status == "ready").label("ready"),
                func.count().filter(catalogue_state == "unlinked").label("unlinked"),
                func.count().filter(ImportRow.status == "skipped").label("excluded"),
            ).where(*base_conditions)
        )
    ).one()
    counts = {key: int(getattr(count_row, key)) for key in filter_conditions}
    total = counts[preview_filter]
    return ImportPreviewPage(
        rows=[
            ImportPreviewRowResponse(
                source_row_number=value.source_row_number,
                status=value.status,
                source=value.source_json,
                normalized=value.normalized_json,
                issues=value.issues_json,
            )
            for value in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
        counts=counts,
        details_retained=counts["all"] > 0
        or int(str(row.result_summary_json.get("source_rows", 0))) == 0,
    )


@router.post("/imports/{import_id}/approve", response_model=ImportResponse)
async def approve_import(
    import_id: UUID,
    payload: PreviewApprovalRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ImportResponse:
    async with session.begin():
        row = await _owned_import(session, auth.user.id, import_id, lock=True)
        if (
            row.status != ImportStatus.READY_TO_APPLY
            or row.result_summary_json.get("preview_hash") != payload.preview_hash
        ):
            raise auth_error("IMPORT_PREVIEW_MISMATCH", status.HTTP_409_CONFLICT)
        row.approved_snapshot_hash = bytes.fromhex(payload.preview_hash)
        row.approved_at = utcnow()
        audit(
            session,
            action="import.preview_approved",
            target_user_id=auth.user.id,
            resource_type="import_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _import_response(row)


@router.post("/imports/{import_id}/apply", response_model=ImportResponse)
async def apply_import(
    import_id: UUID,
    payload: PreviewApprovalRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ImportResponse:
    settings = _settings(request)
    async with session.begin():
        row = await _owned_import(session, auth.user.id, import_id, lock=True)
        await _owned_collection(
            session,
            auth.user.id,
            row.target_collection_id,
            lock=True,
            active_required=True,
        )
        expected = bytes.fromhex(payload.preview_hash)
        if row.applied_at is not None:
            return _import_response(row)
        if (
            row.status != ImportStatus.READY_TO_APPLY
            or row.approved_at is None
            or row.approved_snapshot_hash != expected
        ):
            raise auth_error("IMPORT_PREVIEW_MISMATCH", status.HTTP_409_CONFLICT)
        row.status = ImportStatus.APPLYING
        _enqueue_job(
            session,
            kind="apply_import",
            idempotency_key=f"import-apply:{import_id}:{payload.preview_hash}",
            payload={
                "import_id": str(import_id),
                "owner_user_id": str(auth.user.id),
                "preview_hash": payload.preview_hash,
            },
            run_after=utcnow(),
            settings=settings,
        )
        audit(
            session,
            action="import.apply_requested",
            target_user_id=auth.user.id,
            resource_type="import_job",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _import_response(row)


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
