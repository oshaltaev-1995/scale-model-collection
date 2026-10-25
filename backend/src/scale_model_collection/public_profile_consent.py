"""Fail-closed checks for public-profile dissemination consent."""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.legal import PUBLIC_PROFILE_CONSENT_VERSION, public_profile_fields
from scale_model_collection.models import PublicProfile, PublicProfilePublicationConsent


async def latest_public_profile_consent(
    session: AsyncSession,
    owner_user_id: UUID,
    *,
    lock: bool = False,
) -> PublicProfilePublicationConsent | None:
    """Return the latest append-only consent event for an owner."""

    statement = (
        select(PublicProfilePublicationConsent)
        .where(PublicProfilePublicationConsent.user_id == owner_user_id)
        .order_by(
            PublicProfilePublicationConsent.created_at.desc(),
            PublicProfilePublicationConsent.id.desc(),
        )
        .limit(1)
    )
    if lock:
        statement = statement.with_for_update()
    return cast(PublicProfilePublicationConsent | None, await session.scalar(statement))


async def public_profile_consent_is_current(
    session: AsyncSession,
    profile: PublicProfile,
) -> bool:
    """Require a current grant that covers every field exposed by the profile."""

    consent = await latest_public_profile_consent(session, profile.owner_user_id)
    if (
        consent is None
        or consent.action != "grant"
        or consent.document_version != PUBLIC_PROFILE_CONSENT_VERSION
    ):
        return False
    required = public_profile_fields(
        bio=profile.bio,
        location=profile.location,
        interests=profile.interests_json,
        links=profile.links_json,
    )
    return required <= set(consent.fields_json)


def current_public_profile_consent_predicate(profile: Any) -> ColumnElement[bool]:
    """Correlated fail-closed predicate for list/feed/profile projections."""

    latest = aliased(PublicProfilePublicationConsent)
    current = aliased(PublicProfilePublicationConsent)
    latest_id = (
        select(latest.id)
        .where(latest.user_id == profile.owner_user_id)
        .order_by(
            latest.created_at.desc(),
            latest.id.desc(),
        )
        .limit(1)
        .scalar_subquery()
    )
    fields = current.fields_json
    return exists(
        select(current.id).where(
            current.id == latest_id,
            current.action == "grant",
            current.document_version == PUBLIC_PROFILE_CONSENT_VERSION,
            fields.contains(["handle", "display_name"]),
            or_(profile.bio.is_(None), func.btrim(profile.bio) == "", fields.contains(["bio"])),
            or_(
                func.jsonb_array_length(profile.interests_json) == 0,
                fields.contains(["interests"]),
            ),
            or_(
                func.jsonb_array_length(profile.links_json) == 0,
                fields.contains(["links"]),
            ),
        )
    )
