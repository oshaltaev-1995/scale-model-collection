"""Collector Catalogue proposal and narrow reviewer APIs."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth, ReviewerUnsafeAuth
from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_contributions import (
    ContributionCreate,
    ContributionDomainError,
    approve_contribution,
    create_contribution,
    likely_catalogue_matches,
    reject_contribution,
    withdraw_contribution,
)
from scale_model_collection.models import (
    CatalogueContribution,
    CatalogueContributionStatus,
)

contributor_router = APIRouter(
    prefix="/api/v1/catalogue-contributions", tags=["catalogue-contributions"]
)
reviewer_router = APIRouter(
    prefix="/api/v1/catalogue-contribution-reviews", tags=["catalogue-contributions"]
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReviewDecision(StrictRequest):
    review_note: str | None = Field(default=None, max_length=1000)

    @field_validator("review_note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class RejectionDecision(StrictRequest):
    review_note: str = Field(min_length=1, max_length=1000)

    @field_validator("review_note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("review note must not be blank")
        return cleaned


class LikelyMatchResponse(BaseModel):
    id: UUID
    manufacturer: str
    name: str
    scale: str | None
    article_number: str | None
    issue_number: str | None


class CatalogueContributionResponse(BaseModel):
    id: UUID
    contributor_user_id: UUID
    contribution_type: Literal["missing_item", "missing_series", "correction"]
    target_catalogue_item_id: UUID | None
    proposed: dict[str, object]
    target_snapshot: dict[str, object] | None
    explanation: str
    evidence_url: str | None
    evidence_reference: str | None
    status: Literal["pending", "approved", "rejected", "withdrawn"]
    reviewer_user_id: UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    resulting_catalogue_item_id: UUID | None
    resulting_catalogue_series_id: UUID | None
    created_at: datetime
    updated_at: datetime
    likely_matches: list[LikelyMatchResponse] = Field(default_factory=list)


class CatalogueContributionPage(BaseModel):
    items: list[CatalogueContributionResponse]
    page: int
    page_size: int
    total: int


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _domain_error(error: ContributionDomainError) -> HTTPException:
    code = str(error)
    if code in {"CATALOGUE_ITEM_NOT_FOUND", "CATALOGUE_CONTRIBUTION_NOT_FOUND"}:
        return auth_error(code, status.HTTP_404_NOT_FOUND)
    if code in {
        "CATALOGUE_CONTRIBUTION_DUPLICATE",
        "CATALOGUE_CONTRIBUTION_NOT_PENDING",
        "CATALOGUE_CONTRIBUTION_STALE",
        "CATALOGUE_CONTRIBUTION_TARGET_UNAVAILABLE",
        "CATALOGUE_CONTRIBUTION_TARGET_MERGED",
    }:
        return auth_error(code, status.HTTP_409_CONFLICT)
    if code == "CATALOGUE_CONTRIBUTION_SELF_REVIEW":
        return auth_error(code, status.HTTP_403_FORBIDDEN)
    return auth_error(code, status.HTTP_422_UNPROCESSABLE_CONTENT)


async def _response(
    session: DBSession,
    row: CatalogueContribution,
    *,
    include_matches: bool = False,
) -> CatalogueContributionResponse:
    matches: list[LikelyMatchResponse] = []
    if include_matches and row.contribution_type == "missing_item":
        matches = [
            LikelyMatchResponse(
                id=item.id,
                manufacturer=manufacturer.name,
                name=item.name,
                scale=scale.display_name if scale else None,
                article_number=item.article_number,
                issue_number=item.issue_number,
            )
            for item, manufacturer, scale in await likely_catalogue_matches(
                session, row.proposed_payload_json
            )
        ]
    return CatalogueContributionResponse(
        id=row.id,
        contributor_user_id=row.contributor_user_id,
        contribution_type=row.contribution_type,
        target_catalogue_item_id=row.target_catalogue_item_id,
        proposed=row.proposed_payload_json,
        target_snapshot=row.target_snapshot_json,
        explanation=row.explanation,
        evidence_url=row.evidence_url,
        evidence_reference=row.evidence_reference,
        status=row.status,
        reviewer_user_id=row.reviewer_user_id,
        reviewed_at=row.reviewed_at,
        review_note=row.review_note,
        resulting_catalogue_item_id=row.resulting_catalogue_item_id,
        resulting_catalogue_series_id=row.resulting_catalogue_series_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
        likely_matches=matches,
    )


@contributor_router.post("", status_code=status.HTTP_201_CREATED)
async def submit_contribution(
    payload: ContributionCreate,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    try:
        async with session.begin():
            row = await create_contribution(
                session,
                contributor_user_id=auth.user.id,
                payload=payload,
            )
            audit(
                session,
                action="catalogue.contribution_submitted",
                target_user_id=auth.user.id,
                resource_type="catalogue_contribution",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except ContributionDomainError as exc:
        raise _domain_error(exc) from exc
    return await _response(session, row, include_matches=True)


@contributor_router.get("", response_model=CatalogueContributionPage)
async def list_my_contributions(
    auth: CurrentAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> CatalogueContributionPage:
    predicate = CatalogueContribution.contributor_user_id == auth.user.id
    total = int(await session.scalar(select(func.count()).where(predicate)) or 0)
    rows = list(
        await session.scalars(
            select(CatalogueContribution)
            .where(predicate)
            .order_by(CatalogueContribution.created_at.desc(), CatalogueContribution.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return CatalogueContributionPage(
        items=[await _response(session, row, include_matches=True) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@contributor_router.get("/{contribution_id}")
async def get_my_contribution(
    contribution_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    row = await session.scalar(
        select(CatalogueContribution).where(
            CatalogueContribution.id == contribution_id,
            CatalogueContribution.contributor_user_id == auth.user.id,
        )
    )
    if row is None:
        raise auth_error("CATALOGUE_CONTRIBUTION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _response(session, row, include_matches=True)


@contributor_router.post("/{contribution_id}/withdraw")
async def withdraw_my_contribution(
    contribution_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    try:
        async with session.begin():
            row = await withdraw_contribution(
                session,
                contribution_id=contribution_id,
                contributor_user_id=auth.user.id,
            )
            audit(
                session,
                action="catalogue.contribution_withdrawn",
                target_user_id=auth.user.id,
                resource_type="catalogue_contribution",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except ContributionDomainError as exc:
        raise _domain_error(exc) from exc
    return await _response(session, row)


@reviewer_router.get("", response_model=CatalogueContributionPage)
async def list_pending_contributions(
    _auth: ReviewerAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> CatalogueContributionPage:
    predicate = CatalogueContribution.status == CatalogueContributionStatus.PENDING
    total = int(await session.scalar(select(func.count()).where(predicate)) or 0)
    rows = list(
        await session.scalars(
            select(CatalogueContribution)
            .where(predicate)
            .order_by(CatalogueContribution.created_at, CatalogueContribution.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return CatalogueContributionPage(
        items=[await _response(session, row, include_matches=True) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@reviewer_router.get("/{contribution_id}")
async def get_contribution_for_review(
    contribution_id: UUID,
    _auth: ReviewerAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    row = await session.get(CatalogueContribution, contribution_id)
    if row is None:
        raise auth_error("CATALOGUE_CONTRIBUTION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _response(session, row, include_matches=True)


@reviewer_router.post("/{contribution_id}/approve")
async def approve_catalogue_contribution(
    contribution_id: UUID,
    payload: ReviewDecision,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    try:
        async with session.begin():
            row = await approve_contribution(
                session,
                contribution_id=contribution_id,
                reviewer_user_id=auth.user.id,
                review_note=payload.review_note,
            )
            audit(
                session,
                action="catalogue.contribution_approved",
                target_user_id=row.contributor_user_id,
                resource_type="catalogue_contribution",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except ContributionDomainError as exc:
        raise _domain_error(exc) from exc
    except IntegrityError as exc:
        raise auth_error("CATALOGUE_CONTRIBUTION_CONFLICT", status.HTTP_409_CONFLICT) from exc
    return await _response(session, row)


@reviewer_router.post("/{contribution_id}/reject")
async def reject_catalogue_contribution(
    contribution_id: UUID,
    payload: RejectionDecision,
    request: Request,
    auth: ReviewerUnsafeAuth,
    session: DBSession,
) -> CatalogueContributionResponse:
    try:
        async with session.begin():
            row = await reject_contribution(
                session,
                contribution_id=contribution_id,
                reviewer_user_id=auth.user.id,
                review_note=payload.review_note,
            )
            audit(
                session,
                action="catalogue.contribution_rejected",
                target_user_id=row.contributor_user_id,
                resource_type="catalogue_contribution",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except ContributionDomainError as exc:
        raise _domain_error(exc) from exc
    return await _response(session, row)
