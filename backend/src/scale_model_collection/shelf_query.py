"""Owner-scoped garage projection. Resolve shelf labels before filtering and paging."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import Numeric, and_, case, cast, func, or_, select, true, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select, Subquery

from scale_model_collection.catalogue_presentation_groups import (
    public_saratov_item_ids,
    saratov_copy_predicate,
    saratov_label,
)
from scale_model_collection.catalogue_search import vehicle_text_predicate
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    Collection,
    CollectionItem,
    LifecycleStatus,
)
from scale_model_collection.security import utcnow

ShelfView = Literal["collection", "duplicates", "archive", "trash"]
ShelfOrder = Literal["catalogue", "title", "article"]


@dataclass(frozen=True, slots=True)
class ShelfRow:
    item: CollectionItem
    manufacturer: str | None
    manufacturer_id: UUID | None
    saratov: bool
    catalogue_id: UUID | None
    scale: str | None
    issue_number: str | None


def _maker_aliases() -> Subquery:
    """Only turn free text into a link when one published maker matches."""
    maker = CatalogueManufacturer
    names = union_all(
        *(
            select(func.lower(func.btrim(label)).label("name"), maker.id).where(
                maker.editorial_state == "published", label.is_not(None)
            )
            for label in (maker.name, maker.display_name_ru, maker.display_name_en)
        )
    ).subquery()
    return (
        # HAVING guarantees all aggregate entries refer to the same maker.
        select(names.c.name, func.array_agg(names.c.id)[1].label("id"))
        .group_by(names.c.name)
        .having(func.count(names.c.id.distinct()) == 1)
        .subquery()
    )


@lru_cache(maxsize=2)
def _section_projection(locale: str) -> Select[Any]:
    """Reuse only the immutable SQL expression tree, never owner values or query results."""
    copy, ref, maker = CollectionItem, CatalogueItem, CatalogueManufacturer
    aliases = _maker_aliases()
    raw = func.nullif(func.btrim(copy.model_manufacturer), "")
    public = (
        select(
            ref.id,
            func.concat_ws(" ", ref.name, ref.display_name_ru, ref.display_name_en).label(
                "catalogue_titles"
            ),
            ref.manufacturer_id,
            ref.display_order,
            ref.article_number,
            ref.issue_number,
            CatalogueScale.display_name.label("scale"),
        )
        .join(maker, maker.id == ref.manufacturer_id)
        .outerjoin(CatalogueScale, CatalogueScale.id == ref.scale_id)
        .where(
            ref.editorial_state == "published",
            ref.merged_into_id.is_(None),
            maker.editorial_state == "published",
        )
    ).subquery()
    display = maker.display_name_ru if locale == "ru" else maker.display_name_en
    use_maker = and_(
        maker.id.is_not(None),
        or_(
            copy.catalogue_item_id.is_(None),
            raw.is_(None),
            raw == maker.name,
            raw == maker.display_name_ru,
            raw == maker.display_name_en,
        ),
    )
    return (
        select(
            copy,
            public.c.id.label("catalogue_id"),
            public.c.catalogue_titles,
            # PostgreSQL hashes this small, uncorrelated membership set once.
            # Only matching links and manual entries need the full label check.
            case(
                (
                    or_(
                        copy.catalogue_item_id.is_(None),
                        copy.catalogue_item_id.in_(public_saratov_item_ids()),
                    ),
                    saratov_copy_predicate(),
                ),
                else_=False,
            ).label("saratov"),
            case(
                (use_maker, func.coalesce(func.nullif(func.btrim(display), ""), maker.name)),
                else_=raw,
            ).label("maker"),
            case((use_maker, maker.id)).label("maker_id"),
            func.coalesce(copy.scale, public.c.scale).label("display_scale"),
            func.coalesce(copy.issue_number, public.c.issue_number).label("issue"),
            func.coalesce(
                copy.article_number,
                public.c.article_number,
                copy.issue_number,
                public.c.issue_number,
                copy.model_number,
            ).label("number"),
            public.c.display_order,
        )
        .select_from(copy)
        .join(Collection, Collection.id == copy.collection_id)
        .outerjoin(public, public.c.id == copy.catalogue_item_id)
        .outerjoin(
            aliases, and_(copy.catalogue_item_id.is_(None), aliases.c.name == func.lower(raw))
        )
        .outerjoin(maker, maker.id == func.coalesce(public.c.manufacturer_id, aliases.c.id))
    )


def section_rows(owner: UUID, section: ShelfView | None, locale: str) -> Subquery:
    copy = CollectionItem
    base = _section_projection(locale).where(
        copy.owner_user_id == owner,
        Collection.owner_user_id == owner,
        Collection.archived_at.is_(None),
    )
    if section is None:
        base = base.where(copy.deleted_at.is_(None))
    elif section == "trash":
        base = base.where(copy.deleted_at.is_not(None), copy.purge_after > utcnow())
    elif section == "archive":
        base = base.where(copy.deleted_at.is_(None), copy.lifecycle_status != LifecycleStatus.OWNED)
    else:
        base = base.where(
            copy.deleted_at.is_(None),
            copy.archived_at.is_(None),
            copy.lifecycle_status == LifecycleStatus.OWNED,
            copy.holding_role == ("duplicate" if section == "duplicates" else "collection"),
        )
    # Keep PostgreSQL from flattening this projection and repeating the
    # correlated Saratov checks for the card, window and partition label.
    rows = base.offset(0).subquery()
    # Match the grouping seen on the shelf, including across page boundaries.
    # Only the display label is normalized. The owner's original text is untouched.
    label = case((rows.c.saratov, saratov_label(locale)), else_=rows.c.maker)
    cleaned = func.nullif(func.btrim(func.regexp_replace(label, "[[:space:]]+", " ", "g")), "")
    manufacturer = func.min(cleaned).over(partition_by=func.lower(cleaned))
    return select(rows, manufacturer.label("manufacturer")).subquery()


async def query_shelf(
    session: AsyncSession,
    owner: UUID,
    *,
    section: ShelfView,
    locale: str,
    page: int,
    page_size: int,
    q: str,
    manufacturer: str,
    sort: ShelfOrder,
    include_manufacturers: bool,
    missing_manufacturer: bool = False,
) -> tuple[list[ShelfRow], int, dict[str, int] | None]:
    rows = section_rows(owner, section, locale)
    r = rows.c
    # The owner-scoped projection already contains each copy. Joining it back
    # to the entire shelf can repeat the window calculation once per item
    # before PostgreSQL has fresh statistics after a bulk import.
    copy = aliased(CollectionItem, rows)
    query = (
        select(
            copy, r.manufacturer, r.maker_id, r.saratov, r.catalogue_id, r.display_scale, r.issue
        )
        .select_from(rows)
        .where(copy.owner_user_id == owner)
    )
    selected: ColumnElement[bool] = true()
    if missing_manufacturer:
        selected = r.manufacturer.is_(None)
    elif manufacturer.strip():
        selected = func.lower(r.manufacturer) == func.lower(" ".join(manufacturer.split()))
    terms: list[ColumnElement[bool]] = []
    # Search literal words (including % and _) in visible and owner-supplied model fields.
    if q.strip():
        values = func.concat_ws(
            " ",
            copy.name,
            r.catalogue_titles,
            copy.prototype_brand,
            copy.prototype_model,
            copy.model_manufacturer,
            r.manufacturer,
            copy.model_number,
            copy.article_number,
            r.number,
            r.issue,
            copy.series,
            r.display_scale,
            copy.colour,
            copy.description,
            copy.catalogue_selection["family_number"].astext,
            *(
                copy.catalogue_selection[key][locale].astext
                for key in ("generation", "execution", "colour")
            ),
        )
        for word in dict.fromkeys(q.split()):
            matches = vehicle_text_predicate(word)
            terms.append(matches(values))

    order: list[Any] = [func.lower(r.manufacturer).nulls_last()]
    if sort == "article":
        # Owner-entered article numbers can exceed a 32-bit catalogue integer.
        order.extend(
            [
                func.lower(func.regexp_replace(r.number, r"[0-9].*$", "")).nulls_last(),
                cast(func.substring(r.number, r"([0-9]+)"), Numeric).nulls_last(),
                func.lower(r.number),
            ]
        )
    elif sort == "catalogue":
        order.append(copy.deleted_at.desc() if section == "trash" else r.display_order.nulls_last())
    unfiltered_first = (
        page == 1 and not terms and not missing_manufacturer and not manufacturer.strip()
    )
    cards = query.where(selected, *terms).order_by(*order, func.lower(copy.name), copy.id)
    # When all copies fit the first page, the cards themselves give us every
    # maker count. Rank labels in PostgreSQL so the picker follows the same
    # collation as the grouped query, independently of the card sort order.
    if include_manufacturers and unfiltered_first:
        cards = cards.add_columns(func.dense_rank().over(order_by=r.manufacturer))
    result = await session.execute(
        cards.offset((page - 1) * page_size).limit(page_size + 1 if unfiltered_first else page_size)
    )
    records = result.all()
    items = [ShelfRow(*row[:7]) for row in records[:page_size]]
    if unfiltered_first and len(records) <= page_size:
        counts = None
        if include_manufacturers:
            counts = dict(Counter(row[1] or "" for row in sorted(records, key=lambda row: row[-1])))
        return items, len(items), counts

    # Count matches on the entire section, keeping zero-count choices visible.
    # Use the same SQL predicate for the selected count and the paged cards.
    if include_manufacturers:
        count = func.count().filter(*terms) if terms else func.count()
        groups = await session.execute(
            query.with_only_columns(r.manufacturer, count, selected)
            .group_by(r.manufacturer)
            .order_by(r.manufacturer)
        )
        counts = {}
        total = 0
        for label, amount, matches_maker in groups.tuples():
            counts[label or ""] = amount
            if matches_maker:
                total += amount
    else:
        counts = None
        total = int(
            await session.scalar(
                select(func.count()).select_from(query.where(selected, *terms).subquery())
            )
            or 0
        )
    return items, total, counts
