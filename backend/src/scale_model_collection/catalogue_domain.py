"""Global Catalogue normalization and controlled mutation helpers."""

import re
import unicodedata
from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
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

    async def create_brand(self, name: str) -> CatalogueBrand:
        display, normalized = normalize_catalogue_name(name, maximum_length=160)
        row = CatalogueBrand(name=display, normalized_name=normalized)
        self._session.add(row)
        await self._session.flush()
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

    async def create_scale(self, denominator: int) -> CatalogueScale:
        if denominator <= 0:
            raise ValueError("catalogue scale denominator must be positive")
        row = CatalogueScale(denominator=denominator, display_name=f"1:{denominator}")
        self._session.add(row)
        await self._session.flush()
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
