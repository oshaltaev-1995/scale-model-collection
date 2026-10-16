"""Bounded, idempotent reconciliation for reviewed Catalogue search aliases."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.models import CatalogueAlias, CatalogueItem


class CatalogueSearchAliasError(RuntimeError):
    """The reviewed alias manifest cannot be applied safely."""


class CatalogueSearchAliasEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    catalogue_item_id: UUID
    expected_name: str = Field(min_length=1, max_length=240)
    aliases: list[str] = Field(min_length=1, max_length=20)
    evidence: list[str] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def aliases_are_normalized_unique(self) -> CatalogueSearchAliasEntry:
        normalized = [normalize_catalogue_name(alias)[1] for alias in self.aliases]
        if len(normalized) != len(set(normalized)):
            raise ValueError("aliases must be unique after Catalogue normalization")
        if any(not reference.startswith("reference/catalogue/") for reference in self.evidence):
            raise ValueError("alias evidence must reference a bounded Catalogue source")
        return self


class CatalogueSearchAliasManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["catalogue-search-aliases-v1"]
    entries: list[CatalogueSearchAliasEntry] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def item_identities_are_unique(self) -> CatalogueSearchAliasManifest:
        identities = [entry.catalogue_item_id for entry in self.entries]
        if len(identities) != len(set(identities)):
            raise ValueError("Catalogue search alias targets must be unique")
        return self


@dataclass(frozen=True)
class CatalogueSearchAliasResult:
    applied: bool
    target_count: int
    requested_alias_count: int
    existing_alias_count: int
    inserted_alias_count: int
    pending_alias_count: int


def load_catalogue_search_alias_manifest(path: Path) -> CatalogueSearchAliasManifest:
    try:
        return CatalogueSearchAliasManifest.model_validate_json(path.read_bytes())
    except (OSError, ValidationError, json.JSONDecodeError) as exc:
        raise CatalogueSearchAliasError("invalid Catalogue search alias manifest") from exc


async def reconcile_catalogue_search_aliases(
    session: AsyncSession,
    manifest: CatalogueSearchAliasManifest,
    *,
    apply: bool,
) -> CatalogueSearchAliasResult:
    """Verify exact targets and append only missing reviewed aliases in the caller transaction."""

    requested = existing = inserted = pending = 0
    for entry in manifest.entries:
        statement = select(CatalogueItem).where(CatalogueItem.id == entry.catalogue_item_id)
        if apply:
            statement = statement.with_for_update()
        item = await session.scalar(statement)
        if item is None:
            raise CatalogueSearchAliasError(
                f"Catalogue search alias target is missing: {entry.catalogue_item_id}"
            )
        if item.merged_into_id is not None:
            raise CatalogueSearchAliasError(
                f"Catalogue search alias target is merged: {entry.catalogue_item_id}"
            )
        if item.normalized_name != normalize_catalogue_name(entry.expected_name)[1]:
            raise CatalogueSearchAliasError(
                f"Catalogue search alias target name changed: {entry.catalogue_item_id}"
            )

        current = set(
            (
                await session.execute(
                    select(CatalogueAlias.normalized_value).where(
                        CatalogueAlias.catalogue_item_id == entry.catalogue_item_id
                    )
                )
            ).scalars()
        )
        for alias in entry.aliases:
            requested += 1
            display, normalized = normalize_catalogue_name(alias)
            if normalized in current:
                existing += 1
                continue
            pending += 1
            if apply:
                session.add(
                    CatalogueAlias(
                        catalogue_item_id=entry.catalogue_item_id,
                        value=display,
                        normalized_value=normalized,
                    )
                )
                current.add(normalized)
                inserted += 1
        if apply:
            await session.flush()

    return CatalogueSearchAliasResult(
        applied=apply,
        target_count=len(manifest.entries),
        requested_alias_count=requested,
        existing_alias_count=existing,
        inserted_alias_count=inserted,
        pending_alias_count=pending,
    )
