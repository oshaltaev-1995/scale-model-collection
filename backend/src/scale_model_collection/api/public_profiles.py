"""P4.1 explicit opt-in public identity API."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Path, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.auth import (
    CurrentAuth,
    DBSession,
    OptionalAuth,
    UnsafeAuth,
    audit,
    auth_error,
)
from scale_model_collection.legal import (
    PUBLIC_PROFILE_ALLOWED_FIELDS,
    PUBLIC_PROFILE_CONSENT_VERSION,
    public_profile_fields,
)
from scale_model_collection.models import (
    IncomingMessagePolicy,
    PublicProfile,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    latest_public_profile_consent,
    public_profile_consent_is_current,
)
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_BIO_MAX_LENGTH,
    PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH,
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PUBLIC_PROFILE_INTEREST_MAX_COUNT,
    PUBLIC_PROFILE_LINK_MAX_COUNT,
    PUBLIC_PROFILE_LOCATION_MAX_LENGTH,
    PublicProfileValidationError,
    clean_profile_interests,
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


class PublicationConsent(StrictRequest):
    version: Literal["2026-10-17"]
    confirmed: Literal[True]
    fields: list[Literal["handle", "display_name", "bio", "location", "interests", "links"]] = (
        Field(min_length=2, max_length=6)
    )


class PublicProfileCreate(StrictRequest):
    handle: str = Field(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)
    display_name: str = Field(min_length=1, max_length=PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH)
    bio: str | None = Field(default=None, max_length=PUBLIC_PROFILE_BIO_MAX_LENGTH)
    location: str | None = Field(default=None, max_length=PUBLIC_PROFILE_LOCATION_MAX_LENGTH)
    interests: list[str] = Field(default_factory=list, max_length=PUBLIC_PROFILE_INTEREST_MAX_COUNT)
    links: list[PublicLink] = Field(default_factory=list, max_length=PUBLIC_PROFILE_LINK_MAX_COUNT)
    publication_consent: PublicationConsent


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
    directory_discoverable: bool = False
    incoming_message_policy: Literal["people_i_follow", "any_active_profile", "nobody"] = (
        "people_i_follow"
    )
    publication_consent: PublicationConsent | None = None

    @model_validator(mode="after")
    def require_change(self) -> PublicProfileUpdate:
        if not (self.model_fields_set - {"expected_updated_at"}):
            raise ValueError("at least one profile field is required")
        return self


class PublicLinkResponse(BaseModel):
    label: str
    url: str


class PublicProfileResponse(BaseModel):
    can_report: bool = Field(default=True, exclude_if=lambda value: value)
    handle: str
    display_name: str
    bio: str | None
    location: str | None
    interests: list[str]
    links: list[PublicLinkResponse]
    joined_at: datetime


class OwnerPublicProfileResponse(PublicProfileResponse):
    status: Literal["active", "inactive"]
    directory_discoverable: bool
    incoming_message_policy: Literal["people_i_follow", "any_active_profile", "nobody"]
    updated_at: datetime
    publication_consent_version: str | None
    publication_consent_fields: list[str]


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _validation_error(error: PublicProfileValidationError) -> Exception:
    return auth_error(error.code, status.HTTP_422_UNPROCESSABLE_CONTENT)


def _links_payload(values: list[PublicLink]) -> list[dict[str, str]]:
    if values:
        raise auth_error("EXTERNAL_LINK_NOT_ALLOWED", status.HTTP_422_UNPROCESSABLE_CONTENT)
    return []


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
        links=[],
        joined_at=row.created_at,
    )


def _owner_response(
    row: PublicProfile, consent: PublicProfilePublicationConsent | None = None
) -> OwnerPublicProfileResponse:
    required_fields = _required_fields(
        bio=row.bio,
        location=row.location,
        interests=list(row.interests_json),
        links=list(row.links_json),
    )
    consent_is_current = (
        consent is not None
        and consent.action == "grant"
        and consent.document_version == PUBLIC_PROFILE_CONSENT_VERSION
        and required_fields <= set(consent.fields_json)
    )
    return OwnerPublicProfileResponse(
        **_public_response(row).model_dump(exclude={"links"}),
        links=[PublicLinkResponse.model_validate(value) for value in row.links_json],
        status=cast(Literal["active", "inactive"], row.status),
        directory_discoverable=row.directory_discoverable,
        incoming_message_policy=cast(
            Literal["people_i_follow", "any_active_profile", "nobody"],
            row.incoming_message_policy,
        ),
        updated_at=row.updated_at,
        publication_consent_version=(
            consent.document_version if consent is not None and consent_is_current else None
        ),
        publication_consent_fields=(
            list(consent.fields_json) if consent is not None and consent_is_current else []
        ),
    )


async def _owned_profile(
    session: DBSession, owner_user_id: UUID, *, lock: bool = False
) -> PublicProfile | None:
    statement = select(PublicProfile).where(PublicProfile.owner_user_id == owner_user_id)
    if lock:
        statement = statement.with_for_update()
    return cast(PublicProfile | None, await session.scalar(statement))


async def _latest_consent(
    session: DBSession, owner_user_id: UUID, *, lock: bool = False
) -> PublicProfilePublicationConsent | None:
    return await latest_public_profile_consent(session, owner_user_id, lock=lock)


def _required_fields(
    *,
    bio: str | None,
    location: str | None,
    interests: list[str],
    links: list[dict[str, str]],
) -> set[str]:
    return public_profile_fields(bio=bio, location=location, interests=interests, links=links)


def _validate_consent(consent: PublicationConsent, required_fields: set[str]) -> list[str]:
    fields = set(consent.fields)
    if fields != required_fields or not fields <= PUBLIC_PROFILE_ALLOWED_FIELDS:
        raise auth_error(
            "PUBLIC_PROFILE_CONSENT_FIELDS_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        )
    return sorted(fields)


def _grant_consent(
    session: DBSession, owner_user_id: UUID, consent: PublicationConsent, required_fields: set[str]
) -> PublicProfilePublicationConsent:
    row = PublicProfilePublicationConsent(
        user_id=owner_user_id,
        document_version=consent.version,
        fields_json=_validate_consent(consent, required_fields),
        action="grant",
    )
    session.add(row)
    return row


@owner_router.get("", response_model=OwnerPublicProfileResponse)
async def get_own_public_profile(
    auth: CurrentAuth, session: DBSession
) -> OwnerPublicProfileResponse:
    row = await _owned_profile(session, auth.user.id)
    if row is None:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return _owner_response(row, await _latest_consent(session, auth.user.id))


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
        links = _links_payload(payload.links)
        require_community_text(handle, display_name, bio, location, *interests)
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
            consent = _grant_consent(
                session,
                auth.user.id,
                payload.publication_consent,
                _required_fields(bio=bio, location=location, interests=interests, links=links),
            )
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
    return _owner_response(row, consent)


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
                row.links_json = _links_payload(payload.links)
            required_fields = _required_fields(
                bio=row.bio,
                location=row.location,
                interests=list(row.interests_json),
                links=list(row.links_json),
            )
            current_consent = await _latest_consent(session, auth.user.id, lock=True)
            consent_fields = (
                set(current_consent.fields_json)
                if current_consent is not None and current_consent.action == "grant"
                else set()
            )
            will_be_active = (
                payload.active if "active" in fields else row.status == PublicProfileStatus.ACTIVE
            )
            if fields & {"display_name", "bio", "location", "interests"} or (
                "active" in fields and payload.active
            ):
                require_community_text(row.display_name, row.bio, row.location, *row.interests_json)
            consent = current_consent
            if will_be_active and not required_fields <= consent_fields:
                if payload.publication_consent is None:
                    raise auth_error(
                        "PUBLIC_PROFILE_CONSENT_REQUIRED", status.HTTP_422_UNPROCESSABLE_CONTENT
                    )
                consent = _grant_consent(
                    session, auth.user.id, payload.publication_consent, required_fields
                )
            elif payload.publication_consent is not None:
                consent = _grant_consent(
                    session, auth.user.id, payload.publication_consent, required_fields
                )
            if "active" in fields:
                row.status = (
                    PublicProfileStatus.ACTIVE if payload.active else PublicProfileStatus.INACTIVE
                )
            directory_changed = (
                "directory_discoverable" in fields
                and row.directory_discoverable != payload.directory_discoverable
            )
            if "directory_discoverable" in fields:
                row.directory_discoverable = payload.directory_discoverable
            incoming_policy_changed = (
                "incoming_message_policy" in fields
                and row.incoming_message_policy != payload.incoming_message_policy
            )
            if "incoming_message_policy" in fields:
                row.incoming_message_policy = IncomingMessagePolicy(payload.incoming_message_policy)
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
            if directory_changed:
                audit(
                    session,
                    action=(
                        "public_profile.directory_opted_in"
                        if payload.directory_discoverable
                        else "public_profile.directory_opted_out"
                    ),
                    target_user_id=auth.user.id,
                    resource_type="public_profile",
                    resource_id=row.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                )
            if incoming_policy_changed:
                audit(
                    session,
                    action="public_profile.incoming_message_policy_updated",
                    target_user_id=auth.user.id,
                    resource_type="public_profile",
                    resource_id=row.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                )
    except PublicProfileValidationError as error:
        raise _validation_error(error) from error
    return _owner_response(row, consent)


@owner_router.post("/publication-consent/revoke", response_model=OwnerPublicProfileResponse)
async def revoke_public_profile_consent(
    request: Request, auth: UnsafeAuth, session: DBSession
) -> OwnerPublicProfileResponse:
    async with session.begin():
        row = await _owned_profile(session, auth.user.id, lock=True)
        if row is None:
            raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        await _latest_consent(session, auth.user.id, lock=True)
        consent = PublicProfilePublicationConsent(
            user_id=auth.user.id,
            document_version=PUBLIC_PROFILE_CONSENT_VERSION,
            fields_json=[],
            action="revoke",
        )
        session.add(consent)
        row.status = PublicProfileStatus.INACTIVE
        await session.flush()
        audit(
            session,
            action="public_profile.publication_consent_revoked",
            target_user_id=auth.user.id,
            resource_type="public_profile",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _owner_response(row, consent)


@public_router.get("/{handle}", response_model=PublicProfileResponse)
async def get_public_profile(
    auth: OptionalAuth,
    response: Response,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    session: DBSession,
) -> PublicProfileResponse:
    try:
        _, normalized_handle = normalize_public_handle(handle)
    except PublicProfileValidationError as error:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND) from error
    response.headers["Cache-Control"] = "private, no-store"
    result = await session.execute(
        select(PublicProfile, User.is_owner_admin)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.normalized_handle == normalized_handle,
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    pair = result.one_or_none()
    if pair is None:
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    row, protected = pair
    if not await public_profile_consent_is_current(session, row):
        raise auth_error("PUBLIC_PROFILE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    profile = _public_response(row)
    if auth is not None and protected:
        profile.can_report = False
    return profile
