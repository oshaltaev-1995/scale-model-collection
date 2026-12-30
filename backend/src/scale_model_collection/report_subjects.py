"""Only the reported public version may be copied or removed."""

from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.community_posts import _can_read_post, _enqueue_job, _post_context
from scale_model_collection.api.exchange_offers import retire_listing
from scale_model_collection.community_abuse import enforce_community_interaction
from scale_model_collection.community_reports import (
    EVIDENCE_RETENTION,
    CommunityReportError,
    ReportCreationResult,
    _schedule_evidence_purge,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CollectionItem,
    CollectionItemExchangeOffer,
    CommunityAbuseEventType,
    CommunityContentReport,
    CommunityReportMediaEvidence,
    Media,
    MediaDerivative,
    PostMedia,
    PostMediaDerivative,
    PublicProfile,
    PublicShowcasePhoto,
    User,
)
from scale_model_collection.moderation_eligibility import protected_owner
from scale_model_collection.public_exchange import get_eligible_exchange_offer_by_id
from scale_model_collection.public_profile_consent import current_public_profile_consent_predicate
from scale_model_collection.public_showcase import (
    public_showcase_photo_query,
    ready_showcase_media,
    showcase_derivative,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage


@dataclass(frozen=True)
class Subject:
    profile: PublicProfile
    version: datetime
    body: str
    photo: PostMediaDerivative | MediaDerivative | None = None


def unavailable() -> CommunityReportError:
    return CommunityReportError("COMMUNITY_REPORT_TARGET_UNAVAILABLE")


async def _profile(
    session: AsyncSession, *, user: UUID | None = None, identity: UUID | str | None = None
) -> PublicProfile:
    predicate = (
        PublicProfile.id == identity
        if isinstance(identity, UUID)
        else PublicProfile.normalized_handle == identity.lower()
        if isinstance(identity, str)
        else PublicProfile.owner_user_id == user
    )
    profile = await session.scalar(
        select(PublicProfile)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            predicate,
            User.status == "active",
            User.deleted_at.is_(None),
            PublicProfile.status == "active",
            current_public_profile_consent_predicate(PublicProfile),
        )
        .with_for_update(of=PublicProfile)
    )
    if profile is None:
        raise unavailable()
    return profile


async def _subject(
    session: AsyncSession, kind: str, identity: UUID | str, position: int, viewer: UUID | None
) -> Subject:
    if kind == "profile":
        profile = await _profile(session, identity=identity)
        return Subject(
            profile,
            profile.updated_at,
            "\n".join(
                filter(
                    None,
                    [
                        f"@{profile.handle} · {profile.display_name}",
                        profile.bio,
                        profile.location,
                        ", ".join(profile.interests_json),
                        *(str(link.get("url", "")) for link in profile.links_json),
                    ],
                )
            )[:5000],
        )
    if not isinstance(identity, UUID):
        raise unavailable()
    if kind == "post_photo":
        media = await session.scalar(
            select(PostMedia)
            .where(
                PostMedia.id == identity,
                PostMedia.processing_status == "ready",
                PostMedia.deleted_at.is_(None),
            )
            .with_for_update()
        )
        if not media or not media.post_id:
            raise unavailable()
        context = await _post_context(session, media.post_id)
        if (
            not context
            or not context[1]
            or (viewer is None or not await _can_read_post(session, *context, viewer))
        ):
            raise unavailable()
        photo = await session.scalar(
            select(PostMediaDerivative).where(
                PostMediaDerivative.post_media_id == identity, PostMediaDerivative.kind == "gallery"
            )
        )
        if not photo or media.owner_user_id != context[1].owner_user_id:
            raise unavailable()
        return Subject(context[1], media.updated_at, "@" + context[1].handle, photo)
    if kind == "showcase_photo":
        pair = (
            await session.execute(
                public_showcase_photo_query("detail")
                .with_only_columns(PublicShowcasePhoto, MediaDerivative)
                .where(PublicShowcasePhoto.id == identity)
                .with_for_update(of=PublicShowcasePhoto)
            )
        ).one_or_none()
        if pair is None:
            raise unavailable()
        selection, detail = pair
        profile = await _profile(session, user=selection.owner_user_id)
        return Subject(profile, detail.updated_at, "@" + profile.handle, detail)
    if kind not in {"offer", "offer_photo"}:
        raise unavailable()
    if not await session.scalar(
        select(CollectionItemExchangeOffer)
        .where(CollectionItemExchangeOffer.id == identity)
        .with_for_update()
    ):
        raise unavailable()
    row = await get_eligible_exchange_offer_by_id(session, offer_id=identity)
    if not row:
        raise unavailable()
    profile = await _profile(session, user=row.owner.id)
    data = row.offer.presentation if row.item.holding_role == "duplicate" else None
    if kind == "offer":
        return Subject(
            profile,
            max(row.offer.updated_at, row.item.updated_at),
            (
                f"@{profile.handle} · {row.item.name}\n"
                + (str(data.get("description", "")) if data else "")
            ).strip()[:5000],
        )
    ids = cast(list[str], data["photos"]) if data else []
    if not 0 <= position < len(ids) or not ids[position]:
        raise unavailable()
    derivative = await session.scalar(
        select(MediaDerivative)
        .join(Media, Media.id == MediaDerivative.media_id)
        .where(
            Media.id == UUID(ids[position]),
            Media.owner_user_id == row.owner.id,
            Media.collection_item_id == row.item.id,
            *ready_showcase_media(),
            *showcase_derivative("detail"),
        )
    )
    if not derivative:
        raise unavailable()
    return Subject(
        profile, derivative.updated_at, f"@{profile.handle} · {row.item.name}", derivative
    )


