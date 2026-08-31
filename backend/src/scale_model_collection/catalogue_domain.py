"""Global Catalogue normalization and controlled mutation helpers."""

import re
import unicodedata
from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueBrand,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSourceRecord,
)

CATALOGUE_NAME_MAX_LENGTH = 240
CATALOGUE_NORMALIZED_NAME_MAX_LENGTH = 500

_WHITESPACE = re.compile(r"\s+")


def normalize_catalogue_name(
    value: str,
    *,
    maximum_length: int = CATALOGUE_NAME_MAX_LENGTH,
) -> tuple[str, str]:
    """Return preserved display spelling and a Unicode-safe identity key."""

    if any(unicodedata.category(character) == "Cc" for character in value):
        raise ValueError("catalogue names cannot contain control characters")
    display_name = _WHITESPACE.sub(" ", unicodedata.normalize("NFC", value).strip())
    if not display_name:
        raise ValueError("catalogue name must not be blank")
    if len(display_name) > maximum_length:
        raise ValueError(f"catalogue name must not exceed {maximum_length} characters")
    normalized_name = _WHITESPACE.sub(
        " ", unicodedata.normalize("NFKC", display_name).casefold().strip()
    )
    if not normalized_name or len(normalized_name) > CATALOGUE_NORMALIZED_NAME_MAX_LENGTH:
        raise ValueError("normalized catalogue name is invalid")
    return display_name, normalized_name


def clean_optional_catalogue_text(value: str | None, *, maximum_length: int) -> str | None:
    """Clean optional Catalogue text without changing punctuation or script."""

    if value is None:
        return None
    display, _ = normalize_catalogue_name(value, maximum_length=maximum_length)
    return display


