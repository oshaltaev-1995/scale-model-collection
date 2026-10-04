"""Sanitized, deterministic P3.2c Saratov Catalogue source adapter."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from scale_model_collection.catalogue_ingestion import (
    AdapterParseFailed,
    AdapterUnavailable,
    CatalogueSourceConfig,
    CatalogueSourceRecordInput,
    HistoricalPeriodInput,
    SaratovArticleAssignmentFact,
    SaratovCatalogueSourceFacts,
    SaratovPriceEvidenceFact,
    SaratovProductionAssignmentFact,
    SaratovVariantFact,
    SourceSnapshot,
)

SARATOV_SOURCE_KEY = "saratov.project-curated-workbook"
SARATOV_ADAPTER_KEY = "structured-file.saratov-curated-workbook"
SARATOV_PARSER_VERSION = "saratov-curated-workbook-2"
SARATOV_WORKBOOK_SHA256 = "1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081"

_PRIVATE_KEY_FRAGMENTS = (
    "seller",
    "acquisition",
    "valuation",
    "purchase_amount",
    "box_amount",
    "private_note",
    "condition",
    "restoration",
)


class ManifestVariant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=500)
    designation: str | None = Field(default=None, max_length=240)
    execution_type: Literal[
        "decoration", "packaging", "material", "bundle", "transitional", "other"
    ]


class ManifestPrice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=500)
    amount: Decimal = Field(gt=0, max_digits=20, decimal_places=4)
    raw_price_text: str = Field(min_length=1, max_length=100)
    currency_code: Literal["SUR"] = "SUR"
    period: HistoricalPeriodInput | None = None


class ManifestArticle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=500)
    code: str = Field(min_length=1, max_length=100)
    variant_key: str | None = Field(default=None, max_length=500)
    sequence_ordinal: int | None = Field(default=None, ge=1)
    period: HistoricalPeriodInput | None = None
    prices: list[ManifestPrice] = Field(default_factory=list, max_length=20)


class ManifestProduction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=500)
    manufacturer: str = Field(min_length=1, max_length=200)
    role: Literal["designed_by", "tooling_owner", "produced_by", "assembled_by", "other"]
    variant_key: str | None = Field(default=None, max_length=500)
    sequence_ordinal: int | None = Field(default=None, ge=1)
    period: HistoricalPeriodInput | None = None


class ManifestEvidenceSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=8, max_length=2048)
    source_type: str = Field(min_length=1, max_length=100)
    quality: str = Field(min_length=1, max_length=100)
    use: str = Field(min_length=1, max_length=160)
    note: str = Field(min_length=1, max_length=1000)


class ManifestPlannedNumber(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number: str = Field(min_length=2, max_length=8)
    intended_identity: str = Field(min_length=1, max_length=240)
    status: str = Field(min_length=1, max_length=100)
    later_unnumbered_identity: str | None = Field(default=None, max_length=240)
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    note: str = Field(min_length=1, max_length=1000)


class ManifestLineageEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    relation: str = Field(min_length=1, max_length=160)
    period: str = Field(min_length=1, max_length=160)
    evidence_ids: list[str] = Field(default_factory=list, max_length=20)
    note: str | None = Field(default=None, max_length=1000)


class ManifestCandidateDisposition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identity: str = Field(min_length=1, max_length=240)
    reason: str = Field(min_length=1, max_length=1000)


class ManifestRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_key: str = Field(min_length=1, max_length=500)
    catalogue_key: str = Field(min_length=1, max_length=200)
    model_number: str | None = Field(default=None, max_length=32)
    name: str = Field(min_length=1, max_length=240)
    primary_manufacturer: str = Field(min_length=1, max_length=200)
    curation_status: Literal["approved", "conflict"] = "approved"
    workbook_rows: list[int] = Field(default_factory=list, max_length=200)
    external_sources: list[str] = Field(default_factory=list, max_length=20)
    evidence_ids: list[str] = Field(default_factory=list, max_length=20)
    variants: list[ManifestVariant] = Field(default_factory=list, max_length=50)
    articles: list[ManifestArticle] = Field(default_factory=list, max_length=100)
    production: list[ManifestProduction] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def references_are_local_and_unique(self) -> ManifestRecord:
        variant_keys = [variant.key for variant in self.variants]
        article_keys = [article.key for article in self.articles]
        price_keys = [price.key for article in self.articles for price in article.prices]
        production_keys = [assignment.key for assignment in self.production]
        for keys in (variant_keys, article_keys, price_keys, production_keys):
            if len(keys) != len(set(keys)):
                raise ValueError("duplicate Saratov source fact key")
        known_variants = set(variant_keys)
        if any(
            key is not None and key not in known_variants
            for key in (
                *(article.variant_key for article in self.articles),
                *(assignment.variant_key for assignment in self.production),
            )
        ):
            raise ValueError("Saratov fact references an unknown variant")
        if any(not url.startswith("https://") for url in self.external_sources):
            raise ValueError("Saratov external references must use HTTPS")
        return self


class SaratovManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["saratov-curated-v2"]
    source_key: Literal["saratov.project-curated-workbook"]
    parser_version: Literal["saratov-curated-workbook-2"]
    source_workbook_sha256: Literal[
        "1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081"
    ]
    source_complete: Literal[False]
    reserved_numbers: list[str]
    planned_numbers: list[ManifestPlannedNumber]
    manufacturing_lineage: list[ManifestLineageEntry]
    lineage_uncertain_candidates: list[ManifestCandidateDisposition]
    rejected_candidate_identities: list[ManifestCandidateDisposition]
    evidence_sources: list[ManifestEvidenceSource]
    records: list[ManifestRecord]

    @model_validator(mode="after")
    def stable_identities_are_unique(self) -> SaratovManifest:
        record_keys = [record.source_record_key for record in self.records]
        catalogue_keys = [record.catalogue_key for record in self.records]
        if len(record_keys) != len(set(record_keys)) or len(catalogue_keys) != len(
            set(catalogue_keys)
        ):
            raise ValueError("duplicate Saratov manifest identity")
        reserved = set(self.reserved_numbers)
        if reserved != {"A28", "A29", "A30", "A33", "A43"}:
            raise ValueError("Saratov reserved-number policy changed without review")
        if any(
            record.curation_status == "approved" and record.model_number in reserved
            for record in self.records
        ):
            raise ValueError("reserved Saratov number cannot create a Catalogue item")
        evidence_ids = [source.id for source in self.evidence_sources]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("duplicate Saratov evidence identity")
        known_evidence = set(evidence_ids)
        used_evidence = {
            evidence_id
            for values in (
                *(record.evidence_ids for record in self.records),
                *(number.evidence_ids for number in self.planned_numbers),
                *(entry.evidence_ids for entry in self.manufacturing_lineage),
            )
            for evidence_id in values
        }
        if not used_evidence <= known_evidence:
            raise ValueError("Saratov manifest references unknown evidence")
        if {number.number for number in self.planned_numbers} != reserved:
            raise ValueError("planned Saratov numbers must exactly explain the reserved set")
        return self


def _contains_private_key(value: object) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            normalized = str(key).casefold().replace("-", "_")
            if any(fragment in normalized for fragment in _PRIVATE_KEY_FRAGMENTS):
                return True
            if _contains_private_key(nested):
                return True
    elif isinstance(value, list):
        return any(_contains_private_key(nested) for nested in value)
    return False


def load_saratov_manifest(payload: bytes) -> SaratovManifest:
    try:
        decoded = json.loads(payload)
        if _contains_private_key(decoded):
            raise ValueError("private Collection field in Saratov manifest")
        return SaratovManifest.model_validate(decoded)
    except (json.JSONDecodeError, TypeError, ValueError, ValidationError) as exc:
        raise AdapterParseFailed from exc


class SaratovCuratedWorkbookAdapter:
    adapter_key = SARATOV_ADAPTER_KEY
    parser_version = SARATOV_PARSER_VERSION

    def __init__(
        self,
        *,
        manifest_path: Path | None = None,
        private_workbook_path: Path | None = None,
    ) -> None:
        repository_root = Path(__file__).resolve().parents[3]
        self._manifest_path = manifest_path or (
            repository_root / "reference" / "catalogue" / "saratov-curated-v2.json"
        )
        self._private_workbook_path = private_workbook_path or (
            repository_root / "reference" / "private" / "collection-reference.xlsx"
        )

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.source_key != SARATOV_SOURCE_KEY or source.adapter_key != self.adapter_key:
            raise AdapterUnavailable
        try:
            manifest_payload = await asyncio.to_thread(self._manifest_path.read_bytes)
            manifest = load_saratov_manifest(manifest_payload)
        except OSError as exc:
            raise AdapterUnavailable from exc
        warnings: tuple[dict[str, object], ...] = ()
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        try:
            payload = await asyncio.to_thread(self._private_workbook_path.read_bytes)
        except OSError:
            payload = manifest_payload
            media_type = "application/json"
            warnings = (
                {
                    "code": "SARATOV_SANITIZED_MANIFEST_FALLBACK",
                    "source_workbook_sha256": manifest.source_workbook_sha256,
                },
            )
        else:
            if hashlib.sha256(payload).hexdigest() != SARATOV_WORKBOOK_SHA256:
                raise AdapterParseFailed
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=payload,
            media_type=media_type,
            complete=False,
            warnings=warnings,
            parse_payload=manifest_payload,
        )

    def parse(
        self, source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> list[CatalogueSourceRecordInput]:
        if source.source_key != SARATOV_SOURCE_KEY or snapshot.complete:
            raise AdapterParseFailed
        manifest = load_saratov_manifest(snapshot.parse_payload or snapshot.payload)
        records: list[CatalogueSourceRecordInput] = []
        for record in manifest.records:
            variants = [
                SaratovVariantFact(
                    source_fact_key=variant.key,
                    designation=variant.designation,
                    execution_type=variant.execution_type,
                )
                for variant in record.variants
            ]
            articles: list[SaratovArticleAssignmentFact] = []
            prices: list[SaratovPriceEvidenceFact] = []
            for article in record.articles:
                articles.append(
                    SaratovArticleAssignmentFact(
                        source_fact_key=article.key,
                        article_code=article.code,
                        variant_source_fact_key=article.variant_key,
                        sequence_ordinal=article.sequence_ordinal,
                        period=article.period,
                    )
                )
                prices.extend(
                    SaratovPriceEvidenceFact(
                        source_fact_key=price.key,
                        amount=price.amount,
                        currency_code=price.currency_code,
                        raw_price_text=price.raw_price_text,
                        variant_source_fact_key=article.variant_key,
                        article_assignment_source_fact_key=article.key,
                        period=price.period,
                    )
                    for price in article.prices
                )
            production = [
                SaratovProductionAssignmentFact(
                    source_fact_key=assignment.key,
                    manufacturer=assignment.manufacturer,
                    role=assignment.role,
                    variant_source_fact_key=assignment.variant_key,
                    sequence_ordinal=assignment.sequence_ordinal,
                    period=assignment.period,
                )
                for assignment in record.production
            ]
            records.append(
                CatalogueSourceRecordInput(
                    source_record_key=record.source_record_key,
                    identity_kind="opaque",
                    identity_stability="stable",
                    external_key=record.catalogue_key,
                    source_url=record.external_sources[0] if record.external_sources else None,
                    raw_payload={
                        "catalogue_key": record.catalogue_key,
                        "workbook_refs": [
                            f"Коллекция!{row}"
                            if row != 7 or record.model_number != "A34"
                            else f"Бывшие!{row}"
                            for row in record.workbook_rows
                        ],
                        "external_sources": record.external_sources,
                        "evidence_ids": record.evidence_ids,
                        "curation_status": record.curation_status,
                    },
                    facts=SaratovCatalogueSourceFacts(
                        fact_type="saratov_item",
                        catalogue_key=record.catalogue_key,
                        model_number=record.model_number,
                        curation_status=record.curation_status,
                        manufacturer=record.primary_manufacturer,
                        name=record.name,
                        scale="1:43",
                        aliases=[record.model_number] if record.model_number else [],
                        variants=variants,
                        article_assignments=articles,
                        price_evidence=prices,
                        production_assignments=production,
                    ),
                )
            )
        return records
