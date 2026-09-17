"""Private community moderation capability and queue API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.api.moderation_auth import (
    CommunityModeratorAuth,
    CommunityModeratorUnsafeAuth,
)
from scale_model_collection.auth import CurrentAuth, DBSession, audit, auth_error
from scale_model_collection.models import (
    DiscussionReportReason,
    DiscussionReportResolutionOutcome,
)
from scale_model_collection.moderation import can_moderate_community
from scale_model_collection.moderation_queue import (
    MODERATOR_NOTE_MAX_LENGTH,
    ModerationReportEntry,
    ModerationReportNotFoundError,
    ModerationTargetNotActionableError,
    ModerationValidationError,
    get_moderation_report,
    list_moderation_reports,
    resolve_moderation_report,
)

router = APIRouter(prefix="/api/v1/moderation", tags=["moderation"])


class ModerationCapabilitiesResponse(BaseModel):
    can_moderate_community: bool


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModerationAuthorResponse(BaseModel):
    handle: str
    display_name: str


class ModerationCurrentTargetResponse(BaseModel):
    state: Literal["available", "unavailable", "moderation_removed"]
    kind: Literal["root", "reply"] | None
    body: str | None
    edited_at: datetime | None
    author: ModerationAuthorResponse | None
    item_name: str | None
    item_route: str | None


class ModerationResolutionResponse(BaseModel):
    outcome: DiscussionReportResolutionOutcome
    note: str | None
    created_at: datetime


class ModerationReportResponse(BaseModel):
    id: UUID
    reason: DiscussionReportReason
    details: str | None
    reported_body_snapshot: str
    reported_at: datetime
    reporter_present: bool
    current_target: ModerationCurrentTargetResponse
    resolution: ModerationResolutionResponse | None
    can_remove_content: bool


class ModerationReportPageResponse(BaseModel):
    reports: list[ModerationReportResponse]
    page: int
    page_size: int
    total: int


class ModerationResolveRequest(StrictRequest):
    outcome: DiscussionReportResolutionOutcome
    note: str | None = Field(default=None, max_length=MODERATOR_NOTE_MAX_LENGTH)


@router.get("/capabilities", response_model=ModerationCapabilitiesResponse)
async def get_moderation_capabilities(auth: CurrentAuth) -> ModerationCapabilitiesResponse:
    return ModerationCapabilitiesResponse(can_moderate_community=can_moderate_community(auth.user))


def _report_response(entry: ModerationReportEntry) -> ModerationReportResponse:
    target = entry.current_target
    return ModerationReportResponse(
        id=entry.report.id,
        reason=DiscussionReportReason(entry.report.reason),
        details=entry.report.details,
        reported_body_snapshot=entry.report.reported_body_snapshot,
        reported_at=entry.report.created_at,
        reporter_present=entry.reporter_present,
        current_target=ModerationCurrentTargetResponse(
            state=target.state,
            kind=target.kind,
            body=target.body,
            edited_at=target.edited_at,
            author=(
                ModerationAuthorResponse(
                    handle=target.author.handle,
                    display_name=target.author.display_name,
                )
                if target.author is not None
                else None
            ),
            item_name=target.item_name,
            item_route=target.item_route,
        ),
        resolution=(
            ModerationResolutionResponse(
                outcome=entry.resolution.outcome,
                note=entry.resolution.note,
                created_at=entry.resolution.created_at,
            )
            if entry.resolution is not None
            else None
        ),
        can_remove_content=entry.can_remove_content,
    )


def _parsed_report_id(report_id: str) -> UUID:
    try:
        return UUID(report_id)
    except ValueError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error


@router.get("/reports", response_model=ModerationReportPageResponse)
async def get_moderation_reports(
    _auth: CommunityModeratorAuth,
    session: DBSession,
    queue_status: Annotated[Literal["open", "resolved", "all"], Query(alias="status")] = "open",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ModerationReportPageResponse:
    result = await list_moderation_reports(
        session,
        queue_status=queue_status,
        page=page,
        page_size=page_size,
    )
    return ModerationReportPageResponse(
        reports=[_report_response(entry) for entry in result.reports],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@router.get("/reports/{report_id}", response_model=ModerationReportResponse)
async def get_moderation_report_detail(
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    _auth: CommunityModeratorAuth,
    session: DBSession,
) -> ModerationReportResponse:
    try:
        entry = await get_moderation_report(session, report_id=_parsed_report_id(report_id))
    except ModerationReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    return _report_response(entry)


@router.post("/reports/{report_id}/resolve", response_model=ModerationReportResponse)
async def post_moderation_report_resolution(
    payload: ModerationResolveRequest,
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: CommunityModeratorUnsafeAuth,
    session: DBSession,
) -> ModerationReportResponse:
    try:
        async with session.begin():
            entry, created = await resolve_moderation_report(
                session,
                report_id=_parsed_report_id(report_id),
                moderator_user_id=auth.user.id,
                outcome=payload.outcome,
                note=payload.note,
            )
            if created:
                audit(
                    session,
                    action="discussion_report.resolved",
                    actor_user_id=auth.user.id,
                    target_user_id=auth.user.id,
                    resource_type="discussion_report",
                    resource_id=entry.report.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={"outcome": payload.outcome.value},
                )
    except ModerationReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except ModerationTargetNotActionableError as error:
        raise auth_error("MODERATION_TARGET_NOT_ACTIONABLE", status.HTTP_409_CONFLICT) from error
    except ModerationValidationError as error:
        raise auth_error(
            "MODERATION_RESOLUTION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    return _report_response(entry)