async def submit_subject(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    reporter: UUID,
    kind: str,
    identity: UUID | str,
    position: int,
    reason: str,
    details: str | None,
) -> ReportCreationResult:
    if (kind == "offer_photo") != (position >= 0) or position < -1:
        raise unavailable()
    subject = await _subject(session, kind, identity, position, reporter)
    if subject.profile.owner_user_id == reporter or await protected_owner(
        session, subject.profile.owner_user_id
    ):
        raise CommunityReportError("COMMUNITY_REPORT_FORBIDDEN")
    target = subject.profile.id if kind == "profile" else identity
    previous = await session.scalar(
        select(CommunityContentReport).where(
            CommunityContentReport.reporter_user_id == reporter,
            CommunityContentReport.target_kind == kind,
            CommunityContentReport.subject_id == target,
            CommunityContentReport.subject_version == subject.version,
            CommunityContentReport.photo_position == position,
        )
    )
    if previous:
        return ReportCreationResult(previous, False)
    await enforce_community_interaction(
        session,
        user_id=reporter,
        event_type=CommunityAbuseEventType.COMMUNITY_CONTENT_REPORT_CREATED,
    )
    now = utcnow()
    report = CommunityContentReport(
        id=uuid4(),
        reporter_user_id=reporter,
        target_kind=kind,
        subject_id=target,
        photo_position=position,
        subject_version=subject.version,
        reported_author_public_profile_id=subject.profile.id,
        reason=reason,
        details=details,
        evidence_created_at=now,
        evidence_body=subject.body,
        evidence_purge_after=now + EVIDENCE_RETENTION,
    )
    session.add(report)
    _schedule_evidence_purge(session, report=report, settings=settings)
    await session.flush()
    if subject.photo:
        src = subject.photo
        key = f"community/moderation-evidence/{report.id}/0.webp"
        session.add(
            CommunityReportMediaEvidence(
                report_id=report.id,
                storage_key=key,
                media_type=src.media_type,
                byte_size=src.byte_size,
                width=src.width,
                height=src.height,
                position=0,
            )
        )
        await session.flush()
        await storage.copy(source_key=src.storage_key, destination_key=key)
    return ReportCreationResult(report, True)


async def hide_subject(
    session: AsyncSession, report: CommunityContentReport, settings: Settings
) -> None:
    identity = report.subject_id
    if not identity or report.evidence_purged_at or report.evidence_purge_after <= utcnow():
        raise unavailable()
    subject = await _subject(
        session, report.target_kind, identity, report.photo_position, report.reporter_user_id
    )
    if (
        subject.profile.id != report.reported_author_public_profile_id
        or subject.version != report.subject_version
        or subject.body != report.evidence_body
    ):
        raise unavailable()
    if report.target_kind == "profile":
        subject.profile.status = "inactive"
    elif report.target_kind == "showcase_photo":
        selected = await session.get(PublicShowcasePhoto, identity)
        if not selected:
            raise unavailable()
        await session.delete(selected)
    elif report.target_kind == "post_photo":
        media = await session.get(PostMedia, identity)
        if not media or not media.owner_user_id:
            raise unavailable()
        now = utcnow()
        media.deleted_at = now
        _enqueue_job(
            session,
            kind="delete_post_media_objects",
            idempotency_key=f"post-media-delete:{identity}:{now.isoformat()}",
            payload={
                "post_media_id": str(identity),
                "owner_user_id": str(media.owner_user_id),
                "deleted_at": now.isoformat(),
            },
            run_after=now,
            settings=settings,
        )
    else:
        offer = await session.get(CollectionItemExchangeOffer, identity)
        if not offer:
            raise unavailable()
        if report.target_kind == "offer":
            if offer.presentation:
                item = await session.get(
                    CollectionItem, offer.collection_item_id, with_for_update=True
                )
                if item is None:
                    raise unavailable()
                await retire_listing(session, item)
            else:
                await session.delete(offer)
        elif offer.presentation:
            # Keep stable positions so old image URLs cannot start serving a different photo.
            slots = list(cast(list[str], offer.presentation["photos"]))
            slots[report.photo_position] = ""
            offer.presentation = {**offer.presentation, "photos": slots}
        else:
            raise unavailable()
