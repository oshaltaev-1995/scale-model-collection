"""Authenticated private reporting boundary for public discussion content."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.community_abuse import CommunityRateLimitedError
from scale_model_collection.discussion_reports import (
    REPORT_DETAILS_MAX_LENGTH,
    REPORT_STATE_MAX_COMMENTS,
    ReportSelfTargetError,
    ReportTargetUnavailableError,
    ReportValidationError,
    report_comment,
    reported_comment_ids,
)
from scale_model_collection.models import DiscussionReportReason

state_router = APIRouter(prefix="/api/v1/discussion-reports", tags=["discussion-reports"])
comment_router = APIRouter(prefix="/api/v1/comments", tags=["discussion-reports"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DiscussionReportCreate(StrictRequest):
    reason: DiscussionReportReason
    details: str | None = Field(default=None, max_length=REPORT_DETAILS_MAX_LENGTH)


class DiscussionReportCreateResponse(BaseModel):
    reported: bool


class DiscussionReportStateResponse(BaseModel):
    reported_comment_ids: list[UUID]


def _parsed_uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error


@state_router.get("/state", response_model=DiscussionReportStateResponse)
async def get_discussion_report_state(
    comment_ids: Annotated[
        list[UUID],
        Query(min_length=1, max_length=REPORT_STATE_MAX_COMMENTS),
    ],
    auth: CurrentAuth,
    session: DBSession,
) -> DiscussionReportStateResponse:
    try:
        ids = await reported_comment_ids(
            session,
            reporter_user_id=auth.user.id,
            comment_ids=comment_ids,
        )
    except ReportValidationError as error:
        raise auth_error(
            "DISCUSSION_REPORT_STATE_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    return DiscussionReportStateResponse(reported_comment_ids=ids)


@comment_router.post(
    "/{comment_id}/reports",
    response_model=DiscussionReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_discussion_report(
    payload: DiscussionReportCreate,
    request: Request,
    comment_id: Annotated[str, Path(min_length=1, max_length=64)],
    auth: UnsafeAuth,
    session: DBSession,
) -> DiscussionReportCreateResponse:
    try:
        async with session.begin():
            result = await report_comment(
                session,
                reporter_user_id=auth.user.id,
                comment_id=_parsed_uuid(comment_id),
                reason=payload.reason,
                details=payload.details,
            )
            if result.created and result.report_id is not None:
                audit(
                    session,
                    action="discussion_report.created",
                    actor_user_id=auth.user.id,
                    target_user_id=auth.user.id,
                    resource_type="discussion_report",
                    resource_id=result.report_id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={
                        "reported_comment_id": comment_id,
                    },
                )
    except ReportTargetUnavailableError as error:
        raise auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    except ReportSelfTargetError as error:
        raise auth_error("DISCUSSION_REPORT_SELF_NOT_ALLOWED", status.HTTP_409_CONFLICT) from error
    except ReportValidationError as error:
        raise auth_error(
            "DISCUSSION_REPORT_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error
    except CommunityRateLimitedError as error:
        raise auth_error(
            "RATE_LIMITED",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=error.retry_after_seconds,
        ) from error
    return DiscussionReportCreateResponse(reported=True)
