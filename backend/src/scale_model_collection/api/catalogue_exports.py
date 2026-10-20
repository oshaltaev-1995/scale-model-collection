"""Owner-only exports of bounded Catalogue review materials."""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_material_export import (
    CatalogueMaterialExportError,
    build_catalogue_material_export,
    cleanup_catalogue_material_export,
)
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/catalogue/exports", tags=["catalogue-exports"])


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _request_id(request: Request) -> str | None:
    value = getattr(request.state, "request_id", None)
    return str(value) if value is not None else None


def _export_error(exc: CatalogueMaterialExportError) -> HTTPException:
    statuses = {
        "CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN": status.HTTP_404_NOT_FOUND,
        "CATALOGUE_MATERIAL_EXPORT_SCOPE_EMPTY": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_SCOPE_INCOMPLETE": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_ITEM_LIMIT": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MATERIAL_EXPORT_MEDIA_INCOMPLETE": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_DERIVATIVE_MISSING": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_ORIGINAL_INTEGRITY": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_DERIVATIVE_INTEGRITY": status.HTTP_409_CONFLICT,
        "CATALOGUE_MATERIAL_EXPORT_SELECTION_INTEGRITY": status.HTTP_409_CONFLICT,
    }
    return auth_error(exc.code, statuses.get(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT))


@router.get("/materials", response_class=FileResponse)
async def export_catalogue_materials(
    request: Request,
    auth: OwnerAdminAuth,
    session: DBSession,
    storage: Storage,
    scope_kind: Literal["series", "presentation_group", "manufacturer"] = Query(),
    scope_key: str = Query(min_length=1, max_length=200),
    derivative_kind: Literal["thumbnail", "gallery", "detail"] = Query(default="detail"),
) -> FileResponse:
    try:
        artifact = await build_catalogue_material_export(
            session,
            storage,
            scope_kind=scope_kind,
            scope_key=scope_key,
            derivative_kind=derivative_kind,
        )
    except CatalogueMaterialExportError as exc:
        raise _export_error(exc) from exc
    except (StorageError, OSError) as exc:
        raise auth_error(
            "CATALOGUE_MATERIAL_EXPORT_STORAGE_UNAVAILABLE",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    try:
        audit(
            session,
            action="catalogue.material_exported",
            target_user_id=None,
            resource_type="catalogue_material_export",
            resource_id=None,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
            metadata={
                "scope_kind": scope_kind,
                "scope_key": scope_key,
                "derivative_kind": derivative_kind,
                "item_count": artifact.item_count,
                "selected_item_count": artifact.selected_item_count,
            },
        )
        await session.commit()
    except BaseException:
        await asyncio.to_thread(cleanup_catalogue_material_export, artifact)
        raise

    return FileResponse(
        artifact.archive_path,
        media_type="application/zip",
        filename=artifact.download_filename,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
        background=BackgroundTask(cleanup_catalogue_material_export, artifact),
    )
