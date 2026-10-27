"""Reviewer-only Catalogue duplicate discovery, preview, and merge API."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from scale_model_collection.api.catalogue_review_auth import (
    ReviewerAuth,
    ReviewerUnsafeAuth,
)
from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_merges import (
    CatalogueMergeCandidate,
    CatalogueMergeError,
    CatalogueMergePlan,
    build_merge_preview,
    duplicate_candidates,
    execute_catalogue_merge,
)

router = APIRouter(
    prefix="/api/v1/catalogue-merge-reviews",
    tags=["catalogue-merges"],
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MergePair(StrictRequest):
    survivor_item_id: UUID
    duplicate_item_id: UUID


class MergeExecute(MergePair):
    preview_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1, max_length=2000)
    confirmed: Literal[True]

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("merge reason must not be blank")
        return cleaned


class MergeItemResponse(BaseModel):
    id: UUID
    manufacturer: str
    brand: str | None
    series: str | None
    scale: str | None
    name: str
    article_number: str | None
    issue_number: str | None
    prototype_model: str | None
    colour_name: str | None
    release_date: date | None
    aliases: list[str] = Field(default_factory=list)
    merged_into_id: UUID | None = None


class MergeCandidateResponse(BaseModel):
    item: MergeItemResponse
    signals: list[str]


class MergeDifferenceResponse(BaseModel):
    field: str
    survivor: object | None
    duplicate: object | None


class MergeConflictResponse(BaseModel):
    field: str
    code: str


class MergePreviewResponse(BaseModel):
    survivor: MergeItemResponse
    duplicate: MergeItemResponse
    differences: list[MergeDifferenceResponse]
    conflicts: list[MergeConflictResponse]
    affected: dict[str, int]
    actions: dict[str, int]
    preview_sha256: str
    executable: bool


class MergeResultResponse(MergePreviewResponse):
    merge_id: UUID
    reviewer_user_id: UUID
    merged_at: datetime
    reason: str
    canonical_survivor_id: UUID
    already_merged: bool


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _merge_error(error: CatalogueMergeError) -> HTTPException:
    code = str(error)
    if code == "CATALOGUE_MERGE_ITEM_UNAVAILABLE":
        return auth_error(code, status.HTTP_404_NOT_FOUND)
    if code in {
        "CATALOGUE_MERGE_SELF",
        "CATALOGUE_MERGE_REASON_REQUIRED",
    }:
        return auth_error(code, status.HTTP_422_UNPROCESSABLE_CONTENT)
    return auth_error(code, status.HTTP_409_CONFLICT)


def _candidate_response(candidate: CatalogueMergeCandidate) -> MergeCandidateResponse:
    return MergeCandidateResponse(
        item=MergeItemResponse(
            id=candidate.item.id,
            manufacturer=candidate.manufacturer.name,
            brand=candidate.brand.name if candidate.brand else None,
            series=candidate.series.name if candidate.series else None,
            scale=candidate.scale.display_name if candidate.scale else None,
            name=candidate.item.name,
            article_number=candidate.item.article_number,
            issue_number=candidate.item.issue_number,
            prototype_model=candidate.item.prototype_model,
            colour_name=candidate.item.colour_name,
            release_date=candidate.item.release_date,
            aliases=list(candidate.aliases),
            merged_into_id=candidate.item.merged_into_id,
        ),
        signals=list(candidate.signals),
    )


def _item_from_plan(values: dict[str, object]) -> MergeItemResponse:
    aliases = values.get("aliases")
    return MergeItemResponse(
        id=UUID(str(values["id"])),
        manufacturer=str(values["manufacturer"]),
        brand=str(values["brand"]) if values.get("brand") is not None else None,
        series=str(values["series"]) if values.get("series") is not None else None,
        scale=str(values["scale"]) if values.get("scale") is not None else None,
        name=str(values["name"]),
        article_number=(
            str(values["article_number"]) if values.get("article_number") is not None else None
        ),
        issue_number=(
            str(values["issue_number"]) if values.get("issue_number") is not None else None
        ),
        prototype_model=(
            str(values["prototype_model"]) if values.get("prototype_model") is not None else None
        ),
        colour_name=(str(values["colour_name"]) if values.get("colour_name") is not None else None),
        release_date=(
            date.fromisoformat(str(values["release_date"]))
            if values.get("release_date") is not None
            else None
        ),
        aliases=[str(value) for value in aliases] if isinstance(aliases, list) else [],
        merged_into_id=(
            UUID(str(values["merged_into_id"]))
            if values.get("merged_into_id") is not None
            else None
        ),
    )


def _preview_response(plan: CatalogueMergePlan) -> MergePreviewResponse:
    return MergePreviewResponse(
        survivor=_item_from_plan(plan.survivor),
        duplicate=_item_from_plan(plan.duplicate),
        differences=[MergeDifferenceResponse(**value) for value in plan.differences],
        conflicts=[MergeConflictResponse(**value) for value in plan.conflicts],
        affected=plan.affected,
        actions=plan.actions,
        preview_sha256=plan.preview_sha256.hex(),
        executable=plan.executable,
    )


@router.get("/candidates/{catalogue_item_id}")
async def list_duplicate_candidates(
    catalogue_item_id: UUID,
    _auth: ReviewerAuth,
    session: DBSession,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[MergeCandidateResponse]:
    try:
        candidates = await duplicate_candidates(session, item_id=catalogue_item_id, limit=limit)
    except CatalogueMergeError as exc:
        raise _merge_error(exc) from exc
    return [_candidate_response(candidate) for candidate in candidates]


@router.post("/preview")
async def preview_catalogue_merge(
    payload: MergePair,
    _auth: ReviewerUnsafeAuth,
    session: DBSession,
) -> MergePreviewResponse:
    try:
        plan = await build_merge_preview(
            session,
            survivor_item_id=payload.survivor_item_id,
            duplicate_item_id=payload.duplicate_item_id,
        )
    except CatalogueMergeError as exc:
        raise _merge_error(exc) from exc
    return _preview_response(plan)


@router.post("/execute")
async def execute_merge(
    payload: MergeExecute,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> MergeResultResponse:
    try:
        async with session.begin():
            result = await execute_catalogue_merge(
                session,
                survivor_item_id=payload.survivor_item_id,
                duplicate_item_id=payload.duplicate_item_id,
                reviewer_user_id=auth.user.id,
                reason=payload.reason,
                expected_preview_sha256=bytes.fromhex(payload.preview_sha256),
            )
            if not result.already_merged:
                audit(
                    session,
                    action="catalogue.items_merged",
                    target_user_id=auth.user.id,
                    resource_type="catalogue_merge",
                    resource_id=result.merge.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                    metadata={
                        "survivor_item_id": str(result.canonical_survivor_id),
                        "duplicate_item_id": str(payload.duplicate_item_id),
                        "affected": result.plan.affected,
                        "actions": result.plan.actions,
                    },
                )
    except CatalogueMergeError as exc:
        raise _merge_error(exc) from exc
    preview = _preview_response(result.plan)
    return MergeResultResponse(
        **preview.model_dump(),
        merge_id=result.merge.id,
        reviewer_user_id=result.merge.reviewer_user_id,
        merged_at=result.merge.created_at,
        reason=result.merge.reason,
        canonical_survivor_id=result.canonical_survivor_id,
        already_merged=result.already_merged,
    )
