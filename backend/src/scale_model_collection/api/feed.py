"""P5.3 authenticated, chronological, public-safe personalized Feed."""

import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    primary_image_projections,
)
from scale_model_collection.api.public_collection_views import PublicCatalogueIdentity
from scale_model_collection.auth import CurrentAuth, DBSession, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.config import Settings
from scale_model_collection.feed import list_feed_activities
from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueContribution,
    CatalogueContributionStatus,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    SocialActivity,
    SocialActivityType,
    User,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.reactions import reaction_summaries
from scale_model_collection.saved_content import saved_relations_for_targets
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/feed", tags=["feed"])


class FeedActorResponse(BaseModel):
    handle: str
    display_name: str


class FeedSubjectResponse(BaseModel):
    kind: Literal["collection", "item", "catalogue_contribution"]
    title: str
    route: str | None
    context: Literal["missing_item", "correction"] | None = None
    catalogue: PublicCatalogueIdentity | None = None


class FeedSaveTargetResponse(BaseModel):
    kind: Literal["collection", "item"]
    collection_slug: str | None = None
    public_item_id: UUID | None = None
    viewer_saved: bool
    saved_id: UUID | None


class FeedItemResponse(BaseModel):
    activity_id: UUID
    activity_type: Literal[
        "collection_published", "item_published", "catalogue_contribution_published"
    ]
    created_at: datetime
    actor: FeedActorResponse
    subject: FeedSubjectResponse
    like_count: int
    viewer_liked: bool
    save_target: FeedSaveTargetResponse | None


class FeedResponse(BaseModel):
    items: list[FeedItemResponse]
    next_cursor: str | None


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


class InvalidFeedCursorError(ValueError):
    """The cursor is not a validated P5.3 timestamp/UUID pair."""


def _encode_cursor(activity: SocialActivity) -> str:
    payload = json.dumps(
        [activity.created_at.isoformat(), str(activity.id)],
        separators=(",", ":"),
    ).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        padding = "=" * (-len(value) % 4)
        decoded = base64.b64decode(value + padding, altchars=b"-_", validate=True)
        payload = json.loads(decoded)
        if not isinstance(payload, list) or len(payload) != 2:
            raise InvalidFeedCursorError
        created_at = datetime.fromisoformat(payload[0])
        activity_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise InvalidFeedCursorError
        return created_at, activity_id
    except (ValueError, TypeError, json.JSONDecodeError, binascii.Error) as error:
        raise InvalidFeedCursorError from error


async def _active_actors(
    session: DBSession, activities: list[SocialActivity]
) -> dict[UUID, PublicProfile]:
    profile_ids = list(dict.fromkeys(activity.actor_public_profile_id for activity in activities))
    if not profile_ids:
        return {}
    rows = await session.scalars(
        select(PublicProfile)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.id.in_(profile_ids),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    return {profile.id: profile for profile in rows}


async def _current_subjects(
    session: DBSession, activities: list[SocialActivity]
) -> tuple[dict[UUID, Collection], dict[UUID, CollectionItem], dict[UUID, CatalogueItem]]:
    collection_ids = [a.collection_id for a in activities if a.collection_id is not None]
    item_ids = [a.collection_item_id for a in activities if a.collection_item_id is not None]
    contribution_ids = [
        a.catalogue_contribution_id for a in activities if a.catalogue_contribution_id is not None
    ]
    collections = {
        row.id: row
        for row in await session.scalars(
            select(Collection).where(
                Collection.id.in_(collection_ids),
                Collection.visibility == ResourceVisibility.PUBLIC,
                Collection.archived_at.is_(None),
            )
        )
    }
    items = {
        row.id: row
        for row in await session.scalars(
            select(CollectionItem).where(
                CollectionItem.id.in_(item_ids),
                CollectionItem.visibility == ResourceVisibility.PUBLIC,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            )
        )
    }
    contribution_catalogue_ids = {
        contribution.id: contribution.resulting_catalogue_item_id
        for contribution in await session.scalars(
            select(CatalogueContribution).where(
                CatalogueContribution.id.in_(contribution_ids),
                CatalogueContribution.status == CatalogueContributionStatus.APPROVED,
            )
        )
    }
    catalogue_ids = {
        item.catalogue_item_id for item in items.values() if item.catalogue_item_id is not None
    }
    catalogue_ids.update(
        catalogue_id for catalogue_id in contribution_catalogue_ids.values() if catalogue_id
    )
    catalogue = {
        row.id: row
        for row in await session.scalars(
            select(CatalogueItem).where(
                CatalogueItem.id.in_(catalogue_ids),
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.editorial_state != "deleted",
            )
        )
    }
    for activity in activities:
        if activity.catalogue_contribution_id is not None:
            catalogue_id = contribution_catalogue_ids.get(activity.catalogue_contribution_id)
            if (
                catalogue_id != activity.catalogue_item_id
                and activity.catalogue_item_id is not None
            ):
                catalogue.pop(activity.catalogue_item_id, None)
    return collections, items, catalogue


async def _catalogue_identities(
    request: Request,
    session: DBSession,
    storage: ObjectStorage,
    catalogue_items: dict[UUID, CatalogueItem],
) -> dict[UUID, PublicCatalogueIdentity]:
    if not catalogue_items:
        return {}
    rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer,
                CatalogueBrand,
                CatalogueSeries,
                CatalogueScale,
            )
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
            .where(CatalogueItem.id.in_(catalogue_items))
        )
    ).all()
    settings = cast(Settings, request.app.state.settings)
    locale = requested_locale(request)
    images: dict[UUID, CataloguePrimaryImageResponse] = await primary_image_projections(
        session,
        storage,
        settings,
        [(row[0], row[1]) for row in rows],
        derivative_kind="thumbnail",
        locale=locale,
    )
    return {
        item.id: PublicCatalogueIdentity(
            name=catalogue_item_display_name(item, locale),
            manufacturer=manufacturer.name,
            brand=brand.name if brand else None,
            series=series.name if series else None,
            scale=scale.display_name if scale else None,
            primary_image=images.get(item.id),
        )
        for item, manufacturer, brand, series, scale in rows
    }


