"""Private community moderation capability and queue API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.api.moderation_auth import (
    ModerationAuth,
    ModerationUnsafeAuth,
)
from scale_model_collection.auth import CurrentAuth, DBSession, audit, auth_error
from scale_model_collection.community_abuse import (
    COMMUNITY_RESTRICTION_REASON_MAX_LENGTH,
    CommunityRestrictionConflictError,
    CommunityRestrictionTargetUnavailableError,
    CommunityRestrictionValidationError,
    impose_posting_restriction,
    revoke_posting_restriction,
)
from scale_model_collection.email import ModerationNotice
from scale_model_collection.models import (
    DiscussionReportReason,
    DiscussionReportResolutionOutcome,
)
from scale_model_collection.moderation import can_moderate_community
from scale_model_collection.moderation_email import (
    enqueue_moderation_email,
    enqueue_removal_warning,
)
from scale_model_collection.moderation_queue import (
    MODERATOR_NOTE_MAX_LENGTH,
    ModerationQueueStatus,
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


class ModerationAuthorRestrictionResponse(BaseModel):
    id: UUID
    starts_at: datetime
    expires_at: datetime


class ModerationRestrictionActionResponse(ModerationAuthorRestrictionResponse):
    active: bool
    revoked_at: datetime | None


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
    author_restriction: ModerationAuthorRestrictionResponse | None
    can_restrict_author: bool


class ModerationReportPageResponse(BaseModel):
    reports: list[ModerationReportResponse]
    page: int
    page_size: int
    total: int


class ModerationResolveRequest(StrictRequest):
    outcome: DiscussionReportResolutionOutcome
    note: str | None = Field(default=None, max_length=MODERATOR_NOTE_MAX_LENGTH)


class ModerationRestrictionRequest(StrictRequest):
    duration: Literal["24h", "7d", "30d"]
    reason: str = Field(min_length=1, max_length=COMMUNITY_RESTRICTION_REASON_MAX_LENGTH)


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
        author_restriction=(
            ModerationAuthorRestrictionResponse(
                id=entry.author_restriction.id,
                starts_at=entry.author_restriction.starts_at,
                expires_at=entry.author_restriction.expires_at,
            )
            if entry.author_restriction is not None
            else None
        ),
        can_restrict_author=entry.can_restrict_author,
    )


def _parsed_report_id(report_id: str) -> UUID:
    try:
        return UUID(report_id)
    except ValueError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error


@router.get("/reports", response_model=ModerationReportPageResponse)
async def get_moderation_reports(
    _auth: ModerationAuth,
    session: DBSession,
    queue_status: Annotated[ModerationQueueStatus, Query(alias="status")] = "open",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ModerationReportPageResponse:
    result = await list_moderation_reports(
        session,
        moderator_user_id=_auth.user.id,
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
    _auth: ModerationAuth,
    session: DBSession,
) -> ModerationReportResponse:
    try:
        entry = await get_moderation_report(
            session, report_id=_parsed_report_id(report_id), moderator_user_id=_auth.user.id
        )
    except ModerationReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    return _report_response(entry)


@router.post("/reports/{report_id}/resolve", response_model=ModerationReportResponse)
async def post_moderation_report_resolution(
    payload: ModerationResolveRequest,
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationUnsafeAuth,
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
                if payload.outcome == DiscussionReportResolutionOutcome.CONTENT_REMOVED:
                    await enqueue_removal_warning(session, request.app.state.settings, entry.report)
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


@router.post(
    "/reports/{report_id}/posting-restrictions",
    response_model=ModerationReportResponse,
)
async def post_moderation_posting_restriction(
    payload: ModerationRestrictionRequest,
    request: Request,
    report_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationUnsafeAuth,
    session: DBSession,
) -> ModerationReportResponse:
    parsed_report_id = _parsed_report_id(report_id)
    try:
        async with session.begin():
            result = await impose_posting_restriction(
                session,
                report_id=parsed_report_id,
                moderator_user_id=auth.user.id,
                duration=payload.duration,
                reason=payload.reason,
            )
            await enqueue_moderation_email(
                session,
                request.app.state.settings,
                recipient_id=result.restriction.user_id,
                notice=ModerationNotice.RESTRICTED,
                event_id=result.restriction.id,
            )
            audit(
                session,
                action="community_posting_restriction.imposed",
                actor_user_id=auth.user.id,
                target_user_id=result.restriction.user_id,
                resource_type="community_posting_restriction",
                resource_id=result.restriction.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={
                    "duration": payload.duration,
                    "source_discussion_report_id": report_id,
                },
            )
            entry = await get_moderation_report(
                session,
                moderator_user_id=auth.user.id,
                report_id=parsed_report_id,
            )
    except ModerationReportNotFoundError as error:
        raise auth_error("MODERATION_REPORT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except CommunityRestrictionTargetUnavailableError as error:
        raise auth_error(
            "COMMUNITY_RESTRICTION_TARGET_UNAVAILABLE", status.HTTP_409_CONFLICT
        ) from error
    except CommunityRestrictionConflictError as error:
        raise auth_error("COMMUNITY_RESTRICTION_CONFLICT", status.HTTP_409_CONFLICT) from error
    except CommunityRestrictionValidationError as error:
        raise auth_error(
            "COMMUNITY_RESTRICTION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    return _report_response(entry)


@router.post(
    "/posting-restrictions/{restriction_id}/revoke",
    response_model=ModerationRestrictionActionResponse,
)
async def post_moderation_posting_restriction_revocation(
    request: Request,
    restriction_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: ModerationUnsafeAuth,
    session: DBSession,
) -> ModerationRestrictionActionResponse:
    try:
        parsed_id = UUID(restriction_id)
    except ValueError as error:
        raise auth_error("COMMUNITY_RESTRICTION_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    try:
        async with session.begin():
            result = await revoke_posting_restriction(
                session,
                restriction_id=parsed_id,
                moderator_user_id=auth.user.id,
            )
            if result.changed:
                if (
                    result.restriction.revoked_at
                    and result.restriction.revoked_at < result.restriction.expires_at
                ):
                    await enqueue_moderation_email(
                        session,
                        request.app.state.settings,
                        recipient_id=result.restriction.user_id,
                        notice=ModerationNotice.REVOKED,
                        event_id=result.restriction.id,
                    )
                audit(
                    session,
                    action="community_posting_restriction.revoked",
                    actor_user_id=auth.user.id,
                    target_user_id=result.restriction.user_id,
                    resource_type="community_posting_restriction",
                    resource_id=result.restriction.id,
                    request_id=getattr(request.state, "request_id", None),
                )
    except CommunityRestrictionTargetUnavailableError as error:
        raise auth_error("COMMUNITY_RESTRICTION_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    restriction = result.restriction
    return ModerationRestrictionActionResponse(
        id=restriction.id,
        starts_at=restriction.starts_at,
        expires_at=restriction.expires_at,
        active=False,
        revoked_at=restriction.revoked_at,
    )
