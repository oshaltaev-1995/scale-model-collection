"""Owner-managed, rights-documented Catalogue navigation logos."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Path, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy import String, and_, column, func, literal, or_, select, text, values
from sqlalchemy import cast as sql_cast
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth, OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_display_names import requested_locale
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUPS,
    public_navigation_groups,
)
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import (
    ImageRejected,
    normalize_logo_derivative,
    process_image,
)
from scale_model_collection.models import (
    CatalogueLogo,
    CatalogueLogoOperation,
    CatalogueManufacturer,
    CataloguePresentationGroup,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

router = APIRouter(prefix="/api/v1/catalogue/logos", tags=["catalogue-logos"])
LogoTargetKind = Literal["manufacturer", "series", "manufacturer_group"]
LogoLocaleScope = Literal["default", "ru", "en"]
LogoRightsBasis = Literal[
    "own_work",
    "generated",
    "licensed",
    "rights_holder_permission",
    "public_domain",
    "statutory_exception",
]
LogoOperationStatus = Literal[
    "awaiting_upload",
    "processing",
    "activated",
    "succeeded",
    "succeeded_preview_unavailable",
    "failed",
    "stale",
]

_TARGET_KIND_RANK: dict[str, int] = {
    "manufacturer_group": 0,
    "manufacturer": 1,
    "series": 2,
}
_GROUP_LABELS: dict[str, tuple[str, str]] = {
    "deagostini": ("DeAgostini", "DeAgostini"),
    "nash-avtoprom": ("Our Autoprom", "Наш автопром"),
    "saratov-lineage": ("Saratov line", "Саратовская линия"),
}
_PROCESSING_LEASE = timedelta(minutes=5)
_DISPLAY_STORAGE_KEY = re.compile(
    r"catalogue-logos/(?:operations/)?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/display\.webp"
)


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LogoUploadIntentRequest(StrictRequest):
    target_kind: LogoTargetKind
    target_key: str = Field(min_length=1, max_length=200)
    locale_scope: LogoLocaleScope = "default"
    filename: str = Field(min_length=1, max_length=255)
    media_type: Literal["image/jpeg", "image/png", "image/webp"]
    rights_basis: LogoRightsBasis
    source_url: AnyHttpUrl | None = None
    rights_holder: str | None = Field(default=None, max_length=300)
    author: str | None = Field(default=None, max_length=300)
    usage_context: str = Field(min_length=10, max_length=2000)
    legal_note: str = Field(min_length=10, max_length=4000)
    public_attribution: str | None = Field(default=None, max_length=1000)
    rights_confirmed: Literal[True]
    idempotency_key: UUID
    expected_active_logo_id: UUID | None = Field(...)
    expected_content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @field_validator("target_key", "filename", "usage_context", "legal_note", mode="before")
    @classmethod
    def trim_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("source_url", mode="before")
    @classmethod
    def trim_source_url(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("rights_holder", "author", "public_attribution", mode="before")
    @classmethod
    def trim_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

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


class LogoDisableRequest(StrictRequest):
    idempotency_key: UUID
    expected_active_logo_id: UUID


class LogoClearRequest(StrictRequest):
    locale_scope: LogoLocaleScope
    idempotency_key: UUID
    expected_active_logo_id: UUID | None = Field(...)


class LogoUploadGrant(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class LogoResponse(BaseModel):
    """Internal public-navigation logo projection; never an admin history DTO."""

    id: UUID
    target_kind: LogoTargetKind
    target_key: str
    locale_scope: LogoLocaleScope = "default"
    status: str
    rights_basis: LogoRightsBasis
    source_url: str | None
    public_attribution: str | None
    content_sha256: str | None
    width: int | None
    height: int | None
    url: str | None
    url_expires_at: datetime | None
    created_at: datetime


class LogoTargetResponse(BaseModel):
    kind: LogoTargetKind
    key: str
    label: str
    parent_label: str | None
    editorial_state: str | None


class LogoTargetSearchResponse(BaseModel):
    items: list[LogoTargetResponse]
    next_cursor: str | None
    limit: int


class LogoTechnicalSummary(BaseModel):
    logo_id: UUID
    content_sha256: str | None
    width: int | None
    height: int | None


class LogoHistoryResponse(BaseModel):
    id: UUID
    locale_scope: LogoLocaleScope = "default"
    status: str
    original_filename: str
    rights_basis: LogoRightsBasis
    public_attribution: str | None
    actor_label: str
    result_code: str | None
    failure_code: str | None
    created_at: datetime
    disabled_at: datetime | None
    technical: LogoTechnicalSummary


class ActiveLogoResponse(BaseModel):
    id: UUID
    locale_scope: LogoLocaleScope = "default"
    status: str
    original_filename: str
    rights_basis: LogoRightsBasis
    public_attribution: str | None
    preview_state: Literal["available", "temporarily_unavailable", "unavailable"]
    preview_url: str | None
    preview_expires_at: datetime | None
    created_at: datetime
    technical: LogoTechnicalSummary


class LogoOperationResponse(BaseModel):
    id: UUID
    operation_kind: Literal["activate", "disable", "clear"]
    target_kind: LogoTargetKind
    target_key: str
    locale_scope: LogoLocaleScope = "default"
    logo_id: UUID | None
    expected_active_logo_id: UUID | None
    status: LogoOperationStatus
    result_code: str | None
    failure_code: str | None
    retryable: bool
    reconciliation_required: bool
    activated_at: datetime | None
    verified_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LogoTargetDetailResponse(BaseModel):
    target: LogoTargetResponse
    locale_scope: LogoLocaleScope = "default"
    active: ActiveLogoResponse | None
    cleared: bool
    history: list[LogoHistoryResponse]
    history_next_cursor: str | None
    latest_operation: LogoOperationResponse | None


class LogoEvidenceResponse(BaseModel):
    id: UUID
    target_kind: LogoTargetKind
    target_key: str
    locale_scope: LogoLocaleScope = "default"
    status: str
    original_filename: str
    rights_basis: LogoRightsBasis
    source_url: str | None
    rights_holder: str | None
    author: str | None
    usage_context: str
    legal_note: str
    public_attribution: str | None
    created_at: datetime


class LogoUploadIntentResponse(BaseModel):
    logo: LogoEvidenceResponse
    operation: LogoOperationResponse
    upload: LogoUploadGrant | None


class LogoUploadResumeResponse(LogoUploadIntentResponse):
    expected_content_sha256: str


@dataclass(frozen=True, slots=True)
class _Target:
    kind: LogoTargetKind
    key: str
    label: str
    parent_label: str | None
    editorial_state: str | None


def _target_response(target: _Target) -> LogoTargetResponse:
    return LogoTargetResponse(
        kind=target.kind,
        key=target.key,
        label=target.label,
        parent_label=target.parent_label,
        editorial_state=target.editorial_state,
    )


def _manufacturer_label(row: CatalogueManufacturer, locale: str) -> str:
    localized = row.display_name_ru if locale == "ru" else row.display_name_en
    return localized or row.name


def _series_label(row: CatalogueSeries, locale: str) -> str:
    localized = row.display_name_ru if locale == "ru" else row.display_name_en
    return localized or row.name


def _group_label(key: str, locale: str) -> str:
    labels = _GROUP_LABELS.get(key, (key, key))
    return labels[1] if locale == "ru" else labels[0]


async def _validate_target(session: DBSession, kind: str, key: str, locale: str) -> _Target:
    if kind == "manufacturer_group":
        if key in PUBLIC_MANUFACTURER_GROUPS:
            return _Target("manufacturer_group", key, _group_label(key, locale), None, None)
        group = next(
            (row for row in await public_navigation_groups(session) if row.key == key), None
        )
        if group is None:
            raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        label = group.display_name_ru if locale == "ru" else group.display_name_en
        return _Target("manufacturer_group", key, label, None, group.editorial_state)
    try:
        target_id = UUID(key)
    except ValueError as exc:
        raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc
    if kind == "manufacturer":
        row = await session.get(CatalogueManufacturer, target_id)
        if row is None:
            raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        return _Target(
            "manufacturer",
            str(row.id),
            _manufacturer_label(row, locale),
            None,
            row.editorial_state,
        )
    if kind != "series":
        raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    result = (
        await session.execute(
            select(CatalogueSeries, CatalogueManufacturer)
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueSeries.manufacturer_id,
            )
            .where(CatalogueSeries.id == target_id)
        )
    ).one_or_none()
    if result is None:
        raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    series, manufacturer = result
    return _Target(
        "series",
        str(series.id),
        _series_label(series, locale),
        _manufacturer_label(manufacturer, locale),
        series.editorial_state,
    )


def _request_fingerprint(kind: str, payload: dict[str, object]) -> bytes:
    # Existing default-scope commands retain their exact v1 fingerprint after migration.
    # Localized commands include scope, so a replay cannot change the approved language.
    payload = dict(payload)
    if payload.get("locale_scope") == "default":
        payload.pop("locale_scope")
    body = json.dumps(
        {"schema": "catalogue-logo-command-v1", "kind": kind, **payload},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(body).digest()


def _cursor(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(value: str, *, expected: dict[str, object]) -> dict[str, object]:
    try:
        padding = "=" * (-len(value) % 4)
        payload = json.loads(base64.urlsafe_b64decode(value + padding))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise auth_error(
            "CATALOGUE_LOGO_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from exc
    if not isinstance(payload, dict) or any(
        payload.get(key) != item for key, item in expected.items()
    ):
        raise auth_error("CATALOGUE_LOGO_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    return cast(dict[str, object], payload)


def _search_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _target_lock_key(kind: str, key: str) -> int:
    digest = hashlib.sha256(f"catalogue-logo\0{kind}\0{key}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


async def _lock_target(session: DBSession, kind: str, key: str) -> None:
    await session.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": _target_lock_key(kind, key)},
    )


async def _active_logo(
    session: DBSession,
    kind: str,
    key: str,
    *,
    locale_scope: str = "default",
    for_update: bool = False,
) -> CatalogueLogo | None:
    statement = select(CatalogueLogo).where(
        CatalogueLogo.target_kind == kind,
        CatalogueLogo.target_key == key,
        CatalogueLogo.locale_scope == locale_scope,
        CatalogueLogo.status == "active",
    )
    if for_update:
        statement = statement.with_for_update()
    return cast(CatalogueLogo | None, await session.scalar(statement))


async def _locked_operation(
    session: DBSession, operation_id: UUID
) -> CatalogueLogoOperation | None:
    """Lock and refresh one operation even when this session already mapped it."""

    statement = (
        select(CatalogueLogoOperation)
        .where(CatalogueLogoOperation.id == operation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return cast(CatalogueLogoOperation | None, await session.scalar(statement))


async def _latest_clear_operation(
    session: DBSession, kind: str, key: str, locale_scope: str
) -> CatalogueLogoOperation | None:
    """Read the slot generation while holding its target advisory lock."""
    return cast(
        CatalogueLogoOperation | None,
        await session.scalar(
            select(CatalogueLogoOperation)
            .where(
                CatalogueLogoOperation.target_kind == kind,
                CatalogueLogoOperation.target_key == key,
                CatalogueLogoOperation.locale_scope == locale_scope,
                CatalogueLogoOperation.operation_kind == "clear",
                CatalogueLogoOperation.status == "succeeded",
            )
            .order_by(CatalogueLogoOperation.created_at.desc(), CatalogueLogoOperation.id.desc())
            .limit(1)
        ),
    )


def _technical(row: CatalogueLogo) -> LogoTechnicalSummary:
    return LogoTechnicalSummary(
        logo_id=row.id,
        content_sha256=row.content_sha256.hex() if row.content_sha256 else None,
        width=row.width,
        height=row.height,
    )


def _evidence(row: CatalogueLogo) -> LogoEvidenceResponse:
    return LogoEvidenceResponse(
        id=row.id,
        target_kind=cast(LogoTargetKind, row.target_kind),
        target_key=row.target_key,
        locale_scope=cast(LogoLocaleScope, row.locale_scope),
        status=row.status,
        original_filename=row.original_filename,
        rights_basis=cast(LogoRightsBasis, row.rights_basis),
        source_url=row.source_url,
        rights_holder=row.rights_holder,
        author=row.author,
        usage_context=row.usage_context,
        legal_note=row.legal_note,
        public_attribution=row.public_attribution,
        created_at=row.created_at,
    )


def _operation(row: CatalogueLogoOperation) -> LogoOperationResponse:
    return LogoOperationResponse(
        id=row.id,
        operation_kind=cast(Literal["activate", "disable", "clear"], row.operation_kind),
        target_kind=cast(LogoTargetKind, row.target_kind),
        target_key=row.target_key,
        locale_scope=cast(LogoLocaleScope, row.locale_scope),
        logo_id=row.logo_id,
        expected_active_logo_id=row.expected_active_logo_id,
        status=cast(LogoOperationStatus, row.status),
        result_code=row.result_code,
        failure_code=row.failure_code,
        retryable=row.retryable,
        reconciliation_required=row.reconciliation_required,
        activated_at=row.activated_at,
        verified_at=row.verified_at,
        completed_at=row.completed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _public_response(row: CatalogueLogo, scope: str) -> LogoResponse:
    url = (
        f"{router.prefix}/display/{scope}/{row.target_kind}/{quote(row.target_key, safe='')}"
        if row.display_storage_key and _DISPLAY_STORAGE_KEY.fullmatch(row.display_storage_key)
        else None
    )
    return LogoResponse(
        id=row.id,
        target_kind=cast(LogoTargetKind, row.target_kind),
        target_key=row.target_key,
        locale_scope=cast(LogoLocaleScope, row.locale_scope),
        status=row.status,
        rights_basis=cast(LogoRightsBasis, row.rights_basis),
        source_url=row.source_url,
        public_attribution=row.public_attribution,
        content_sha256=row.content_sha256.hex() if row.content_sha256 else None,
        width=row.width,
        height=row.height,
        url=url,
        url_expires_at=None,
        created_at=row.created_at,
    )


class LogoProjection(dict[tuple[str, str], LogoResponse]):
    """Public images plus clear tombstones; no invented asset or private command DTO."""

    def __init__(
        self,
        images: dict[tuple[str, str], LogoResponse] | None = None,
        *,
        cleared_targets: set[tuple[str, str]] | None = None,
    ) -> None:
        super().__init__(images or {})
        self.cleared_targets = cleared_targets or set()

    def resolve(self, *targets: tuple[str, str]) -> LogoResponse | None:
        for target in targets:
            if target in self:
                return self[target]
            if target in self.cleared_targets:
                return None
        return None


async def _project_active_logo_rows(
    session: DBSession,
    targets: list[tuple[str, str]],
    *,
    scope: str,
) -> tuple[dict[tuple[str, str], CatalogueLogo], set[tuple[str, str]]]:
    """Select exact/default assets while preserving explicit locale-clear intent.

    The requested-target anchor retains clear markers even when no asset exists.
    Exact active artwork wins; a locale clear blocks its default fallback and a
    clear of an overview group also stops fallback to its manufacturer mark.
    Legacy disable alone preserves the historical default fallback contract.
    """
    scopes = {"default", scope}
    exact_targets = list(dict.fromkeys(targets))
    if not exact_targets:
        return {}, set()
    requested = (
        values(
            column("target_kind", String(32)),
            column("target_key", String(200)),
        )
        .data(exact_targets)
        .cte("requested_logo_targets")
    )
    exact_clear = (
        select(CatalogueLogoOperation.id)
        .where(
            CatalogueLogoOperation.target_kind == requested.c.target_kind,
            CatalogueLogoOperation.target_key == requested.c.target_key,
            CatalogueLogoOperation.locale_scope == scope,
            CatalogueLogoOperation.operation_kind == "clear",
            CatalogueLogoOperation.status == "succeeded",
        )
        .correlate(requested)
        .exists()
    )
    default_clear = (
        select(CatalogueLogoOperation.id)
        .where(
            CatalogueLogoOperation.target_kind == requested.c.target_kind,
            CatalogueLogoOperation.target_key == requested.c.target_key,
            CatalogueLogoOperation.locale_scope == "default",
            CatalogueLogoOperation.operation_kind == "clear",
            CatalogueLogoOperation.status == "succeeded",
        )
        .correlate(requested)
        .exists()
    )
    rows = (
        await session.execute(
            select(
                requested.c.target_kind,
                requested.c.target_key,
                CatalogueLogo,
                exact_clear,
                default_clear,
            )
            .select_from(requested)
            .outerjoin(
                CatalogueLogo,
                and_(
                    CatalogueLogo.target_kind == requested.c.target_kind,
                    CatalogueLogo.target_key == requested.c.target_key,
                    CatalogueLogo.locale_scope.in_(scopes),
                    CatalogueLogo.status == "active",
                ),
            )
        )
    ).all()
    preferred: dict[tuple[str, str], CatalogueLogo] = {}
    cleared: set[tuple[str, str]] = set()
    for kind, key, row, locale_cleared, default_cleared in rows:
        target = (kind, key)
        if locale_cleared or default_cleared:
            cleared.add(target)
        if row is None:
            continue
        if scope != "default" and row.locale_scope == "default" and locale_cleared:
            continue
        if target not in preferred or row.locale_scope == scope:
            preferred[target] = row
    cleared.difference_update(preferred)
    return preferred, cleared


async def active_logo_projection(
    session: DBSession,
    targets: list[tuple[str, str]],
    *,
    locale: str | None = None,
) -> LogoProjection:
    scope = locale if locale in {"ru", "en"} else "default"
    rows, cleared = await _project_active_logo_rows(session, targets, scope=scope)
    return LogoProjection(
        {target: _public_response(row, scope) for target, row in rows.items()},
        cleared_targets=cleared,
    )


async def _published_display_target(session: DBSession, kind: LogoTargetKind, key: str) -> bool:
    if kind == "manufacturer_group":
        if key in PUBLIC_MANUFACTURER_GROUPS:
            return True
        return (
            await session.scalar(
                select(CataloguePresentationGroup.id).where(
                    CataloguePresentationGroup.key == key,
                    CataloguePresentationGroup.navigation_kind == "manufacturer_children",
                    CataloguePresentationGroup.editorial_state == "published",
                )
            )
            is not None
        )
    try:
        target_id = UUID(key)
    except ValueError:
        return False
    if kind == "manufacturer":
        statement = select(CatalogueManufacturer.id).where(
            CatalogueManufacturer.id == target_id,
            CatalogueManufacturer.editorial_state == "published",
        )
    else:
        statement = (
            select(CatalogueSeries.id)
            .join(CatalogueManufacturer)
            .where(
                CatalogueSeries.id == target_id,
                CatalogueSeries.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    return await session.scalar(statement) is not None


@router.get("/display/{locale_scope}/{target_kind}/{target_key}", response_class=RedirectResponse)
async def public_logo_display(
    locale_scope: LogoLocaleScope,
    target_kind: LogoTargetKind,
    target_key: Annotated[str, Path(min_length=1, max_length=200)],
    request: Request,
    session: DBSession,
    storage: Storage,
) -> RedirectResponse:
    """Issue a short-lived display grant only when the browser requests the image."""
    if not await _published_display_target(session, target_kind, target_key):
        raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    target = (target_kind, target_key)
    rows, _ = await _project_active_logo_rows(session, [target], scope=locale_scope)
    row = rows.get(target)
    object_key = row.display_storage_key if row is not None else None
    if not object_key or not _DISPLAY_STORAGE_KEY.fullmatch(object_key):
        raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    settings = cast(Settings, request.app.state.settings)
    try:
        grant = await storage.create_read_grant(
            key=object_key, expires_seconds=settings.s3_read_grant_seconds
        )
    except StorageNotFound as exc:
        raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    return RedirectResponse(grant.url, headers={"Cache-Control": "no-store"})


@router.get("/targets", response_model=LogoTargetSearchResponse)
async def search_logo_targets(
    request: Request,
    auth: OwnerAdminAuth,
    session: DBSession,
    q: Annotated[str, Query(max_length=100)] = "",
    target_kind: Annotated[LogoTargetKind | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> LogoTargetSearchResponse:
    locale = requested_locale(request, auth.user.preferred_locale)
    normalized_q = q.strip().casefold()
    expected: dict[str, object] = {
        "v": 2,
        "q": normalized_q,
        "kind": target_kind,
        "locale": locale,
    }
    after: tuple[int, str, str] | None = None
    if cursor:
        decoded = _decode_cursor(cursor, expected=expected)
        try:
            after = (
                int(str(decoded["rank"])),
                str(decoded["label"]),
                str(decoded["key"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise auth_error(
                "CATALOGUE_LOGO_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc

    candidates: list[tuple[int, str, str, _Target]] = []
    requested_kinds = sorted(
        [target_kind] if target_kind else list(_TARGET_KIND_RANK),
        key=lambda kind: _TARGET_KIND_RANK[kind],
    )
    pattern = _search_pattern(q.strip()) if q.strip() else None

    for kind in requested_kinds:
        remaining = limit + 1 - len(candidates)
        if remaining <= 0:
            break
        rank = _TARGET_KIND_RANK[kind]
        if after and rank < after[0]:
            continue

        if kind == "manufacturer_group":
            groups: list[tuple[int, str, str, _Target]] = []
            navigation_groups = {row.key: row for row in await public_navigation_groups(session)}
            for key in dict.fromkeys((*PUBLIC_MANUFACTURER_GROUPS, *navigation_groups)):
                group = navigation_groups.get(key)
                label = (
                    (group.display_name_ru if locale == "ru" else group.display_name_en)
                    if group
                    else _group_label(key, locale)
                )
                sortable = label.casefold()
                if normalized_q and normalized_q not in f"{label} {key}".casefold():
                    continue
                if after and rank == after[0] and (sortable, key) <= (after[1], after[2]):
                    continue
                groups.append(
                    (
                        rank,
                        sortable,
                        key,
                        _Target("manufacturer_group", key, label, None, None),
                    )
                )
            groups.sort(key=lambda value: value[1:3])
            candidates.extend(groups[:remaining])
            continue

        if kind == "manufacturer":
            effective_label = func.coalesce(
                CatalogueManufacturer.display_name_ru
                if locale == "ru"
                else CatalogueManufacturer.display_name_en,
                CatalogueManufacturer.name,
            )
            sort_label = func.lower(effective_label).collate("C")
            sort_key = sql_cast(CatalogueManufacturer.id, String).collate("C")
            manufacturer_statement = select(
                CatalogueManufacturer, sort_label.label("cursor_label")
            ).where(CatalogueManufacturer.editorial_state != "archived")
            if pattern:
                manufacturer_statement = manufacturer_statement.where(
                    or_(
                        CatalogueManufacturer.name.ilike(pattern, escape="\\"),
                        CatalogueManufacturer.display_name_en.ilike(pattern, escape="\\"),
                        CatalogueManufacturer.display_name_ru.ilike(pattern, escape="\\"),
                    )
                )
            if after and rank == after[0]:
                manufacturer_statement = manufacturer_statement.where(
                    or_(
                        sort_label > after[1],
                        and_(sort_label == after[1], sort_key > after[2]),
                    )
                )
            manufacturer_results = (
                await session.execute(
                    manufacturer_statement.order_by(sort_label, sort_key).limit(remaining)
                )
            ).all()
            for row, cursor_label in manufacturer_results:
                candidates.append(
                    (
                        rank,
                        str(cursor_label),
                        str(row.id),
                        _Target(
                            "manufacturer",
                            str(row.id),
                            _manufacturer_label(row, locale),
                            None,
                            row.editorial_state,
                        ),
                    )
                )
            continue

        effective_label = func.coalesce(
            CatalogueSeries.display_name_ru if locale == "ru" else CatalogueSeries.display_name_en,
            CatalogueSeries.name,
        )
        effective_parent = func.coalesce(
            CatalogueManufacturer.display_name_ru
            if locale == "ru"
            else CatalogueManufacturer.display_name_en,
            CatalogueManufacturer.name,
        )
        sort_label = func.lower(effective_label).collate("C")
        sort_key = sql_cast(CatalogueSeries.id, String).collate("C")
        series_statement = (
            select(CatalogueSeries, CatalogueManufacturer, sort_label.label("cursor_label"))
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueSeries.manufacturer_id,
            )
            .where(CatalogueSeries.editorial_state != "archived")
        )
        if pattern:
            series_statement = series_statement.where(
                or_(
                    CatalogueSeries.name.ilike(pattern, escape="\\"),
                    CatalogueSeries.display_name_en.ilike(pattern, escape="\\"),
                    CatalogueSeries.display_name_ru.ilike(pattern, escape="\\"),
                    effective_parent.ilike(pattern, escape="\\"),
                )
            )
        if after and rank == after[0]:
            series_statement = series_statement.where(
                or_(
                    sort_label > after[1],
                    and_(sort_label == after[1], sort_key > after[2]),
                )
            )
        series_results = (
            await session.execute(series_statement.order_by(sort_label, sort_key).limit(remaining))
        ).all()
        for row, manufacturer, cursor_label in series_results:
            candidates.append(
                (
                    rank,
                    str(cursor_label),
                    str(row.id),
                    _Target(
                        "series",
                        str(row.id),
                        _series_label(row, locale),
                        _manufacturer_label(manufacturer, locale),
                        row.editorial_state,
                    ),
                )
            )

    has_more = len(candidates) > limit
    page = candidates[:limit]
    next_cursor = None
    if has_more and page:
        rank, label, key, _target = page[-1]
        next_cursor = _cursor({**expected, "rank": rank, "label": label, "key": key})
    return LogoTargetSearchResponse(
        items=[_target_response(target) for _rank, _label, _key, target in page],
        next_cursor=next_cursor,
        limit=limit,
    )


async def _active_admin_response(
    row: CatalogueLogo | None, storage: ObjectStorage, settings: Settings
) -> ActiveLogoResponse | None:
    if row is None:
        return None
    url = None
    expires_at = None
    preview_state: Literal["available", "temporarily_unavailable", "unavailable"] = "unavailable"
    if row.display_storage_key:
        try:
            grant = await storage.create_read_grant(
                key=row.display_storage_key,
                expires_seconds=settings.s3_read_grant_seconds,
            )
            url, expires_at, preview_state = grant.url, grant.expires_at, "available"
        except StorageError:
            preview_state = "temporarily_unavailable"
    return ActiveLogoResponse(
        id=row.id,
        locale_scope=cast(LogoLocaleScope, row.locale_scope),
        status=row.status,
        original_filename=row.original_filename,
        rights_basis=cast(LogoRightsBasis, row.rights_basis),
        public_attribution=row.public_attribution,
        preview_state=preview_state,
        preview_url=url,
        preview_expires_at=expires_at,
        created_at=row.created_at,
        technical=_technical(row),
    )


@router.get("/targets/{target_kind}/{target_key}", response_model=LogoTargetDetailResponse)
async def get_logo_target(
    target_kind: LogoTargetKind,
    target_key: str,
    request: Request,
    auth: OwnerAdminAuth,
    session: DBSession,
    storage: Storage,
    history_limit: Annotated[int, Query(ge=1, le=25)] = 10,
    history_cursor: str | None = None,
    locale_scope: LogoLocaleScope = "default",
) -> LogoTargetDetailResponse:
    locale = requested_locale(request, auth.user.preferred_locale)
    target = await _validate_target(session, target_kind, target_key, locale)
    clear_marker = (
        select(CatalogueLogoOperation.id)
        .where(
            CatalogueLogoOperation.target_kind == target_kind,
            CatalogueLogoOperation.target_key == target_key,
            CatalogueLogoOperation.locale_scope == locale_scope,
            CatalogueLogoOperation.operation_kind == "clear",
            CatalogueLogoOperation.status == "succeeded",
        )
        .exists()
    )
    # Anchor the outer join so an empty slot still reports its global clear state,
    # without exposing another Owner's private durable command or adding a query.
    singleton = select(literal(1).label("singleton")).subquery()
    active, cleared = (
        await session.execute(
            select(CatalogueLogo, clear_marker)
            .select_from(singleton)
            .outerjoin(
                CatalogueLogo,
                and_(
                    CatalogueLogo.target_kind == target_kind,
                    CatalogueLogo.target_key == target_key,
                    CatalogueLogo.locale_scope == locale_scope,
                    CatalogueLogo.status == "active",
                ),
            )
        )
    ).one()
    statement = select(CatalogueLogo).where(
        CatalogueLogo.target_kind == target_kind,
        CatalogueLogo.target_key == target_key,
        CatalogueLogo.locale_scope == locale_scope,
    )
    expected: dict[str, object] = {
        "v": 1,
        "kind": target_kind,
        "key": target_key,
        # Missing scope in historical cursors continues to mean default, while
        # a localized cursor cannot cross into a different scope.
        "locale_scope": None if locale_scope == "default" else locale_scope,
    }
    if history_cursor:
        decoded = _decode_cursor(history_cursor, expected=expected)
        try:
            before_at = datetime.fromisoformat(str(decoded["created_at"]))
            before_id = str(UUID(str(decoded["id"])))
        except (KeyError, TypeError, ValueError) as exc:
            raise auth_error(
                "CATALOGUE_LOGO_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc
        statement = statement.where(
            or_(
                CatalogueLogo.created_at < before_at,
                and_(
                    CatalogueLogo.created_at == before_at,
                    sql_cast(CatalogueLogo.id, String) < before_id,
                ),
            )
        )
    rows = list(
        await session.scalars(
            statement.order_by(CatalogueLogo.created_at.desc(), CatalogueLogo.id.desc()).limit(
                history_limit + 1
            )
        )
    )
    has_more = len(rows) > history_limit
    rows = rows[:history_limit]
    operations: dict[UUID, CatalogueLogoOperation] = {}
    if rows:
        ranked_operations = (
            select(
                CatalogueLogoOperation.id.label("operation_id"),
                func.row_number()
                .over(
                    partition_by=CatalogueLogoOperation.logo_id,
                    order_by=(
                        CatalogueLogoOperation.created_at.desc(),
                        CatalogueLogoOperation.id.desc(),
                    ),
                )
                .label("operation_rank"),
            )
            .where(CatalogueLogoOperation.logo_id.in_([row.id for row in rows]))
            .subquery()
        )
        operation_rows = list(
            await session.scalars(
                select(CatalogueLogoOperation)
                .join(
                    ranked_operations,
                    ranked_operations.c.operation_id == CatalogueLogoOperation.id,
                )
                .where(ranked_operations.c.operation_rank == 1)
            )
        )
        for operation in operation_rows:
            if operation.logo_id is not None:
                operations[operation.logo_id] = operation
    latest_operation = await session.scalar(
        select(CatalogueLogoOperation)
        .where(
            CatalogueLogoOperation.owner_user_id == auth.user.id,
            CatalogueLogoOperation.target_kind == target_kind,
            CatalogueLogoOperation.target_key == target_key,
            CatalogueLogoOperation.locale_scope == locale_scope,
        )
        .order_by(CatalogueLogoOperation.created_at.desc(), CatalogueLogoOperation.id.desc())
        .limit(1)
    )
    next_cursor = None
    if has_more and rows:
        next_cursor = _cursor(
            {
                **expected,
                "created_at": rows[-1].created_at.isoformat(),
                "id": str(rows[-1].id),
            }
        )
    return LogoTargetDetailResponse(
        target=_target_response(target),
        locale_scope=locale_scope,
        active=await _active_admin_response(
            active, storage, cast(Settings, request.app.state.settings)
        ),
        cleared=bool(cleared and active is None),
        history=[
            LogoHistoryResponse(
                id=row.id,
                locale_scope=cast(LogoLocaleScope, row.locale_scope),
                status=row.status,
                original_filename=row.original_filename,
                rights_basis=cast(LogoRightsBasis, row.rights_basis),
                public_attribution=row.public_attribution,
                actor_label="Owner Admin" if row.uploaded_by_user_id else "System",
                result_code=operations[row.id].result_code if row.id in operations else None,
                failure_code=operations[row.id].failure_code if row.id in operations else None,
                created_at=row.created_at,
                disabled_at=row.disabled_at,
                technical=_technical(row),
            )
            for row in rows
        ],
        history_next_cursor=next_cursor,
        latest_operation=_operation(latest_operation) if latest_operation else None,
    )


@router.get("/operations/{operation_id}", response_model=LogoOperationResponse)
async def get_logo_operation(
    operation_id: UUID, auth: OwnerAdminAuth, session: DBSession
) -> LogoOperationResponse:
    operation = await session.get(CatalogueLogoOperation, operation_id)
    if operation is None or operation.owner_user_id != auth.user.id:
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return _operation(operation)


@router.post(
    "/operations/{operation_id}/resume-upload",
    response_model=LogoUploadResumeResponse,
)
async def resume_logo_upload(
    operation_id: UUID,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoUploadResumeResponse:
    operation = await session.get(CatalogueLogoOperation, operation_id)
    if (
        operation is None
        or operation.owner_user_id != auth.user.id
        or operation.operation_kind != "activate"
        or operation.expected_content_sha256 is None
    ):
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if operation.status not in {"awaiting_upload", "failed"} or (
        operation.status == "failed" and not operation.retryable
    ):
        raise auth_error("CATALOGUE_LOGO_UPLOAD_RESUME_INVALID", status.HTTP_409_CONFLICT)
    expected_content_sha256 = operation.expected_content_sha256.hex()
    logo_id = operation.logo_id
    row = await session.get(CatalogueLogo, logo_id)
    if row is None:
        raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    response = await _upload_intent_response(operation, row, request, storage)
    return LogoUploadResumeResponse(
        **response.model_dump(), expected_content_sha256=expected_content_sha256
    )


@router.get("/{logo_id}/evidence", response_model=LogoEvidenceResponse)
async def get_logo_evidence(
    logo_id: UUID, _auth: OwnerAdminAuth, session: DBSession
) -> LogoEvidenceResponse:
    row = await session.get(CatalogueLogo, logo_id)
    if row is None:
        raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return _evidence(row)


async def _upload_intent_response(
    operation: CatalogueLogoOperation,
    row: CatalogueLogo,
    request: Request,
    storage: ObjectStorage,
) -> LogoUploadIntentResponse:
    upload = None
    if operation.status in {"awaiting_upload", "failed"} and (
        operation.status != "failed" or operation.retryable
    ):
        settings = cast(Settings, request.app.state.settings)
        try:
            grant = await storage.create_upload_grant(
                key=row.quarantine_storage_key,
                max_bytes=settings.media_max_input_bytes,
                expires_seconds=settings.s3_upload_grant_seconds,
            )
        except StorageError as exc:
            raise auth_error(
                "MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
        upload = LogoUploadGrant(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.media_max_input_bytes,
        )
    return LogoUploadIntentResponse(
        logo=_evidence(row), operation=_operation(operation), upload=upload
    )


@router.post("/upload-intent", response_model=LogoUploadIntentResponse, status_code=201)
async def create_logo_upload_intent(
    payload: LogoUploadIntentRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoUploadIntentResponse:
    owner_id = auth.user.id
    locale = requested_locale(request, auth.user.preferred_locale)
    fingerprint = _request_fingerprint("activate", payload.model_dump(mode="json"))
    operation: CatalogueLogoOperation | None = None
    row: CatalogueLogo | None = None
    try:
        async with session.begin():
            await _lock_target(session, payload.target_kind, payload.target_key)
            operation = await session.scalar(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.owner_user_id == owner_id,
                    CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
                )
            )
            if operation is not None:
                if operation.request_fingerprint != fingerprint:
                    raise auth_error(
                        "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
                    )
                row = await session.get(CatalogueLogo, operation.logo_id)
            else:
                await _validate_target(session, payload.target_kind, payload.target_key, locale)
                active = await _active_logo(
                    session,
                    payload.target_kind,
                    payload.target_key,
                    locale_scope=payload.locale_scope,
                    for_update=True,
                )
                if (active.id if active else None) != payload.expected_active_logo_id:
                    raise auth_error("CATALOGUE_LOGO_ACTIVE_STALE", status.HTTP_409_CONFLICT)
                latest_clear = await _latest_clear_operation(
                    session, payload.target_kind, payload.target_key, payload.locale_scope
                )
                logo_id = uuid4()
                row = CatalogueLogo(
                    id=logo_id,
                    target_kind=payload.target_kind,
                    target_key=payload.target_key,
                    locale_scope=payload.locale_scope,
                    status="awaiting_upload",
                    original_filename=payload.filename,
                    declared_media_type=payload.media_type,
                    quarantine_storage_key=f"catalogue-logos/quarantine/{logo_id}",
                    rights_basis=payload.rights_basis,
                    source_url=str(payload.source_url) if payload.source_url is not None else None,
                    rights_holder=payload.rights_holder,
                    author=payload.author,
                    usage_context=payload.usage_context,
                    legal_note=payload.legal_note,
                    public_attribution=payload.public_attribution,
                    uploaded_by_user_id=owner_id,
                )
                operation = CatalogueLogoOperation(
                    id=uuid4(),
                    owner_user_id=owner_id,
                    idempotency_key=payload.idempotency_key,
                    operation_kind="activate",
                    request_fingerprint=fingerprint,
                    target_kind=payload.target_kind,
                    target_key=payload.target_key,
                    locale_scope=payload.locale_scope,
                    logo_id=logo_id,
                    expected_active_logo_id=payload.expected_active_logo_id,
                    expected_clear_operation_id=latest_clear.id if latest_clear else None,
                    expected_content_sha256=bytes.fromhex(payload.expected_content_sha256),
                    status="awaiting_upload",
                )
                session.add_all([row, operation])
                await session.flush()
                audit(
                    session,
                    action="catalogue.logo_activation_authorized",
                    actor_user_id=owner_id,
                    target_user_id=None,
                    resource_type="catalogue_logo_operation",
                    resource_id=operation.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={
                        "target_kind": payload.target_kind,
                        "target_key": payload.target_key,
                        "locale_scope": payload.locale_scope,
                        "logo_id": str(logo_id),
                    },
                )
    except IntegrityError:
        await session.rollback()
        operation = await session.scalar(
            select(CatalogueLogoOperation).where(
                CatalogueLogoOperation.owner_user_id == owner_id,
                CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
            )
        )
        if operation is None or operation.request_fingerprint != fingerprint:
            raise auth_error(
                "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
            ) from None
        row = await session.get(CatalogueLogo, operation.logo_id)
    if operation is None or row is None:  # pragma: no cover - guarded above
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _upload_intent_response(operation, row, request, storage)


async def _record_failure(
    session: DBSession,
    operation_id: UUID,
    *,
    code: str,
    retryable: bool,
    execution_token: UUID | None = None,
) -> CatalogueLogoOperation:
    async with session.begin():
        operation = await _locked_operation(session, operation_id)
        if operation is None:
            raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if execution_token is not None and operation.execution_token != execution_token:
            return operation
        operation.status = "failed"
        operation.failure_code = code
        operation.result_code = None
        operation.retryable = retryable
        operation.execution_token = None
        operation.processing_lease_expires_at = None
        if not retryable:
            operation.completed_at = utcnow()
            logo = await session.get(CatalogueLogo, operation.logo_id)
            if logo is not None and logo.status == "awaiting_upload":
                logo.status = "failed"
    return operation


async def _reconcile_operation_storage(
    session: DBSession, storage: ObjectStorage, operation_id: UUID
) -> bool:
    async with session.begin():
        locked = await _locked_operation(session, operation_id)
        if locked is None:
            return False
        # A retry takes the same row lock before assigning a new execution token.
        # Keep it for the reference check and exact deletes so reconciliation
        # cannot race a resumed operation that reuses these deterministic keys.
        if locked.status not in {"failed", "stale"} or locked.execution_token is not None:
            return False
        keys = [
            key
            for key in (locked.original_storage_key, locked.display_storage_key)
            if key is not None
        ]
        if not keys:
            locked.reconciliation_required = False
            return True
        referenced = int(
            (
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueLogo)
                    .where(
                        or_(
                            CatalogueLogo.original_storage_key.in_(keys),
                            CatalogueLogo.display_storage_key.in_(keys),
                        )
                    )
                )
            )
            or 0
        )
        if referenced:
            locked.reconciliation_required = False
            return True
        try:
            for key in keys:
                await storage.delete(key=key)
        except StorageError:
            locked.reconciliation_required = True
            return False
        locked.original_storage_key = None
        locked.display_storage_key = None
        locked.reconciliation_required = False
        return True


async def _verify_activation(
    session: DBSession, storage: ObjectStorage, operation_id: UUID
) -> CatalogueLogoOperation:
    operation = await session.get(CatalogueLogoOperation, operation_id)
    if operation is None:
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    logo_id = operation.logo_id
    activated_at = operation.activated_at
    logo = await session.get(CatalogueLogo, logo_id)
    display_storage_key = logo.display_storage_key if logo is not None else None
    if logo is None or activated_at is None or not display_storage_key:
        await session.rollback()
        return await _record_failure(
            session,
            operation_id,
            code="CATALOGUE_LOGO_ACTIVATION_POSTCONDITION_FAILED",
            retryable=False,
        )
    try:
        metadata = await storage.head(key=display_storage_key)
        if metadata.byte_size <= 0:
            raise StorageNotFound("empty derivative")
    except StorageError:
        await session.rollback()
        async with session.begin():
            operation = await _locked_operation(session, operation_id)
            if operation is None:
                raise auth_error(
                    "CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND
                ) from None
            if operation.status == "succeeded":
                return operation
            if operation.status not in {"activated", "succeeded_preview_unavailable"}:
                return operation
            operation.status = "succeeded_preview_unavailable"
            operation.result_code = "CATALOGUE_LOGO_ACTIVATED_PREVIEW_UNAVAILABLE"
            operation.failure_code = "CATALOGUE_LOGO_PREVIEW_UNAVAILABLE"
            operation.retryable = True
            operation.completed_at = utcnow()
        return operation
    await session.rollback()
    async with session.begin():
        operation = await _locked_operation(session, operation_id)
        if operation is None:
            raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if operation.status == "succeeded":
            return operation
        if operation.status not in {"activated", "succeeded_preview_unavailable"}:
            return operation
        logo_status = await session.scalar(
            select(CatalogueLogo.status).where(CatalogueLogo.id == logo_id)
        )
        operation.status = "succeeded"
        operation.result_code = (
            "CATALOGUE_LOGO_ACTIVATED"
            if logo_status == "active"
            else "CATALOGUE_LOGO_ACTIVATED_THEN_SUPERSEDED"
        )
        operation.failure_code = None
        operation.retryable = False
        operation.verified_at = utcnow()
        operation.completed_at = operation.verified_at
    return operation


@router.post("/operations/{operation_id}/finalize", response_model=LogoOperationResponse)
async def finalize_logo_operation(
    operation_id: UUID,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoOperationResponse:
    owner_id = auth.user.id
    operation = await session.get(CatalogueLogoOperation, operation_id)
    if (
        operation is None
        or operation.owner_user_id != owner_id
        or operation.operation_kind != "activate"
    ):
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if operation.status in {"succeeded", "succeeded_preview_unavailable", "stale"}:
        return _operation(operation)
    if operation.status == "failed" and not operation.retryable:
        return _operation(operation)
    if operation.status == "activated":
        await session.rollback()
        return _operation(await _verify_activation(session, storage, operation_id))

    await session.rollback()
    execution_token = uuid4()
    async with session.begin():
        operation = await _locked_operation(session, operation_id)
        if operation is None or operation.owner_user_id != owner_id:
            raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if operation.status == "processing" and (
            operation.processing_lease_expires_at is not None
            and operation.processing_lease_expires_at > utcnow()
        ):
            return _operation(operation)
        if operation.status not in {"awaiting_upload", "processing", "failed"}:
            return _operation(operation)
        if operation.status == "failed" and not operation.retryable:
            return _operation(operation)
        operation.status = "processing"
        operation.failure_code = None
        operation.result_code = None
        operation.retryable = False
        operation.completed_at = None
        operation.execution_token = execution_token
        operation.processing_lease_expires_at = utcnow() + _PROCESSING_LEASE
        operation.attempt_count += 1
        logo_id = operation.logo_id
        expected_content_sha256 = operation.expected_content_sha256
        target_kind = operation.target_kind
        target_key = operation.target_key
        logo = await session.get(CatalogueLogo, logo_id)
        if logo is None:
            raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        quarantine_storage_key = logo.quarantine_storage_key
        declared_media_type = logo.declared_media_type

    settings = cast(Settings, request.app.state.settings)
    try:
        body = await storage.get(key=quarantine_storage_key)
        digest = hashlib.sha256(body).digest()
        if digest != expected_content_sha256:
            failed = await _record_failure(
                session,
                operation_id,
                code="CATALOGUE_LOGO_CONTENT_CHANGED",
                retryable=False,
                execution_token=execution_token,
            )
            return _operation(failed)
        processed = await asyncio.to_thread(process_image, body, declared_media_type, settings)
        display = await asyncio.to_thread(
            normalize_logo_derivative,
            next(value for value in processed.derivatives if value.kind == "gallery"),
        )
    except ImageRejected as exc:
        failed = await _record_failure(
            session,
            operation_id,
            code=exc.code,
            retryable=False,
            execution_token=execution_token,
        )
        return _operation(failed)
    except StorageError:
        failed = await _record_failure(
            session,
            operation_id,
            code="MEDIA_STORAGE_UNAVAILABLE",
            retryable=True,
            execution_token=execution_token,
        )
        return _operation(failed)

    suffix = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[
        processed.detected_media_type
    ]
    original_key = f"catalogue-logos/operations/{operation_id}/original.{suffix}"
    display_key = f"catalogue-logos/operations/{operation_id}/display.webp"
    async with session.begin():
        locked = await _locked_operation(session, operation_id)
        if locked is None:
            raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if locked.execution_token != execution_token:
            return _operation(locked)
        locked.original_storage_key = original_key
        locked.display_storage_key = display_key
        locked.processing_lease_expires_at = utcnow() + _PROCESSING_LEASE
    try:
        await storage.put(key=original_key, body=body, content_type=processed.detected_media_type)
        await storage.put(key=display_key, body=display.body, content_type=display.media_type)
    except StorageError:
        failed = await _record_failure(
            session,
            operation_id,
            code="MEDIA_STORAGE_UNAVAILABLE",
            retryable=True,
            execution_token=execution_token,
        )
        if failed.status == "failed":
            await _reconcile_operation_storage(session, storage, operation_id)
        return _operation(failed)

    stale = False
    try:
        async with session.begin():
            await _lock_target(session, target_kind, target_key)
            operation = await _locked_operation(session, operation_id)
            if operation is None or operation.owner_user_id != owner_id:
                raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            if operation.execution_token != execution_token:
                return _operation(operation)
            logo = await session.scalar(
                select(CatalogueLogo).where(CatalogueLogo.id == operation.logo_id).with_for_update()
            )
            current = await _active_logo(
                session,
                operation.target_kind,
                operation.target_key,
                locale_scope=operation.locale_scope,
                for_update=True,
            )
            latest_clear = await _latest_clear_operation(
                session, operation.target_kind, operation.target_key, operation.locale_scope
            )
            if logo is None:
                raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            if (current.id if current else None) != operation.expected_active_logo_id or (
                latest_clear.id if latest_clear else None
            ) != operation.expected_clear_operation_id:
                operation.status = "stale"
                operation.result_code = "CATALOGUE_LOGO_ACTIVE_STALE"
                operation.failure_code = "CATALOGUE_LOGO_ACTIVE_STALE"
                operation.retryable = False
                operation.execution_token = None
                operation.processing_lease_expires_at = None
                operation.completed_at = utcnow()
                logo.status = "failed"
                stale = True
            else:
                if current is not None and current.id != logo.id:
                    current.status = "disabled"
                    current.disabled_at = utcnow()
                    current.disabled_by_user_id = owner_id
                    # The partial unique index is an additional invariant. Flush the
                    # old version first so ORM statement ordering cannot transiently
                    # produce two active rows inside this serialized cutover.
                    await session.flush()
                logo.status = "active"
                logo.detected_media_type = processed.detected_media_type
                logo.original_storage_key = original_key
                logo.display_storage_key = display_key
                logo.byte_size = processed.byte_size
                logo.width = processed.width
                logo.height = processed.height
                logo.content_sha256 = digest
                operation.status = "activated"
                operation.result_code = "CATALOGUE_LOGO_ACTIVATED"
                operation.failure_code = None
                operation.retryable = True
                operation.execution_token = None
                operation.processing_lease_expires_at = None
                operation.activated_at = utcnow()
                audit(
                    session,
                    action="catalogue.logo_activated",
                    actor_user_id=owner_id,
                    target_user_id=None,
                    resource_type="catalogue_logo_operation",
                    resource_id=operation.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={
                        "target_kind": logo.target_kind,
                        "target_key": logo.target_key,
                        "locale_scope": logo.locale_scope,
                        "logo_id": str(logo.id),
                    },
                )
    except SQLAlchemyError:
        await session.rollback()
        failed = await _record_failure(
            session,
            operation_id,
            code="CATALOGUE_LOGO_ACTIVATION_TRANSACTION_FAILED",
            retryable=True,
            execution_token=execution_token,
        )
        if failed.status == "failed":
            await _reconcile_operation_storage(session, storage, operation_id)
        return _operation(failed)
    if stale:
        await _reconcile_operation_storage(session, storage, operation_id)
        refreshed = await session.get(CatalogueLogoOperation, operation_id)
        return _operation(refreshed or operation)
    return _operation(await _verify_activation(session, storage, operation_id))


@router.post("/operations/{operation_id}/retry-verification", response_model=LogoOperationResponse)
async def retry_logo_verification(
    operation_id: UUID,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> LogoOperationResponse:
    owner_id = auth.user.id
    operation = await session.get(CatalogueLogoOperation, operation_id)
    if operation is None or operation.owner_user_id != owner_id:
        raise auth_error("CATALOGUE_LOGO_OPERATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if operation.status not in {"activated", "succeeded_preview_unavailable", "succeeded"}:
        raise auth_error("CATALOGUE_LOGO_VERIFICATION_RETRY_INVALID", status.HTTP_409_CONFLICT)
    if operation.status == "succeeded":
        return _operation(operation)
    await session.rollback()
    return _operation(await _verify_activation(session, storage, operation_id))


@router.post("/targets/{target_kind}/{target_key}/clear", response_model=LogoOperationResponse)
async def clear_logo_target(
    target_kind: LogoTargetKind,
    target_key: str,
    payload: LogoClearRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> LogoOperationResponse:
    owner_id = auth.user.id
    locale = requested_locale(request, auth.user.preferred_locale)
    if target_kind != "manufacturer_group":
        try:
            target_key = str(UUID(target_key))
        except ValueError as exc:
            raise auth_error("CATALOGUE_LOGO_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc
    fingerprint = _request_fingerprint(
        "clear",
        {
            "target_kind": target_kind,
            "target_key": target_key,
            **payload.model_dump(mode="json"),
        },
    )
    try:
        async with session.begin():
            await _lock_target(session, target_kind, target_key)
            operation = await session.scalar(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.owner_user_id == owner_id,
                    CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
                )
            )
            if operation is not None:
                if operation.request_fingerprint != fingerprint:
                    raise auth_error(
                        "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
                    )
            else:
                await _validate_target(session, target_kind, target_key, locale)
                current = await _active_logo(
                    session,
                    target_kind,
                    target_key,
                    locale_scope=payload.locale_scope,
                    for_update=True,
                )
                if (current.id if current else None) != payload.expected_active_logo_id:
                    raise auth_error("CATALOGUE_LOGO_ACTIVE_STALE", status.HTTP_409_CONFLICT)
                latest_clear = await _latest_clear_operation(
                    session, target_kind, target_key, payload.locale_scope
                )
                # CURRENT_TIMESTAMP is transaction-start time, which can predate
                # waiting for this lock. Keep clear generations strictly ordered
                # even if the database wall clock moves backwards.
                clear_clock = func.clock_timestamp()
                if latest_clear is not None:
                    clear_clock = func.greatest(
                        clear_clock, latest_clear.created_at + timedelta(microseconds=1)
                    )
                now = cast(datetime, await session.scalar(select(clear_clock)))
                operation = CatalogueLogoOperation(
                    id=uuid4(),
                    owner_user_id=owner_id,
                    idempotency_key=payload.idempotency_key,
                    operation_kind="clear",
                    request_fingerprint=fingerprint,
                    target_kind=target_kind,
                    target_key=target_key,
                    locale_scope=payload.locale_scope,
                    logo_id=current.id if current else None,
                    expected_active_logo_id=payload.expected_active_logo_id,
                    expected_content_sha256=None,
                    status="succeeded",
                    result_code="CATALOGUE_LOGO_CLEARED",
                    verified_at=now,
                    completed_at=now,
                    created_at=now,
                )
                if current is not None:
                    current.status = "disabled"
                    current.disabled_at = now
                    current.disabled_by_user_id = owner_id
                session.add(operation)
                audit(
                    session,
                    action="catalogue.logo_cleared",
                    actor_user_id=owner_id,
                    target_user_id=None,
                    resource_type="catalogue_logo_operation",
                    resource_id=operation.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={
                        "target_kind": target_kind,
                        "target_key": target_key,
                        "locale_scope": payload.locale_scope,
                        "logo_id": str(current.id) if current else None,
                    },
                )
                await session.flush()
    except IntegrityError:
        await session.rollback()
        operation = await session.scalar(
            select(CatalogueLogoOperation).where(
                CatalogueLogoOperation.owner_user_id == owner_id,
                CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
            )
        )
        if operation is None or operation.request_fingerprint != fingerprint:
            raise auth_error(
                "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
            ) from None
    return _operation(operation)


@router.post("/{logo_id}/disable", response_model=LogoOperationResponse)
async def disable_logo(
    logo_id: UUID,
    payload: LogoDisableRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> LogoOperationResponse:
    owner_id = auth.user.id
    if payload.expected_active_logo_id != logo_id:
        raise auth_error("CATALOGUE_LOGO_DISABLE_STALE", status.HTTP_409_CONFLICT)
    fingerprint = _request_fingerprint(
        "disable",
        {
            "logo_id": str(logo_id),
            "expected_active_logo_id": str(payload.expected_active_logo_id),
            "idempotency_key": str(payload.idempotency_key),
        },
    )
    existing = await session.scalar(
        select(CatalogueLogoOperation).where(
            CatalogueLogoOperation.owner_user_id == owner_id,
            CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
        )
    )
    if existing is not None:
        if existing.request_fingerprint != fingerprint:
            raise auth_error("CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT)
        return _operation(existing)
    await session.rollback()
    try:
        async with session.begin():
            logo = await session.get(CatalogueLogo, logo_id)
            if logo is None:
                raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            await _lock_target(session, logo.target_kind, logo.target_key)
            existing = await session.scalar(
                select(CatalogueLogoOperation).where(
                    CatalogueLogoOperation.owner_user_id == owner_id,
                    CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
                )
            )
            if existing is not None:
                if existing.request_fingerprint != fingerprint:
                    raise auth_error(
                        "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
                    )
                operation = existing
            else:
                logo = await session.scalar(
                    select(CatalogueLogo).where(CatalogueLogo.id == logo_id).with_for_update()
                )
                if logo is None:
                    raise auth_error("CATALOGUE_LOGO_NOT_FOUND", status.HTTP_404_NOT_FOUND)
                current = await _active_logo(
                    session,
                    logo.target_kind,
                    logo.target_key,
                    locale_scope=logo.locale_scope,
                    for_update=True,
                )
                now = utcnow()
                operation = CatalogueLogoOperation(
                    id=uuid4(),
                    owner_user_id=owner_id,
                    idempotency_key=payload.idempotency_key,
                    operation_kind="disable",
                    request_fingerprint=fingerprint,
                    target_kind=logo.target_kind,
                    target_key=logo.target_key,
                    locale_scope=logo.locale_scope,
                    logo_id=logo.id,
                    expected_active_logo_id=logo.id,
                    expected_content_sha256=None,
                    status="succeeded",
                    completed_at=now,
                )
                if current is not None and current.id == logo.id:
                    logo.status = "disabled"
                    logo.disabled_at = now
                    logo.disabled_by_user_id = owner_id
                    operation.result_code = "CATALOGUE_LOGO_DISABLED"
                    operation.verified_at = now
                    audit(
                        session,
                        action="catalogue.logo_disabled",
                        actor_user_id=owner_id,
                        target_user_id=None,
                        resource_type="catalogue_logo_operation",
                        resource_id=operation.id,
                        request_id=getattr(request.state, "request_id", None),
                        metadata={"logo_id": str(logo.id), "locale_scope": logo.locale_scope},
                    )
                elif current is None and logo.status == "disabled":
                    operation.result_code = "CATALOGUE_LOGO_ALREADY_DISABLED"
                    operation.verified_at = now
                else:
                    operation.status = "stale"
                    operation.result_code = "CATALOGUE_LOGO_DISABLE_STALE"
                    operation.failure_code = "CATALOGUE_LOGO_DISABLE_STALE"
                session.add(operation)
                await session.flush()
    except IntegrityError:
        await session.rollback()
        operation = await session.scalar(
            select(CatalogueLogoOperation).where(
                CatalogueLogoOperation.owner_user_id == owner_id,
                CatalogueLogoOperation.idempotency_key == payload.idempotency_key,
            )
        )
        if operation is None or operation.request_fingerprint != fingerprint:
            raise auth_error(
                "CATALOGUE_LOGO_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
            ) from None
    return _operation(operation)