def _subject(
    activity: SocialActivity,
    actor: PublicProfile,
    collections: dict[UUID, Collection],
    items: dict[UUID, CollectionItem],
    catalogue: dict[UUID, CatalogueItem],
    identities: dict[UUID, PublicCatalogueIdentity],
) -> FeedSubjectResponse | None:
    if activity.activity_type == SocialActivityType.COLLECTION_PUBLISHED:
        if activity.collection_id is None:
            return None
        collection = collections.get(activity.collection_id)
        if collection is None or collection.owner_user_id != actor.owner_user_id:
            return None
        return FeedSubjectResponse(
            kind="collection",
            title=activity.subject_title,
            route=f"/u/{actor.handle}/collections/{collection.slug}",
        )
    if activity.activity_type == SocialActivityType.ITEM_PUBLISHED:
        if activity.collection_item_id is None:
            return None
        collection_item = items.get(activity.collection_item_id)
        if collection_item is None or collection_item.owner_user_id != actor.owner_user_id:
            return None
        identity = (
            identities.get(collection_item.catalogue_item_id)
            if collection_item.catalogue_item_id
            else None
        )
        return FeedSubjectResponse(
            kind="item",
            title=activity.subject_title,
            route=f"/u/{actor.handle}/items/{collection_item.id}",
            catalogue=identity,
        )
    if activity.activity_type == SocialActivityType.CATALOGUE_CONTRIBUTION_PUBLISHED:
        if activity.catalogue_item_id is None:
            return None
        catalogue_item = catalogue.get(activity.catalogue_item_id)
        if catalogue_item is None:
            return None
        context = cast(Literal["missing_item", "correction"], activity.subject_context)
        return FeedSubjectResponse(
            kind="catalogue_contribution",
            title=activity.subject_title,
            route=None,
            context=context,
            catalogue=identities.get(catalogue_item.id),
        )
    return None


@router.get("", response_model=FeedResponse)
async def get_feed(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> FeedResponse:
    try:
        before_created_at, before_id = _decode_cursor(cursor)
    except InvalidFeedCursorError as error:
        raise auth_error("FEED_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error

    page = await list_feed_activities(
        session,
        viewer_user_id=auth.user.id,
        limit=limit,
        before_created_at=before_created_at,
        before_id=before_id,
    )
    actors = await _active_actors(session, page.activities)
    collections, items, catalogue = await _current_subjects(session, page.activities)
    identities = await _catalogue_identities(request, session, storage, catalogue)
    summaries = await reaction_summaries(
        session,
        viewer_user_id=auth.user.id,
        activity_ids=[activity.id for activity in page.activities],
    )
    saved_collections, saved_items = await saved_relations_for_targets(
        session,
        user_id=auth.user.id,
        collection_ids=[
            activity.collection_id
            for activity in page.activities
            if activity.collection_id is not None
        ],
        item_ids=[
            activity.collection_item_id
            for activity in page.activities
            if activity.collection_item_id is not None
        ],
    )
    responses: list[FeedItemResponse] = []
    for activity in page.activities:
        actor = actors.get(activity.actor_public_profile_id)
        if actor is None:
            continue
        subject = _subject(activity, actor, collections, items, catalogue, identities)
        if subject is None:
            continue
        save_target = None
        if activity.collection_id is not None:
            collection = collections.get(activity.collection_id)
            if collection is not None:
                saved = saved_collections.get(collection.id)
                save_target = FeedSaveTargetResponse(
                    kind="collection",
                    collection_slug=collection.slug,
                    viewer_saved=saved is not None,
                    saved_id=saved.id if saved is not None else None,
                )
        elif activity.collection_item_id is not None:
            item = items.get(activity.collection_item_id)
            if item is not None:
                saved = saved_items.get(item.id)
                save_target = FeedSaveTargetResponse(
                    kind="item",
                    public_item_id=item.id,
                    viewer_saved=saved is not None,
                    saved_id=saved.id if saved is not None else None,
                )
        responses.append(
            FeedItemResponse(
                activity_id=activity.id,
                activity_type=cast(
                    Literal[
                        "collection_published",
                        "item_published",
                        "catalogue_contribution_published",
                    ],
                    activity.activity_type,
                ),
                created_at=activity.created_at,
                actor=FeedActorResponse(handle=actor.handle, display_name=actor.display_name),
                subject=subject,
                like_count=summaries[activity.id].like_count,
                viewer_liked=summaries[activity.id].viewer_liked,
                save_target=save_target,
            )
        )
    next_cursor = _encode_cursor(page.activities[-1]) if page.has_more and page.activities else None
    return FeedResponse(items=responses, next_cursor=next_cursor)