class CatalogueMutationService:
    """Internal/service-only Catalogue mutation boundary for tests and future ingestion.

    P3.1 deliberately does not expose ordinary collector write endpoints. Callers own the
    surrounding transaction so a future reviewed ingestion workflow can compose mutations.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_manufacturer(self, name: str) -> CatalogueManufacturer:
        display, normalized = normalize_catalogue_name(name, maximum_length=200)
        row = CatalogueManufacturer(name=display, normalized_name=normalized)
        self._session.add(row)
        await self._session.flush()
        return row

    async def resolve_or_create_manufacturer(self, name: str) -> CatalogueManufacturer:
        display, normalized = normalize_catalogue_name(name, maximum_length=200)
        row_id = await self._session.scalar(
            postgresql_insert(CatalogueManufacturer)
            .values(id=uuid4(), name=display, normalized_name=normalized)
            .on_conflict_do_nothing(index_elements=[CatalogueManufacturer.normalized_name])
            .returning(CatalogueManufacturer.id)
        )
        row = await self._session.scalar(
            select(CatalogueManufacturer).where(
                CatalogueManufacturer.id == row_id
                if row_id is not None
                else CatalogueManufacturer.normalized_name == normalized
            )
        )
        if row is None:
            raise RuntimeError("catalogue manufacturer resolution failed")
        return row

    async def create_brand(self, name: str) -> CatalogueBrand:
        display, normalized = normalize_catalogue_name(name, maximum_length=160)
        row = CatalogueBrand(name=display, normalized_name=normalized)
        self._session.add(row)
        await self._session.flush()
        return row

    async def resolve_or_create_brand(self, name: str) -> CatalogueBrand:
        display, normalized = normalize_catalogue_name(name, maximum_length=160)
        row_id = await self._session.scalar(
            postgresql_insert(CatalogueBrand)
            .values(id=uuid4(), name=display, normalized_name=normalized)
            .on_conflict_do_nothing(index_elements=[CatalogueBrand.normalized_name])
            .returning(CatalogueBrand.id)
        )
        row = await self._session.scalar(
            select(CatalogueBrand).where(
                CatalogueBrand.id == row_id
                if row_id is not None
                else CatalogueBrand.normalized_name == normalized
            )
        )
        if row is None:
            raise RuntimeError("catalogue brand resolution failed")
        return row

    async def create_series(self, manufacturer_id: UUID, name: str) -> CatalogueSeries:
        display, normalized = normalize_catalogue_name(name, maximum_length=200)
        row = CatalogueSeries(
            manufacturer_id=manufacturer_id,
            name=display,
            normalized_name=normalized,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def resolve_or_create_series(self, manufacturer_id: UUID, name: str) -> CatalogueSeries:
        display, normalized = normalize_catalogue_name(name, maximum_length=200)
        row_id = await self._session.scalar(
            postgresql_insert(CatalogueSeries)
            .values(
                id=uuid4(),
                manufacturer_id=manufacturer_id,
                name=display,
                normalized_name=normalized,
            )
            .on_conflict_do_nothing(
                index_elements=[CatalogueSeries.manufacturer_id, CatalogueSeries.normalized_name]
            )
            .returning(CatalogueSeries.id)
        )
        predicates = (
            (CatalogueSeries.id == row_id,)
            if row_id is not None
            else (
                CatalogueSeries.manufacturer_id == manufacturer_id,
                CatalogueSeries.normalized_name == normalized,
            )
        )
        row = await self._session.scalar(select(CatalogueSeries).where(*predicates))
        if row is None:
            raise RuntimeError("catalogue series resolution failed")
        return row

    async def create_scale(self, denominator: int) -> CatalogueScale:
        if denominator <= 0:
            raise ValueError("catalogue scale denominator must be positive")
        row = CatalogueScale(denominator=denominator, display_name=f"1:{denominator}")
        self._session.add(row)
        await self._session.flush()
        return row

    async def resolve_or_create_scale(self, denominator: int) -> CatalogueScale:
        if denominator <= 0:
            raise ValueError("catalogue scale denominator must be positive")
        row_id = await self._session.scalar(
            postgresql_insert(CatalogueScale)
            .values(id=uuid4(), denominator=denominator, display_name=f"1:{denominator}")
            .on_conflict_do_nothing(index_elements=[CatalogueScale.denominator])
            .returning(CatalogueScale.id)
        )
        row = await self._session.scalar(
            select(CatalogueScale).where(
                CatalogueScale.id == row_id
                if row_id is not None
                else CatalogueScale.denominator == denominator
            )
        )
        if row is None:
            raise RuntimeError("catalogue scale resolution failed")
        return row

    async def create_item(
        self,
        *,
        manufacturer_id: UUID,
        name: str,
        brand_id: UUID | None = None,
        series_id: UUID | None = None,
        scale_id: UUID | None = None,
        article_number: str | None = None,
        issue_number: str | None = None,
        prototype_model: str | None = None,
        colour_name: str | None = None,
        release_date: date | None = None,
    ) -> CatalogueItem:
        display, normalized = normalize_catalogue_name(name)
        row = CatalogueItem(
            manufacturer_id=manufacturer_id,
            brand_id=brand_id,
            series_id=series_id,
            scale_id=scale_id,
            name=display,
            normalized_name=normalized,
            article_number=clean_optional_catalogue_text(article_number, maximum_length=100),
            issue_number=clean_optional_catalogue_text(issue_number, maximum_length=64),
            prototype_model=clean_optional_catalogue_text(prototype_model, maximum_length=200),
            colour_name=clean_optional_catalogue_text(colour_name, maximum_length=100),
            release_date=release_date,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def add_alias(self, catalogue_item_id: UUID, value: str) -> CatalogueAlias:
        display, normalized = normalize_catalogue_name(value)
        row = CatalogueAlias(
            catalogue_item_id=catalogue_item_id,
            value=display,
            normalized_value=normalized,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def resolve_or_create_alias(self, catalogue_item_id: UUID, value: str) -> CatalogueAlias:
        display, normalized = normalize_catalogue_name(value)
        row_id = await self._session.scalar(
            postgresql_insert(CatalogueAlias)
            .values(
                id=uuid4(),
                catalogue_item_id=catalogue_item_id,
                value=display,
                normalized_value=normalized,
            )
            .on_conflict_do_nothing(
                index_elements=[CatalogueAlias.catalogue_item_id, CatalogueAlias.normalized_value]
            )
            .returning(CatalogueAlias.id)
        )
        predicates = (
            (CatalogueAlias.id == row_id,)
            if row_id is not None
            else (
                CatalogueAlias.catalogue_item_id == catalogue_item_id,
                CatalogueAlias.normalized_value == normalized,
            )
        )
        row = await self._session.scalar(select(CatalogueAlias).where(*predicates))
        if row is None:
            raise RuntimeError("catalogue alias resolution failed")
        return row

    async def update_item_allowlisted(
        self, item: CatalogueItem, changes: dict[str, object]
    ) -> CatalogueItem:
        """Apply only the ingestion-approved canonical fields; clearing is forbidden."""

        allowed = {
            "manufacturer_id",
            "brand_id",
            "series_id",
            "scale_id",
            "name",
            "article_number",
            "issue_number",
            "prototype_model",
            "colour_name",
            "release_date",
        }
        if not changes.keys() <= allowed or any(value is None for value in changes.values()):
            raise ValueError("unsupported or clearing Catalogue item update")
        for field, value in changes.items():
            if field == "name":
                display, normalized = normalize_catalogue_name(str(value))
                item.name = display
                item.normalized_name = normalized
            elif field == "article_number":
                item.article_number = clean_optional_catalogue_text(str(value), maximum_length=100)
            elif field == "issue_number":
                item.issue_number = clean_optional_catalogue_text(str(value), maximum_length=64)
            elif field == "prototype_model":
                item.prototype_model = clean_optional_catalogue_text(str(value), maximum_length=200)
            elif field == "colour_name":
                item.colour_name = clean_optional_catalogue_text(str(value), maximum_length=100)
            else:
                setattr(item, field, value)
        await self._session.flush()
        return item

    async def create_or_update_source_link(
        self,
        *,
        source_record: CatalogueSourceRecord,
        catalogue_item_id: UUID,
        mark_applied: bool,
    ) -> CatalogueItemSourceLink:
        existing = await self._session.scalar(
            select(CatalogueItemSourceLink)
            .where(
                CatalogueItemSourceLink.source_id == source_record.source_id,
                CatalogueItemSourceLink.source_record_key == source_record.source_record_key,
            )
            .with_for_update()
        )
        if existing is not None:
            if existing.catalogue_item_id != catalogue_item_id:
                raise ValueError("CATALOGUE_APPLY_CONFLICT")
            existing.latest_seen_record_id = source_record.id
            if mark_applied:
                existing.last_applied_record_id = source_record.id
            await self._session.flush()
            return existing
        link_id = uuid4()
        inserted_id = await self._session.scalar(
            postgresql_insert(CatalogueItemSourceLink)
            .values(
                id=link_id,
                source_id=source_record.source_id,
                source_record_key=source_record.source_record_key,
                catalogue_item_id=catalogue_item_id,
                first_seen_record_id=source_record.id,
                latest_seen_record_id=source_record.id,
                last_applied_record_id=source_record.id if mark_applied else None,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    CatalogueItemSourceLink.source_id,
                    CatalogueItemSourceLink.source_record_key,
                ]
            )
            .returning(CatalogueItemSourceLink.id)
        )
        link = await self._session.scalar(
            select(CatalogueItemSourceLink)
            .where(
                CatalogueItemSourceLink.id == inserted_id
                if inserted_id is not None
                else (CatalogueItemSourceLink.source_id == source_record.source_id)
                & (CatalogueItemSourceLink.source_record_key == source_record.source_record_key)
            )
            .with_for_update()
        )
        if link is None or link.catalogue_item_id != catalogue_item_id:
            raise ValueError("CATALOGUE_APPLY_CONFLICT")
        link.latest_seen_record_id = source_record.id
        if mark_applied:
            link.last_applied_record_id = source_record.id
        await self._session.flush()
        return link
