"""Derived, domain-neutral Community interest graph and scale-model adapter v1."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Final
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    InterestTerm,
    LifecycleStatus,
    Post,
    PostComment,
    PostInterestTerm,
    PostLinkedObject,
    PostReaction,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    SavedPost,
    User,
    UserInterestSignal,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)

EXTRACTOR_VERSION: Final = 1
PROFILE_VERSION: Final = 1
MAX_COLLECTION_TERMS_PER_POST: Final = 32
SOURCE_WEIGHTS: Final[dict[str, Decimal]] = {
    "collection": Decimal("5.000"),
    "saved_post": Decimal("4.000"),
    "reaction": Decimal("2.000"),
    "comment": Decimal("2.000"),
    "authored_post": Decimal("1.000"),
}


@dataclass(frozen=True, order=True)
class NormalizedInterestTerm:
    namespace: str
    kind: str
    stable_key: str


@dataclass(frozen=True)
class CatalogueInterestContext:
    item: CatalogueItem
    manufacturer: CatalogueManufacturer
    brand: CatalogueBrand | None
    series: CatalogueSeries | None
    scale: CatalogueScale | None


def _normalized_key(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    value = re.sub(r"[^\w]+", "-", value, flags=re.UNICODE).strip("-")
    return value[:200]


class ScaleModelInterestExtractorV1:
    """Current-domain adapter. Generic ranking never imports Catalogue fields."""

    version = EXTRACTOR_VERSION

    def extract(self, context: CatalogueInterestContext) -> set[NormalizedInterestTerm]:
        item = context.item
        terms = {
            NormalizedInterestTerm("scale-model", "manufacturer", str(context.manufacturer.id)),
        }
        if context.scale is not None:
            terms.add(NormalizedInterestTerm("scale-model", "scale", context.scale.display_name))
        if context.series is not None:
            terms.add(NormalizedInterestTerm("scale-model", "series", str(context.series.id)))
        if context.brand is not None:
            terms.add(NormalizedInterestTerm("vehicle", "marque", str(context.brand.id)))
        if item.prototype_model:
            model_key = _normalized_key(item.prototype_model)
            if model_key:
                brand_key = str(context.brand.id) if context.brand is not None else "unbranded"
                terms.add(NormalizedInterestTerm("vehicle", "model", f"{brand_key}:{model_key}"))
        return terms


scale_model_interest_extractor = ScaleModelInterestExtractorV1()


async def _catalogue_contexts(
    session: AsyncSession, catalogue_ids: set[UUID]
) -> dict[UUID, CatalogueInterestContext]:
    if not catalogue_ids:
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
            .where(
                CatalogueItem.id.in_(catalogue_ids),
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.editorial_state != "deleted",
            )
        )
    ).all()
    return {
        item.id: CatalogueInterestContext(item, manufacturer, brand, series, scale)
        for item, manufacturer, brand, series, scale in rows
    }


async def _catalogue_ids_by_post(
    session: AsyncSession, post_ids: list[UUID]
) -> dict[UUID, set[UUID]]:
    result: dict[UUID, set[UUID]] = defaultdict(set)
    if not post_ids:
        return result
    links = list(
        await session.scalars(
            select(PostLinkedObject).where(PostLinkedObject.post_id.in_(post_ids))
        )
    )
    for link in links:
        if link.catalogue_item_id is not None:
            result[link.post_id].add(link.catalogue_item_id)

    item_link_ids = [link.id for link in links if link.collection_item_id is not None]
    if item_link_ids:
        rows = (
            await session.execute(
                select(PostLinkedObject.post_id, CollectionItem.catalogue_item_id)
                .join(CollectionItem, CollectionItem.id == PostLinkedObject.collection_item_id)
                .join(User, User.id == CollectionItem.owner_user_id)
                .join(PublicProfile, PublicProfile.owner_user_id == User.id)
                .where(
                    PostLinkedObject.id.in_(item_link_ids),
                    CollectionItem.catalogue_item_id.is_not(None),
                    CollectionItem.visibility == ResourceVisibility.PUBLIC,
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                    PublicProfile.status == PublicProfileStatus.ACTIVE,
                    current_public_profile_consent_predicate(PublicProfile),
                )
            )
        ).all()
        for post_id, catalogue_id in rows:
            if catalogue_id is not None:
                result[post_id].add(catalogue_id)

    collection_link_ids = [link.id for link in links if link.collection_id is not None]
    if collection_link_ids:
        rows = (
            await session.execute(
                select(PostLinkedObject.post_id, CollectionItem.catalogue_item_id)
                .join(Collection, Collection.id == PostLinkedObject.collection_id)
                .join(User, User.id == Collection.owner_user_id)
                .join(PublicProfile, PublicProfile.owner_user_id == User.id)
                .join(CollectionItem, CollectionItem.collection_id == Collection.id)
                .where(
                    PostLinkedObject.id.in_(collection_link_ids),
                    Collection.visibility == ResourceVisibility.PUBLIC,
                    Collection.archived_at.is_(None),
                    CollectionItem.catalogue_item_id.is_not(None),
                    CollectionItem.visibility == ResourceVisibility.PUBLIC,
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                    PublicProfile.status == PublicProfileStatus.ACTIVE,
                    current_public_profile_consent_predicate(PublicProfile),
                )
            )
        ).all()
        counts: Counter[tuple[UUID, UUID]] = Counter(
            (post_id, catalogue_id) for post_id, catalogue_id in rows if catalogue_id is not None
        )
        by_post: dict[UUID, list[tuple[UUID, int]]] = defaultdict(list)
        for (post_id, catalogue_id), count in counts.items():
            by_post[post_id].append((catalogue_id, count))
        for post_id, values in by_post.items():
            values.sort(key=lambda value: (-value[1], value[0].hex))
            result[post_id].update(
                catalogue_id for catalogue_id, _count in values[:MAX_COLLECTION_TERMS_PER_POST]
            )
    return result


async def _term_ids(
    session: AsyncSession, terms: set[NormalizedInterestTerm]
) -> dict[NormalizedInterestTerm, UUID]:
    if not terms:
        return {}
    await session.execute(
        pg_insert(InterestTerm)
        .values(
            [
                {
                    "id": uuid4(),
                    "namespace": term.namespace,
                    "kind": term.kind,
                    "stable_key": term.stable_key,
                }
                for term in sorted(terms)
            ]
        )
        .on_conflict_do_nothing(constraint="uq_interest_terms_identity")
    )
    rows = list(
        await session.scalars(
            select(InterestTerm).where(
                InterestTerm.namespace.in_({term.namespace for term in terms}),
                InterestTerm.kind.in_({term.kind for term in terms}),
                InterestTerm.stable_key.in_({term.stable_key for term in terms}),
            )
        )
    )
    identities = {(row.namespace, row.kind, row.stable_key): row.id for row in rows}
    return {
        term: identities[(term.namespace, term.kind, term.stable_key)]
        for term in terms
        if (term.namespace, term.kind, term.stable_key) in identities
    }


async def rebuild_post_interests(session: AsyncSession, post_ids: list[UUID]) -> int:
    """Reconcile derived Post terms set-wise without rewriting shared, unchanged rows."""

    unique_ids = list(dict.fromkeys(post_ids))
    if not unique_ids:
        return 0
    catalogue_by_post = await _catalogue_ids_by_post(session, unique_ids)
    contexts = await _catalogue_contexts(
        session, {item_id for values in catalogue_by_post.values() for item_id in values}
    )
    terms_by_post: dict[UUID, set[NormalizedInterestTerm]] = {}
    all_terms: set[NormalizedInterestTerm] = set()
    for post_id, catalogue_ids in catalogue_by_post.items():
        terms = (
            set().union(
                *(
                    scale_model_interest_extractor.extract(contexts[item_id])
                    for item_id in catalogue_ids
                    if item_id in contexts
                )
            )
            if catalogue_ids
            else set()
        )
        terms_by_post[post_id] = terms
        all_terms.update(terms)
    ids = await _term_ids(session, all_terms)
    desired = {
        (post_id, ids[term])
        for post_id, terms in terms_by_post.items()
        for term in terms
        if term in ids
    }
    existing = await session.execute(
        select(
            PostInterestTerm.id,
            PostInterestTerm.post_id,
            PostInterestTerm.term_id,
            PostInterestTerm.extractor_version,
        ).where(PostInterestTerm.post_id.in_(unique_ids))
    )
    missing = desired.copy()
    obsolete: list[UUID] = []
    for row_id, post_id, term_id, version in existing:
        if version == EXTRACTOR_VERSION and (post_id, term_id) in desired:
            missing.discard((post_id, term_id))
        else:
            obsolete.append(row_id)
    if obsolete:
        await session.execute(delete(PostInterestTerm).where(PostInterestTerm.id.in_(obsolete)))
    if missing:
        # Another reader may have filled the same gap since the SELECT.
        await session.execute(
            pg_insert(PostInterestTerm)
            .values(
                [
                    {
                        "id": uuid4(),
                        "post_id": post_id,
                        "term_id": term_id,
                        "extractor_version": EXTRACTOR_VERSION,
                    }
                    for post_id, term_id in sorted(missing)
                ]
            )
            .on_conflict_do_nothing(constraint="uq_post_interest_terms_post_term")
        )
    return len(desired)


async def rebuild_user_interests(session: AsyncSession, user_id: UUID) -> int:
    """Reconcile one private derived profile from current authoritative source rows."""

    # Serialize the delete/insert of one viewer's signals across their tabs.
    # PostgreSQL FOR NO KEY UPDATE leaves foreign-key references available.
    await session.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
    related_post_ids = set(
        await session.scalars(select(SavedPost.post_id).where(SavedPost.user_id == user_id))
    )
    related_post_ids.update(
        await session.scalars(select(PostReaction.post_id).where(PostReaction.user_id == user_id))
    )
    related_post_ids.update(
        await session.scalars(
            select(PostComment.post_id).where(
                PostComment.author_user_id == user_id,
                PostComment.deleted_at.is_(None),
                PostComment.moderation_removed_at.is_(None),
            )
        )
    )
    related_post_ids.update(
        await session.scalars(
            select(Post.id).where(
                Post.author_user_id == user_id,
                Post.deleted_at.is_(None),
                Post.moderation_removed_at.is_(None),
            )
        )
    )
    await rebuild_post_interests(session, list(related_post_ids))

    evidence: Counter[tuple[str, UUID]] = Counter()
    collection_ids = {
        item_id
        for item_id in await session.scalars(
            select(CollectionItem.catalogue_item_id).where(
                CollectionItem.owner_user_id == user_id,
                CollectionItem.catalogue_item_id.is_not(None),
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            )
        )
        if item_id is not None
    }
    collection_contexts = await _catalogue_contexts(session, collection_ids)
    collection_terms = [
        term
        for context in collection_contexts.values()
        for term in scale_model_interest_extractor.extract(context)
    ]
    collection_term_ids = await _term_ids(session, set(collection_terms))
    for term in collection_terms:
        term_id = collection_term_ids.get(term)
        if term_id is not None:
            evidence[("collection", term_id)] += 1

    source_queries = {
        "saved_post": select(PostInterestTerm.term_id)
        .join(SavedPost, SavedPost.post_id == PostInterestTerm.post_id)
        .where(SavedPost.user_id == user_id),
        "reaction": select(PostInterestTerm.term_id)
        .join(PostReaction, PostReaction.post_id == PostInterestTerm.post_id)
        .where(PostReaction.user_id == user_id),
        "comment": select(PostInterestTerm.term_id)
        .join(PostComment, PostComment.post_id == PostInterestTerm.post_id)
        .where(
            PostComment.author_user_id == user_id,
            PostComment.deleted_at.is_(None),
            PostComment.moderation_removed_at.is_(None),
        ),
        "authored_post": select(PostInterestTerm.term_id)
        .join(Post, Post.id == PostInterestTerm.post_id)
        .where(
            Post.author_user_id == user_id,
            Post.deleted_at.is_(None),
            Post.moderation_removed_at.is_(None),
        ),
    }
    for source, statement in source_queries.items():
        for term_id in await session.scalars(statement):
            evidence[(source, term_id)] += 1

    await session.execute(delete(UserInterestSignal).where(UserInterestSignal.user_id == user_id))
    values = []
    for (source, term_id), count in sorted(
        evidence.items(), key=lambda row: (row[0][0], row[0][1].hex)
    ):
        bounded = Decimal(1 + math.log2(count))
        strength = (SOURCE_WEIGHTS[source] * bounded).quantize(Decimal("0.001"))
        values.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "term_id": term_id,
                "source_kind": source,
                "evidence_count": count,
                "strength": strength,
                "profile_version": PROFILE_VERSION,
            }
        )
    if values:
        await session.execute(pg_insert(UserInterestSignal).values(values))
    return len(values)


async def rebuild_all_interests(
    session: AsyncSession,
    *,
    batch_size: int = 200,
    after_post_id: UUID | None = None,
    after_user_id: UUID | None = None,
) -> dict[str, int | str | None]:
    """Idempotent operator/backfill path; callers commit each bounded invocation."""

    post_filters: list[ColumnElement[bool]] = [
        Post.deleted_at.is_(None),
        Post.moderation_removed_at.is_(None),
    ]
    if after_post_id is not None:
        post_filters.append(Post.id > after_post_id)
    post_ids = list(
        await session.scalars(
            select(Post.id).where(*post_filters).order_by(Post.id).limit(batch_size)
        )
    )
    post_terms = await rebuild_post_interests(session, post_ids)
    user_filters: list[ColumnElement[bool]] = [User.deleted_at.is_(None)]
    if after_user_id is not None:
        user_filters.append(User.id > after_user_id)
    user_ids = list(
        await session.scalars(
            select(User.id).where(*user_filters).order_by(User.id).limit(batch_size)
        )
    )
    user_signals = 0
    for user_id in user_ids:
        user_signals += await rebuild_user_interests(session, user_id)
    return {
        "posts_reconciled": len(post_ids),
        "post_terms": post_terms,
        "users_reconciled": len(user_ids),
        "user_signals": user_signals,
        "next_post_id": str(post_ids[-1]) if len(post_ids) == batch_size else None,
        "next_user_id": str(user_ids[-1]) if len(user_ids) == batch_size else None,
    }
