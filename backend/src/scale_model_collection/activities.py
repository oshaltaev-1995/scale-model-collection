"""P5.2 trusted social Activity emission and current eligibility policy."""

from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import Select, and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.models import (
    CatalogueContribution,
    CatalogueContributionStatus,
    CatalogueItem,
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
from scale_model_collection.security import utcnow


async def _active_actor_profile(
    session: AsyncSession, *, owner_user_id: UUID
) -> PublicProfile | None:
    return cast(
        PublicProfile | None,
        await session.scalar(
            select(PublicProfile)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.owner_user_id == owner_user_id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
        ),
    )


async def _existing(session: AsyncSession, *, idempotency_key: str) -> SocialActivity | None:
    return cast(
        SocialActivity | None,
        await session.scalar(
            select(SocialActivity).where(SocialActivity.idempotency_key == idempotency_key)
        ),
    )


async def record_collection_publication(
    session: AsyncSession,
    *,
    collection: Collection,
    idempotency_key: str,
) -> SocialActivity | None:
    """Record one explicit private-to-public Collection transition."""

    if collection.visibility != ResourceVisibility.PUBLIC or collection.archived_at is not None:
        return None
    existing = await _existing(session, idempotency_key=idempotency_key)
    if existing is not None:
        return existing
    profile = await _active_actor_profile(session, owner_user_id=collection.owner_user_id)
    if profile is None:
        return None
    activity = SocialActivity(
        actor_public_profile_id=profile.id,
        activity_type=SocialActivityType.COLLECTION_PUBLISHED,
        collection_id=collection.id,
        subject_title=collection.name,
        idempotency_key=idempotency_key,
    )
    session.add(activity)
    await session.flush()
    return activity


async def record_item_publication(
    session: AsyncSession,
    *,
    item: CollectionItem,
    idempotency_key: str,
) -> SocialActivity | None:
    """Record one explicit private-to-public Item transition, independent of its parent."""

    if (
        item.visibility != ResourceVisibility.PUBLIC
        or item.archived_at is not None
        or item.deleted_at is not None
    ):
        return None
    existing = await _existing(session, idempotency_key=idempotency_key)
    if existing is not None:
        return existing
    profile = await _active_actor_profile(session, owner_user_id=item.owner_user_id)
    if profile is None:
        return None
    activity = SocialActivity(
        actor_public_profile_id=profile.id,
        activity_type=SocialActivityType.ITEM_PUBLISHED,
        collection_item_id=item.id,
        subject_title=item.name,
        idempotency_key=idempotency_key,
    )
    session.add(activity)
    await session.flush()
    return activity


async def record_catalogue_contribution_publication(
    session: AsyncSession,
    *,
    contribution: CatalogueContribution,
    catalogue_item: CatalogueItem,
) -> SocialActivity | None:
    """Credit an approved contribution to its contributor's active public identity."""

    idempotency_key = f"catalogue-contribution-published:{contribution.id}"
    existing = await _existing(session, idempotency_key=idempotency_key)
    if existing is not None:
        return existing
    if contribution.contributor_user_id is None:
        return None
    profile = await _active_actor_profile(session, owner_user_id=contribution.contributor_user_id)
    if profile is None:
        return None
    activity = SocialActivity(
        actor_public_profile_id=profile.id,
        activity_type=SocialActivityType.CATALOGUE_CONTRIBUTION_PUBLISHED,
        catalogue_contribution_id=contribution.id,
        catalogue_item_id=catalogue_item.id,
        subject_title=catalogue_item.name,
        subject_context=contribution.contribution_type,
        idempotency_key=idempotency_key,
    )
    session.add(activity)
    await session.flush()
    return activity


async def retire_collection_publications(session: AsyncSession, *, collection_id: UUID) -> None:
    """Durably prevent an earlier publication epoch from resurfacing."""

    await session.execute(
        update(SocialActivity)
        .where(
            SocialActivity.collection_id == collection_id,
            SocialActivity.retired_at.is_(None),
        )
        .values(retired_at=utcnow())
    )


async def retire_item_publications(session: AsyncSession, *, item_id: UUID) -> None:
    """Durably prevent an earlier publication epoch from resurfacing."""

    await session.execute(
        update(SocialActivity)
        .where(
            SocialActivity.collection_item_id == item_id,
            SocialActivity.retired_at.is_(None),
        )
        .values(retired_at=utcnow())
    )


def _effective_statement() -> Select[tuple[SocialActivity]]:
    actor_owner = aliased(User)
    return (
        select(SocialActivity)
        .join(PublicProfile, PublicProfile.id == SocialActivity.actor_public_profile_id)
        .join(actor_owner, actor_owner.id == PublicProfile.owner_user_id)
        .outerjoin(Collection, Collection.id == SocialActivity.collection_id)
        .outerjoin(CollectionItem, CollectionItem.id == SocialActivity.collection_item_id)
        .outerjoin(
            CatalogueContribution,
            CatalogueContribution.id == SocialActivity.catalogue_contribution_id,
        )
        .outerjoin(CatalogueItem, CatalogueItem.id == SocialActivity.catalogue_item_id)
        .where(
            SocialActivity.retired_at.is_(None),
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            current_public_profile_consent_predicate(PublicProfile),
            actor_owner.status == UserStatus.ACTIVE,
            actor_owner.deleted_at.is_(None),
            or_(
                and_(
                    SocialActivity.activity_type == SocialActivityType.COLLECTION_PUBLISHED,
                    Collection.owner_user_id == PublicProfile.owner_user_id,
                    Collection.visibility == ResourceVisibility.PUBLIC,
                    Collection.archived_at.is_(None),
                ),
                and_(
                    SocialActivity.activity_type == SocialActivityType.ITEM_PUBLISHED,
                    CollectionItem.owner_user_id == PublicProfile.owner_user_id,
                    CollectionItem.visibility == ResourceVisibility.PUBLIC,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                ),
                and_(
                    SocialActivity.activity_type
                    == SocialActivityType.CATALOGUE_CONTRIBUTION_PUBLISHED,
                    CatalogueContribution.contributor_user_id == PublicProfile.owner_user_id,
                    CatalogueContribution.status == CatalogueContributionStatus.APPROVED,
                    CatalogueContribution.resulting_catalogue_item_id
                    == SocialActivity.catalogue_item_id,
                    CatalogueItem.merged_into_id.is_(None),
                    CatalogueItem.editorial_state != "deleted",
                ),
            ),
        )
    )


async def activity_is_currently_eligible(session: AsyncSession, *, activity_id: UUID) -> bool:
    """Evaluate current actor and subject state; row existence alone grants nothing."""

    return (
        await session.scalar(_effective_statement().where(SocialActivity.id == activity_id))
    ) is not None


async def get_effective_activity_for_actor_profiles(
    session: AsyncSession,
    *,
    activity_id: UUID,
    actor_public_profile_ids: list[UUID],
) -> SocialActivity | None:
    """Resolve one Activity through the same effective policy used by Feed."""

    if not actor_public_profile_ids:
        return None
    return cast(
        SocialActivity | None,
        await session.scalar(
            _effective_statement().where(
                SocialActivity.id == activity_id,
                SocialActivity.actor_public_profile_id.in_(actor_public_profile_ids),
            )
        ),
    )


async def list_effective_activities_for_actor_profiles(
    session: AsyncSession,
    *,
    actor_public_profile_ids: list[UUID],
    limit: int,
    before_created_at: datetime | None = None,
    before_id: UUID | None = None,
) -> list[SocialActivity]:
    """Bounded chronological policy/query primitive for future Feed composition."""

    if not actor_public_profile_ids or limit < 1:
        return []
    statement = _effective_statement().where(
        SocialActivity.actor_public_profile_id.in_(actor_public_profile_ids)
    )
    if before_created_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                SocialActivity.created_at < before_created_at,
                and_(
                    SocialActivity.created_at == before_created_at,
                    SocialActivity.id > before_id,
                ),
            )
        )
    rows = await session.scalars(
        statement.order_by(SocialActivity.created_at.desc(), SocialActivity.id).limit(
            min(limit, 100)
        )
    )
    return list(rows)
