"""P4.1 explicit opt-in public identity API."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Path, Request, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.models import PublicProfile, PublicProfileStatus, User, UserStatus
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_BIO_MAX_LENGTH,
    PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH,
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PUBLIC_PROFILE_INTEREST_MAX_COUNT,
    PUBLIC_PROFILE_LINK_MAX_COUNT,
    PUBLIC_PROFILE_LOCATION_MAX_LENGTH,
    PublicProfileValidationError,
    clean_profile_interests,
    clean_profile_links,
    clean_profile_text,
    normalize_public_handle,
)

owner_router = APIRouter(prefix="/api/v1/public-profile", tags=["public-profile"])
public_router = APIRouter(prefix="/api/v1/public-profiles", tags=["public-profile"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PublicLink(StrictRequest):
    label: str = Field(min_length=1, max_length=40)
    url: str = Field(min_length=1, max_length=2048)


class PublicProfileCreate(StrictRequest):
    handle: str = Field(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)
    display_name: str = Field(min_length=1, max_length=PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH)
    bio: str | None = Field(default=None, max_length=PUBLIC_PROFILE_BIO_MAX_LENGTH)
    location: str | None = Field(default=None, max_length=PUBLIC_PROFILE_LOCATION_MAX_LENGTH)
    interests: list[str] = Field(default_factory=list, max_length=PUBLIC_PROFILE_INTEREST_MAX_COUNT)
    links: list[PublicLink] = Field(default_factory=list, max_length=PUBLIC_PROFILE_LINK_MAX_COUNT)


class PublicProfileUpdate(StrictRequest):
    expected_updated_at: datetime
    display_name: str = Field(
        default="", min_length=1, max_length=PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH
    )
    bio: str | None = Field(default=None, max_length=PUBLIC_PROFILE_BIO_MAX_LENGTH)
    location: str | None = Field(default=None, max_length=PUBLIC_PROFILE_LOCATION_MAX_LENGTH)
    interests: list[str] = Field(default_factory=list, max_length=PUBLIC_PROFILE_INTEREST_MAX_COUNT)
    links: list[PublicLink] = Field(default_factory=list, max_length=PUBLIC_PROFILE_LINK_MAX_COUNT)
    active: bool = False

    @model_validator(mode="after")
    def require_change(self) -> PublicProfileUpdate:
        if not (self.model_fields_set - {"expected_updated_at"}):
            raise ValueError("at least one profile field is required")
        return self


class PublicLinkResponse(BaseModel):
    label: str
    url: str


class PublicProfileResponse(BaseModel):
    handle: str
    display_name: str
    bio: str | None
    location: str | None
    interests: list[str]
    links: list[PublicLinkResponse]
    joined_at: datetime


class OwnerPublicProfileResponse(PublicProfileResponse):
    status: Literal["active", "inactive"]
    updated_at: datetime


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _validation_error(error: PublicProfileValidationError) -> Exception:
    return auth_error(error.code, status.HTTP_422_UNPROCESSABLE_CONTENT)


def _links_payload(values: list[PublicLink]) -> list[dict[str, str]]:
    return [{"label": value.label, "url": value.url} for value in values]


def _creation_conflict_code(error: IntegrityError) -> str:
    constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    if constraint == "uq_public_profiles_owner":
        return "PUBLIC_PROFILE_ALREADY_EXISTS"
    return "PUBLIC_PROFILE_HANDLE_TAKEN"


def _public_response(row: PublicProfile) -> PublicProfileResponse:
    return PublicProfileResponse(
        handle=row.handle,
        display_name=row.display_name,
        bio=row.bio,
        location=row.location,
        interests=list(row.interests_json),
        links=[PublicLinkResponse.model_validate(value) for value in row.links_json],
        joined_at=row.created_at,
    )


def _owner_response(row: PublicProfile) -> OwnerPublicProfileResponse:
    return OwnerPublicProfileResponse(
        **_public_response(row).model_dump(), status=row.status, updated_at=row.updated_at
    )


async def _owned_profile(
    session: DBSession, owner_user_id: UUID, *, lock: bool = False
) -> PublicProfile | None:
    statement = select(PublicProfile).where(PublicProfile.owner_user_id == owner_user_id)
    if lock:
        statement = statement.with_for_update()
    return cast(PublicProfile | None, await session.scalar(statement))


@owner_router.get("", response_model=OwnerPublicProfileResponse)
async def get_own_public_profile(
    auth: CurrentAuth, session: DBSession
) -> OwnerPublicProfileResponse:
    row = await _owned_profile(session, auth.user.id)
    if row is None:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return _owner_response(row)


@owner_router.post(
    "", response_model=OwnerPublicProfileResponse, status_code=status.HTTP_201_CREATED
)
async def create_public_profile(
    payload: PublicProfileCreate, request: Request, auth: UnsafeAuth, session: DBSession
) -> OwnerPublicProfileResponse:
    try:
        handle, normalized_handle = normalize_public_handle(payload.handle)
        display_name = clean_profile_text(
            payload.display_name,
            maximum_length=PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH,
            required=True,
            error_code="PUBLIC_PROFILE_DISPLAY_NAME_INVALID",
        )
        bio = clean_profile_text(
            payload.bio,
            maximum_length=PUBLIC_PROFILE_BIO_MAX_LENGTH,
            allow_newlines=True,
            error_code="PUBLIC_PROFILE_BIO_INVALID",
        )
        location = clean_profile_text(
            payload.location,
            maximum_length=PUBLIC_PROFILE_LOCATION_MAX_LENGTH,
            error_code="PUBLIC_PROFILE_LOCATION_INVALID",
        )
        interests = clean_profile_interests(payload.interests)
        links = clean_profile_links(_links_payload(payload.links))
    except PublicProfileValidationError as error:
        raise _validation_error(error) from error
    if display_name is None:
        raise auth_error(
            "PUBLIC_PROFILE_DISPLAY_NAME_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        )
    try:
        async with session.begin():
            if await _owned_profile(session, auth.user.id, lock=True) is not None:
                raise auth_error("PUBLIC_PROFILE_ALREADY_EXISTS", status.HTTP_409_CONFLICT)
            row = PublicProfile(
                owner_user_id=auth.user.id,
                handle=handle,
                normalized_handle=normalized_handle,
                display_name=display_name,
                bio=bio,
                location=location,
                interests_json=interests,
                links_json=links,
                status=PublicProfileStatus.ACTIVE,
            )
            session.add(row)
            await session.flush()
            audit(
                session,
                action="public_profile.created",
                target_user_id=auth.user.id,
                resource_type="public_profile",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except IntegrityError as error:
        raise auth_error(_creation_conflict_code(error), status.HTTP_409_CONFLICT) from error
    return _owner_response(row)


@owner_router.patch("", response_model=OwnerPublicProfileResponse)
async def update_public_profile(
    payload: PublicProfileUpdate, request: Request, auth: UnsafeAuth, session: DBSession
) -> OwnerPublicProfileResponse:
    try:
        async with session.begin():
            row = await _owned_profile(session, auth.user.id, lock=True)
            if row is None:
                raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            if row.updated_at != payload.expected_updated_at:
                raise auth_error("PUBLIC_PROFILE_STALE", status.HTTP_409_CONFLICT)
            fields = payload.model_fields_set
            if "display_name" in fields:
                row.display_name = (
                    clean_profile_text(
                        payload.display_name,
                        maximum_length=PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH,
                        required=True,
                        error_code="PUBLIC_PROFILE_DISPLAY_NAME_INVALID",
                    )
                    or ""
                )
            if "bio" in fields:
                row.bio = clean_profile_text(
                    payload.bio,
                    maximum_length=PUBLIC_PROFILE_BIO_MAX_LENGTH,
                    allow_newlines=True,
                    error_code="PUBLIC_PROFILE_BIO_INVALID",
                )
            if "location" in fields:
                row.location = clean_profile_text(
                    payload.location,
                    maximum_length=PUBLIC_PROFILE_LOCATION_MAX_LENGTH,
                    error_code="PUBLIC_PROFILE_LOCATION_INVALID",
                )
            if "interests" in fields:
                row.interests_json = clean_profile_interests(payload.interests)
            if "links" in fields:
                row.links_json = clean_profile_links(_links_payload(payload.links))
            if "active" in fields:
                row.status = (
                    PublicProfileStatus.ACTIVE if payload.active else PublicProfileStatus.INACTIVE
                )
            await session.flush()
            audit(
                session,
                action=(
                    "public_profile.activated"
                    if "active" in fields and payload.active
                    else "public_profile.deactivated"
                    if "active" in fields
                    else "public_profile.updated"
                ),
                target_user_id=auth.user.id,
                resource_type="public_profile",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except PublicProfileValidationError as error:
        raise _validation_error(error) from error
    return _owner_response(row)


@public_router.get("/{handle}", response_model=PublicProfileResponse)
async def get_public_profile(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    session: DBSession,
) -> PublicProfileResponse:
    try:
        _, normalized_handle = normalize_public_handle(handle)
    except PublicProfileValidationError as error:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    row = await session.scalar(
        select(PublicProfile)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.normalized_handle == normalized_handle,
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    if row is None:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return _public_response(row)
