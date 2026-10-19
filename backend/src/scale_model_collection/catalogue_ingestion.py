"""Reviewed, deterministic Catalogue ingestion and per-record apply services."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.catalogue_brand_resolution import infer_catalogue_brand
from scale_model_collection.catalogue_domain import (
    CatalogueMutationService,
    clean_optional_catalogue_text,
    normalize_catalogue_name,
)
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.catalogue_provenance import record_ingestion_assertions
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
    CatalogueBatchStatus,
    CatalogueBrand,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueProposedAction,
    CatalogueRecordStatus,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSource,
    CatalogueSourceRecord,
)

CATALOGUE_SOURCE_UNAVAILABLE = "CATALOGUE_SOURCE_UNAVAILABLE"
CATALOGUE_SOURCE_UNRECOGNIZED = "CATALOGUE_SOURCE_UNRECOGNIZED"
CATALOGUE_PARSE_FAILED = "CATALOGUE_PARSE_FAILED"
CATALOGUE_RECORD_INVALID = "CATALOGUE_RECORD_INVALID"
CATALOGUE_SOURCE_IDENTITY_DUPLICATE = "CATALOGUE_SOURCE_IDENTITY_DUPLICATE"
CATALOGUE_NORMALIZATION_CONFLICT = "CATALOGUE_NORMALIZATION_CONFLICT"
CATALOGUE_APPLY_CONFLICT = "CATALOGUE_APPLY_CONFLICT"
CATALOGUE_INTERNAL_FAILURE = "CATALOGUE_INTERNAL_FAILURE"
CATALOGUE_SOURCE_ACTIVE_BATCH = "CATALOGUE_SOURCE_ACTIVE_BATCH"

_SOURCE_KEY = re.compile(r"^[a-z0-9][a-z0-9._-]{0,119}$")
_SCALE = re.compile(r"^(?:scale\s+)?1\s*[:/]\s*([1-9][0-9]*)$", re.IGNORECASE)
_OPERATOR_MAX_LENGTH = 120
_MAX_RAW_JSON_BYTES = 64 * 1024
_MAX_WARNINGS = 100

CanonicalField = Literal[
    "manufacturer",
    "brand",
    "series",
    "scale",
    "name",
    "article_number",
    "issue_number",
    "prototype_model",
    "colour_name",
    "release_date",
    "aliases",
]

UPDATABLE_FIELDS: frozenset[str] = frozenset(
    {
        "manufacturer",
        "brand",
        "series",
        "scale",
        "name",
        "article_number",
        "issue_number",
        "prototype_model",
        "colour_name",
        "release_date",
        "aliases",
    }
)


class CatalogueIngestionError(RuntimeError):
    """Sanitized stable ingestion failure."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class AdapterUnavailable(CatalogueIngestionError):
    def __init__(self) -> None:
        super().__init__(CATALOGUE_SOURCE_UNAVAILABLE)


class AdapterUnrecognized(CatalogueIngestionError):
    def __init__(self) -> None:
        super().__init__(CATALOGUE_SOURCE_UNRECOGNIZED)


class AdapterParseFailed(CatalogueIngestionError):
    def __init__(self) -> None:
        super().__init__(CATALOGUE_PARSE_FAILED)


class SourceReleaseDateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=160)
    precision: Literal["exact_day", "month", "year", "approximate", "unknown"]


class HistoricalPeriodInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date | None = None
    end: date | None = None
    precision: Literal["exact_day", "month", "year", "range", "approximate", "unknown"] | None = (
        None
    )
    display_text: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def valid_shape(self) -> HistoricalPeriodInput:
        if self.precision is None:
            if any(value is not None for value in (self.start, self.end, self.display_text)):
                raise ValueError("period precision is required when period evidence exists")
            return self
        if self.precision == "unknown":
            if self.start is not None or self.end is not None:
                raise ValueError("unknown period cannot have bounds")
            return self
        if self.start is None:
            raise ValueError("dated period requires a start")
        if self.end is not None and self.end < self.start:
            raise ValueError("period end precedes start")
        if self.precision == "exact_day" and self.end not in {None, self.start}:
            raise ValueError("exact period has one day")
        if self.precision == "month":
            if self.start.day != 1 or self.end is None:
                raise ValueError("month requires first and last day boundaries")
            next_month = date(self.end.year + (self.end.month == 12), (self.end.month % 12) + 1, 1)
            if self.end != next_month.fromordinal(next_month.toordinal() - 1):
                raise ValueError("month end is not canonical")
        if self.precision == "year":
            if self.end is None or self.start != date(self.start.year, 1, 1):
                raise ValueError("year requires January 1 and December 31 boundaries")
            if self.end != date(self.start.year, 12, 31):
                raise ValueError("year boundaries must be in one calendar year")
        if self.precision == "range" and self.end is None:
            raise ValueError("range period requires an end")
        if self.precision == "approximate" and not self.display_text:
            raise ValueError("approximate period requires display text")
        return self


class SaratovVariantFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_fact_key: str = Field(min_length=1, max_length=500)
    designation: str | None = Field(default=None, max_length=240)
    execution_type: Literal[
        "decoration", "packaging", "material", "bundle", "transitional", "other"
    ]


class SaratovArticleAssignmentFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_fact_key: str = Field(min_length=1, max_length=500)
    article_code: str = Field(min_length=1, max_length=100)
    variant_source_fact_key: str | None = Field(default=None, max_length=500)
    sequence_ordinal: int | None = Field(default=None, ge=1)
    period: HistoricalPeriodInput | None = None


class SaratovPriceEvidenceFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_fact_key: str = Field(min_length=1, max_length=500)
    amount: Decimal = Field(gt=0, max_digits=20, decimal_places=4)
    currency_code: str = Field(pattern=r"^[A-Z]{3}$")
    raw_price_text: str = Field(min_length=1, max_length=100)
    variant_source_fact_key: str | None = Field(default=None, max_length=500)
    article_assignment_source_fact_key: str | None = Field(default=None, max_length=500)
    period: HistoricalPeriodInput | None = None


class SaratovProductionAssignmentFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_fact_key: str = Field(min_length=1, max_length=500)
    manufacturer: str = Field(min_length=1, max_length=200)
    role: Literal["designed_by", "tooling_owner", "produced_by", "assembled_by", "other"]
    variant_source_fact_key: str | None = Field(default=None, max_length=500)
    sequence_ordinal: int | None = Field(default=None, ge=1)
    period: HistoricalPeriodInput | None = None


class CatalogueSourceFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manufacturer: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=240)
    brand: str | None = Field(default=None, max_length=160)
    series: str | None = Field(default=None, max_length=200)
    scale: str | None = Field(default=None, max_length=64)
    article_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    prototype_model: str | None = Field(default=None, max_length=200)
    colour_name: str | None = Field(default=None, max_length=100)
    release_date: SourceReleaseDateInput | None = None
    aliases: list[str] = Field(default_factory=list, max_length=50)


class SaratovCatalogueSourceFacts(CatalogueSourceFacts):
    fact_type: Literal["saratov_item"]
    catalogue_key: str = Field(min_length=1, max_length=200)
    model_number: str | None = Field(default=None, max_length=32)
    curation_status: Literal["approved", "conflict"] = "approved"
    variants: list[SaratovVariantFact] = Field(default_factory=list, max_length=50)
    article_assignments: list[SaratovArticleAssignmentFact] = Field(
        default_factory=list, max_length=100
    )
    price_evidence: list[SaratovPriceEvidenceFact] = Field(default_factory=list, max_length=200)
    production_assignments: list[SaratovProductionAssignmentFact] = Field(
        default_factory=list, max_length=100
    )


class CatalogueSourceRecordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_key: str = Field(min_length=1, max_length=500)
    identity_kind: Literal["series_issue", "article", "source_url", "opaque"]
    identity_stability: Literal["stable", "snapshot_only"]
    external_key: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=1000)
    raw_payload: dict[str, object]
    facts: CatalogueSourceFacts | SaratovCatalogueSourceFacts


class NormalizedCatalogueCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manufacturer: str
    brand: str | None
    series: str | None
    scale: str | None
    scale_denominator: int | None
    scale_raw: str | None
    name: str
    article_number: str | None
    issue_number: str | None
    prototype_model: str | None
    colour_name: str | None
    release_date: date | None
    release_date_raw: str | None
    release_date_precision: str | None
    aliases: list[str]
    source_url: str | None


class SaratovCatalogueCandidate(NormalizedCatalogueCandidate):
    candidate_type: Literal["saratov_item"] = "saratov_item"
    catalogue_key: str
    model_number: str | None
    curation_status: Literal["approved", "conflict"]
    variants: list[SaratovVariantFact]
    article_assignments: list[SaratovArticleAssignmentFact]
    price_evidence: list[SaratovPriceEvidenceFact]
    production_assignments: list[SaratovProductionAssignmentFact]


CatalogueCandidate = NormalizedCatalogueCandidate | SaratovCatalogueCandidate


@dataclass(frozen=True)
class CatalogueSourceConfig:
    id: UUID
    source_key: str
    name: str
    source_type: str
    adapter_key: str
    base_url: str | None
    locale: str | None


@dataclass(frozen=True)
class SourceSnapshot:
    observed_at: datetime
    payload: bytes
    media_type: str
    complete: bool
    warnings: tuple[dict[str, object], ...] = ()
    storage_key: str | None = None
    parse_payload: bytes | None = None

    @property
    def sha256(self) -> bytes:
        return hashlib.sha256(self.payload).digest()


class CatalogueSourceAdapter(Protocol):
    adapter_key: str
    parser_version: str

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot: ...

    def parse(
        self, source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]: ...


def _json_default(value: object) -> str:
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    raise TypeError(f"unsupported canonical JSON value: {type(value).__name__}")


def canonical_json_bytes(value: object) -> bytes:
    """Serialize hashes with stable Unicode, key ordering, and separators."""

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=_json_default,
    ).encode("utf-8")


def sha256_json(value: object) -> bytes:
    return hashlib.sha256(canonical_json_bytes(value)).digest()


def _operator_ref(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned or len(cleaned) > _OPERATOR_MAX_LENGTH:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    return cleaned


def _audit(
    session: AsyncSession,
    *,
    action: str,
    resource_type: str,
    resource_id: UUID,
    operator_ref: str | None = None,
    metadata: Mapping[str, object] | None = None,
) -> None:
    values = dict(metadata or {})
    if operator_ref is not None:
        values["operator_ref"] = _operator_ref(operator_ref)
    session.add(
        AuditEvent(
            actor_user_id=None,
            target_user_id=None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=None,
            metadata_json=values,
        )
    )


def _source_config(source: CatalogueSource) -> CatalogueSourceConfig:
    return CatalogueSourceConfig(
        id=source.id,
        source_key=source.source_key,
        name=source.name,
        source_type=source.source_type,
        adapter_key=source.adapter_key,
        base_url=source.base_url,
        locale=source.locale,
    )


class DeterministicFixtureAdapter:
    """Small local-only adapter exercising publication and article identities."""

    adapter_key = "deterministic_fixture"
    parser_version = "fixture-1"

    @staticmethod
    def _publication_records() -> list[dict[str, object]]:
        return [
            {
                "source_record_key": "series:autolegendy-sssr:issue:1",
                "identity_kind": "series_issue",
                "identity_stability": "stable",
                "external_key": "1",
                "source_url": "fixture://publication/1",
                "raw_payload": {"issue": "1", "title": "Москвич-407", "scale": "1:43"},
                "facts": {
                    "manufacturer": "DeAgostini",
                    "series": "Автолегенды СССР",
                    "scale": "1:43",
                    "name": "Москвич-407",
                    "issue_number": "1",
                },
            },
            {
                "source_record_key": "series:autolegendy-sssr:issue:2",
                "identity_kind": "series_issue",
                "identity_stability": "stable",
                "external_key": "2",
                "source_url": "fixture://publication/2",
                "raw_payload": {"issue": "2", "title": "ГАЗ-М20 Победа", "scale": "1/43"},
                "facts": {
                    "manufacturer": "DeAgostini",
                    "series": "Автолегенды СССР",
                    "scale": "1/43",
                    "name": "ГАЗ-М20 Победа",
                    "issue_number": "2",
                },
            },
        ]

    @staticmethod
    def _manufacturer_records() -> list[dict[str, object]]:
        return [
            {
                "source_record_key": "article:nap-gaz21",
                "identity_kind": "article",
                "identity_stability": "stable",
                "external_key": "NAP-GAZ21",
                "source_url": "fixture://manufacturer/nap-gaz21",
                "raw_payload": {"article": "NAP-GAZ21", "title": "ГАЗ-21 Волга"},
                "facts": {
                    "manufacturer": "Наш Автопром",
                    "scale": "scale 1:43",
                    "name": "ГАЗ-21 Волга",
                    "article_number": "NAP-GAZ21",
                },
            },
            {
                "source_record_key": "article:0007-a",
                "identity_kind": "article",
                "identity_stability": "stable",
                "external_key": "0007-A",
                "source_url": "fixture://manufacturer/0007-a",
                "raw_payload": {"article": "0007-A", "title": "ЗИЛ-130"},
                "facts": {
                    "manufacturer": "Наш Автопром",
                    "scale": "1:43",
                    "name": "ЗИЛ-130",
                    "article_number": "0007-A",
                },
            },
        ]

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        records = (
            self._publication_records()
            if source.source_type == "publication_list"
            else self._manufacturer_records()
        )
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=canonical_json_bytes(records),
            media_type="application/json",
            complete=True,
        )

    def parse(
        self, _source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        try:
            decoded = json.loads(snapshot.payload)
            if not isinstance(decoded, list):
                raise TypeError
            return [CatalogueSourceRecordInput.model_validate(row) for row in decoded]
        except (json.JSONDecodeError, TypeError, ValidationError) as exc:
            raise AdapterParseFailed from exc


def build_adapter_registry() -> dict[str, CatalogueSourceAdapter]:
    fixture = DeterministicFixtureAdapter()
    from scale_model_collection.catalogue_saratov import SaratovCuratedWorkbookAdapter
    from scale_model_collection.catalogue_source_adapters import build_live_adapter_registry

    registry: dict[str, CatalogueSourceAdapter] = {fixture.adapter_key: fixture}
    registry.update(build_live_adapter_registry())
    saratov = SaratovCuratedWorkbookAdapter()
    registry[saratov.adapter_key] = saratov
    return registry


def normalize_source_record(
    value: CatalogueSourceRecordInput,
) -> tuple[CatalogueCandidate | None, list[dict[str, object]]]:
    """Normalize source display values without fuzzy equivalence or translation."""

    issues: list[dict[str, object]] = []
    try:
        manufacturer, _ = normalize_catalogue_name(value.facts.manufacturer, maximum_length=200)
        name, _ = normalize_catalogue_name(value.facts.name)
        brand = (
            normalize_catalogue_name(value.facts.brand, maximum_length=160)[0]
            if value.facts.brand is not None
            else None
        )
        series = (
            normalize_catalogue_name(value.facts.series, maximum_length=200)[0]
            if value.facts.series is not None
            else None
        )
        article = clean_optional_catalogue_text(value.facts.article_number, maximum_length=100)
        issue = clean_optional_catalogue_text(value.facts.issue_number, maximum_length=64)
        prototype = clean_optional_catalogue_text(value.facts.prototype_model, maximum_length=200)
        colour = clean_optional_catalogue_text(value.facts.colour_name, maximum_length=100)
    except ValueError:
        return None, [{"code": CATALOGUE_RECORD_INVALID, "blocking": True}]

    scale_denominator: int | None = None
    canonical_scale: str | None = None
    if value.facts.scale is not None:
        scale_match = _SCALE.fullmatch(" ".join(value.facts.scale.split()))
        if scale_match is None:
            issues.append(
                {"code": "CATALOGUE_SCALE_UNRESOLVED", "field": "scale", "blocking": False}
            )
        else:
            scale_denominator = int(scale_match.group(1))
            canonical_scale = f"1:{scale_denominator}"

    release_exact: date | None = None
    release_raw: str | None = None
    release_precision: str | None = None
    if value.facts.release_date is not None:
        release_raw = value.facts.release_date.value
        release_precision = value.facts.release_date.precision
        if release_precision == "exact_day":
            try:
                release_exact = date.fromisoformat(release_raw)
            except ValueError:
                issues.append(
                    {
                        "code": "CATALOGUE_RELEASE_DATE_UNRESOLVED",
                        "field": "release_date",
                        "blocking": False,
                    }
                )

    aliases: list[str] = []
    seen_aliases: set[str] = set()
    try:
        for alias in value.facts.aliases:
            display, identity = normalize_catalogue_name(alias)
            if identity not in seen_aliases:
                aliases.append(display)
                seen_aliases.add(identity)
    except ValueError:
        issues.append({"code": "CATALOGUE_ALIAS_INVALID", "field": "aliases", "blocking": False})

    common: dict[str, object] = {
        "manufacturer": manufacturer,
        "brand": brand,
        "series": series,
        "scale": canonical_scale,
        "scale_denominator": scale_denominator,
        "scale_raw": value.facts.scale,
        "name": name,
        "article_number": article,
        "issue_number": issue,
        "prototype_model": prototype,
        "colour_name": colour,
        "release_date": release_exact,
        "release_date_raw": release_raw,
        "release_date_precision": release_precision,
        "aliases": aliases,
        "source_url": value.source_url,
    }
    if not isinstance(value.facts, SaratovCatalogueSourceFacts):
        return NormalizedCatalogueCandidate.model_validate(common), issues

    try:
        catalogue_key = normalize_catalogue_name(value.facts.catalogue_key, maximum_length=200)[0]
        model_number = clean_optional_catalogue_text(value.facts.model_number, maximum_length=32)
        variants = [
            fact.model_copy(
                update={
                    "source_fact_key": normalize_catalogue_name(
                        fact.source_fact_key, maximum_length=500
                    )[0],
                    "designation": (
                        normalize_catalogue_name(fact.designation)[0]
                        if fact.designation is not None
                        else None
                    ),
                }
            )
            for fact in value.facts.variants
        ]
        article_assignments = [
            fact.model_copy(
                update={
                    "source_fact_key": normalize_catalogue_name(
                        fact.source_fact_key, maximum_length=500
                    )[0],
                    "article_code": normalize_catalogue_name(fact.article_code, maximum_length=100)[
                        0
                    ],
                    "variant_source_fact_key": (
                        normalize_catalogue_name(fact.variant_source_fact_key, maximum_length=500)[
                            0
                        ]
                        if fact.variant_source_fact_key is not None
                        else None
                    ),
                }
            )
            for fact in value.facts.article_assignments
        ]
        price_evidence = [
            fact.model_copy(
                update={
                    "source_fact_key": normalize_catalogue_name(
                        fact.source_fact_key, maximum_length=500
                    )[0],
                    "raw_price_text": normalize_catalogue_name(
                        fact.raw_price_text, maximum_length=100
                    )[0],
                    "variant_source_fact_key": (
                        normalize_catalogue_name(fact.variant_source_fact_key, maximum_length=500)[
                            0
                        ]
                        if fact.variant_source_fact_key is not None
                        else None
                    ),
                    "article_assignment_source_fact_key": (
                        normalize_catalogue_name(
                            fact.article_assignment_source_fact_key, maximum_length=500
                        )[0]
                        if fact.article_assignment_source_fact_key is not None
                        else None
                    ),
                }
            )
            for fact in value.facts.price_evidence
        ]
        production_assignments = [
            fact.model_copy(
                update={
                    "source_fact_key": normalize_catalogue_name(
                        fact.source_fact_key, maximum_length=500
                    )[0],
                    "manufacturer": normalize_catalogue_name(fact.manufacturer, maximum_length=200)[
                        0
                    ],
                    "variant_source_fact_key": (
                        normalize_catalogue_name(fact.variant_source_fact_key, maximum_length=500)[
                            0
                        ]
                        if fact.variant_source_fact_key is not None
                        else None
                    ),
                }
            )
            for fact in value.facts.production_assignments
        ]
    except ValueError:
        return None, [{"code": CATALOGUE_RECORD_INVALID, "blocking": True}]

    variant_keys = {fact.source_fact_key for fact in variants}
    article_keys = {fact.source_fact_key for fact in article_assignments}
    if (
        len(variant_keys) != len(variants)
        or len(article_keys) != len(article_assignments)
        or len({fact.source_fact_key for fact in price_evidence}) != len(price_evidence)
        or len({fact.source_fact_key for fact in production_assignments})
        != len(production_assignments)
    ):
        return None, [{"code": CATALOGUE_SOURCE_IDENTITY_DUPLICATE, "blocking": True}]
    if (
        any(
            fact.variant_source_fact_key is not None
            and fact.variant_source_fact_key not in variant_keys
            for fact in article_assignments
        )
        or any(
            fact.variant_source_fact_key is not None
            and fact.variant_source_fact_key not in variant_keys
            for fact in price_evidence
        )
        or any(
            fact.variant_source_fact_key is not None
            and fact.variant_source_fact_key not in variant_keys
            for fact in production_assignments
        )
    ):
        return None, [{"code": CATALOGUE_RECORD_INVALID, "blocking": True}]
    if any(
        fact.article_assignment_source_fact_key is not None
        and fact.article_assignment_source_fact_key not in article_keys
        for fact in price_evidence
    ):
        return None, [{"code": CATALOGUE_RECORD_INVALID, "blocking": True}]
    if value.facts.curation_status == "conflict":
        issues.append({"code": "SARATOV_CURATED_CONFLICT", "blocking": True})

    return (
        SaratovCatalogueCandidate.model_validate(
            {
                **common,
                "catalogue_key": catalogue_key,
                "model_number": model_number,
                "curation_status": value.facts.curation_status,
                "variants": variants,
                "article_assignments": article_assignments,
                "price_evidence": price_evidence,
                "production_assignments": production_assignments,
            }
        ),
        issues,
    )


def _candidate_from_json(value: Mapping[str, object]) -> CatalogueCandidate:
    if value.get("candidate_type") == "saratov_item":
        return SaratovCatalogueCandidate.model_validate(value)
    return NormalizedCatalogueCandidate.model_validate(value)


async def create_catalogue_source(
    session: AsyncSession,
    *,
    source_key: str,
    name: str,
    source_type: str,
    adapter_key: str,
    base_url: str | None = None,
    catalogue_manufacturer_id: UUID | None = None,
    locale: str | None = None,
) -> CatalogueSource:
    if not _SOURCE_KEY.fullmatch(source_key):
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    display_name, _ = normalize_catalogue_name(name, maximum_length=200)
    if source_type not in {"publication_list", "manufacturer_catalogue", "structured_file"}:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    adapter = " ".join(adapter_key.split())
    if not adapter or len(adapter) > 120:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    if base_url is not None and len(base_url) > 1000:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    if locale is not None and (not locale.strip() or len(locale) > 35):
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    row = CatalogueSource(
        source_key=source_key,
        name=display_name,
        source_type=source_type,
        adapter_key=adapter,
        base_url=base_url,
        catalogue_manufacturer_id=catalogue_manufacturer_id,
        locale=locale.strip() if locale else None,
        enabled=True,
    )
    session.add(row)
    await session.flush()
    return row


async def bootstrap_initial_catalogue_sources(
    session: AsyncSession, *, operator_ref: str
) -> list[dict[str, object]]:
    """Create or reconcile the six reviewed P3.2b source definitions."""

    from scale_model_collection.catalogue_source_adapters import INITIAL_SOURCE_DEFINITIONS

    operator = _operator_ref(operator_ref)
    results: list[dict[str, object]] = []
    for definition in INITIAL_SOURCE_DEFINITIONS:
        row = await session.scalar(
            select(CatalogueSource)
            .where(CatalogueSource.source_key == definition.source_key)
            .with_for_update()
        )
        if row is None:
            row = await create_catalogue_source(
                session,
                source_key=definition.source_key,
                name=definition.name,
                source_type=definition.source_type,
                adapter_key=definition.adapter_key,
                base_url=definition.base_url,
                locale=definition.locale,
            )
            state = "created"
        else:
            expected = {
                "name": definition.name,
                "source_type": definition.source_type,
                "adapter_key": definition.adapter_key,
                "base_url": definition.base_url,
                "locale": definition.locale,
                "enabled": True,
            }
            changed = any(getattr(row, field) != value for field, value in expected.items())
            for field, value in expected.items():
                setattr(row, field, value)
            state = "updated" if changed else "unchanged"
        if state != "unchanged":
            _audit(
                session,
                action=f"catalogue.source_bootstrap_{state}",
                resource_type="catalogue_source",
                resource_id=row.id,
                operator_ref=operator,
                metadata={"source_key": row.source_key, "adapter_key": row.adapter_key},
            )
        results.append({"id": row.id, "source_key": row.source_key, "state": state})
    await session.flush()
    return results


async def bootstrap_saratov_catalogue_source(
    session: AsyncSession, *, operator_ref: str
) -> dict[str, object]:
    """Create or reconcile the reviewed, Catalogue-incomplete Saratov source."""

    from scale_model_collection.catalogue_saratov import (
        SARATOV_ADAPTER_KEY,
        SARATOV_SOURCE_KEY,
    )

    operator = _operator_ref(operator_ref)
    row = await session.scalar(
        select(CatalogueSource)
        .where(CatalogueSource.source_key == SARATOV_SOURCE_KEY)
        .with_for_update()
    )
    expected = {
        "name": "Saratov curated project workbook",
        "source_type": "structured_file",
        "adapter_key": SARATOV_ADAPTER_KEY,
        "base_url": None,
        "locale": "ru",
        "enabled": True,
    }
    if row is None:
        row = await create_catalogue_source(
            session,
            source_key=SARATOV_SOURCE_KEY,
            name=str(expected["name"]),
            source_type=str(expected["source_type"]),
            adapter_key=str(expected["adapter_key"]),
            locale=str(expected["locale"]),
        )
        state = "created"
    else:
        changed = any(getattr(row, field) != value for field, value in expected.items())
        for field, value in expected.items():
            setattr(row, field, value)
        state = "updated" if changed else "unchanged"
    if state != "unchanged":
        _audit(
            session,
            action=f"catalogue.saratov_source_bootstrap_{state}",
            resource_type="catalogue_source",
            resource_id=row.id,
            operator_ref=operator,
            metadata={"source_key": row.source_key, "adapter_key": row.adapter_key},
        )
    await session.flush()
    return {"id": row.id, "source_key": row.source_key, "state": state}


async def request_ingestion_batch(
    session: AsyncSession,
    *,
    source_id: UUID,
    request_key: str,
    parser_version: str,
    operator_ref: str,
) -> tuple[CatalogueIngestionBatch, bool]:
    """Create one idempotent command ledger row under a per-source lock."""

    operator = _operator_ref(operator_ref)
    cleaned_request = " ".join(request_key.split())
    if not cleaned_request or len(cleaned_request) > 200:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    existing = await session.scalar(
        select(CatalogueIngestionBatch).where(
            CatalogueIngestionBatch.request_key == cleaned_request
        )
    )
    if existing is not None:
        if existing.source_id != source_id:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        return existing, False
    source = await session.scalar(
        select(CatalogueSource).where(CatalogueSource.id == source_id).with_for_update()
    )
    if source is None or not source.enabled:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_UNAVAILABLE)
    active = await session.scalar(
        select(CatalogueIngestionBatch.id).where(
            CatalogueIngestionBatch.source_id == source_id,
            CatalogueIngestionBatch.status.in_(
                [CatalogueBatchStatus.QUEUED, CatalogueBatchStatus.PROCESSING]
            ),
        )
    )
    if active is not None:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_ACTIVE_BATCH)
    batch = CatalogueIngestionBatch(
        source_id=source_id,
        request_key=cleaned_request,
        parser_version=parser_version,
        status=CatalogueBatchStatus.QUEUED,
    )
    session.add(batch)
    await session.flush()
    _audit(
        session,
        action="catalogue.batch_requested",
        resource_type="catalogue_ingestion_batch",
        resource_id=batch.id,
        operator_ref=operator,
    )
    return batch, True


async def _database_now(session: AsyncSession) -> datetime:
    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


async def _mark_batch_failed(
    sessions: async_sessionmaker[AsyncSession], batch_id: UUID, code: str
) -> None:
    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueIngestionBatch)
            .where(CatalogueIngestionBatch.id == batch_id)
            .with_for_update()
        )
        if batch is None or batch.status in {
            CatalogueBatchStatus.CLOSED,
            CatalogueBatchStatus.REVIEW_READY,
        }:
            return
        batch.status = CatalogueBatchStatus.FAILED
        batch.error_code = code
        batch.failed_count = max(batch.failed_count, 1)
        batch.completed_at = await _database_now(session)
        _audit(
            session,
            action="catalogue.batch_failed",
            resource_type="catalogue_ingestion_batch",
            resource_id=batch.id,
            metadata={"error_code": code},
        )


async def _item_projection(session: AsyncSession, item: CatalogueItem) -> dict[str, object]:
    manufacturer = await session.get(CatalogueManufacturer, item.manufacturer_id)
    brand = await session.get(CatalogueBrand, item.brand_id) if item.brand_id else None
    series = await session.get(CatalogueSeries, item.series_id) if item.series_id else None
    scale = await session.get(CatalogueScale, item.scale_id) if item.scale_id else None
    aliases = list(
        (
            await session.execute(
                select(CatalogueAlias.value)
                .where(CatalogueAlias.catalogue_item_id == item.id)
                .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
            )
        ).scalars()
    )
    return {
        "manufacturer": manufacturer.name if manufacturer else None,
        "brand": brand.name if brand else None,
        "series": series.name if series else None,
        "scale": scale.display_name if scale else None,
        "name": item.name,
        "article_number": item.article_number,
        "issue_number": item.issue_number,
        "prototype_model": item.prototype_model,
        "colour_name": item.colour_name,
        "release_date": item.release_date.isoformat() if item.release_date else None,
        "aliases": aliases,
    }


def _candidate_projection(candidate: CatalogueCandidate) -> dict[str, object]:
    return {
        "manufacturer": candidate.manufacturer,
        "brand": candidate.brand,
        "series": candidate.series,
        "scale": candidate.scale,
        "name": candidate.name,
        "article_number": candidate.article_number,
        "issue_number": candidate.issue_number,
        "prototype_model": candidate.prototype_model,
        "colour_name": candidate.colour_name,
        "release_date": candidate.release_date.isoformat() if candidate.release_date else None,
        "aliases": candidate.aliases,
    }


def _meaningful_differences(
    candidate: Mapping[str, object], canonical: Mapping[str, object]
) -> list[str]:
    differences: list[str] = []
    for field, value in candidate.items():
        if field == "aliases":
            candidate_values = value if isinstance(value, list) else []
            canonical_value = canonical.get(field)
            canonical_values = canonical_value if isinstance(canonical_value, list) else []
            candidate_aliases = {
                normalize_catalogue_name(str(alias))[1] for alias in candidate_values
            }
            canonical_aliases = {
                normalize_catalogue_name(str(alias))[1] for alias in canonical_values
            }
            if not candidate_aliases <= canonical_aliases:
                differences.append(field)
        elif value is not None and value != canonical.get(field):
            differences.append(field)
    return differences


async def _exact_series_issue_target(
    session: AsyncSession, candidate: CatalogueCandidate
) -> CatalogueItem | None:
    if candidate.series is None or candidate.issue_number is None:
        return None
    manufacturer_identity = normalize_catalogue_name(candidate.manufacturer, maximum_length=200)[1]
    series_identity = normalize_catalogue_name(candidate.series, maximum_length=200)[1]
    matches = list(
        (
            await session.execute(
                select(CatalogueItem)
                .join(
                    CatalogueManufacturer,
                    CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                )
                .join(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                .where(
                    CatalogueManufacturer.normalized_name == manufacturer_identity,
                    CatalogueSeries.normalized_name == series_identity,
                    CatalogueItem.issue_number == candidate.issue_number,
                )
            )
        ).scalars()
    )
    canonical: dict[UUID, CatalogueItem] = {}
    for match in matches:
        resolved = await resolve_catalogue_item(session, match.id)
        if resolved is not None:
            canonical[resolved[0].id] = resolved[0]
    return next(iter(canonical.values())) if len(canonical) == 1 else None


async def _classify_candidate(
    session: AsyncSession,
    *,
    source_id: UUID,
    source_record_key: str,
    identity_stability: str,
    candidate: CatalogueCandidate,
) -> tuple[CatalogueRecordStatus, CatalogueProposedAction, UUID | None]:
    link = None
    if identity_stability == "stable":
        link = await session.scalar(
            select(CatalogueItemSourceLink).where(
                CatalogueItemSourceLink.source_id == source_id,
                CatalogueItemSourceLink.source_record_key == source_record_key,
            )
        )
    if link is None:
        target = await _exact_series_issue_target(session, candidate)
        if target is not None:
            return CatalogueRecordStatus.NEEDS_REVIEW, CatalogueProposedAction.LINK, target.id
        return CatalogueRecordStatus.NEEDS_REVIEW, CatalogueProposedAction.CREATE, None
    item = await session.get(CatalogueItem, link.catalogue_item_id)
    if item is None:
        return CatalogueRecordStatus.NEEDS_REVIEW, CatalogueProposedAction.CONFLICT, None
    canonical = await _item_projection(session, item)
    current_candidate = _candidate_projection(candidate)
    differences = _meaningful_differences(current_candidate, canonical)
    if not differences:
        if isinstance(candidate, SaratovCatalogueCandidate):
            if link.last_applied_record_id is None:
                return (
                    CatalogueRecordStatus.NEEDS_REVIEW,
                    CatalogueProposedAction.CONFLICT,
                    item.id,
                )
            previous = await session.get(CatalogueSourceRecord, link.last_applied_record_id)
            if previous is None or previous.candidate_json != candidate.model_dump(mode="json"):
                return (
                    CatalogueRecordStatus.NEEDS_REVIEW,
                    CatalogueProposedAction.CONFLICT,
                    item.id,
                )
        return CatalogueRecordStatus.UNCHANGED, CatalogueProposedAction.NONE, item.id
    previous_candidate: dict[str, object] = {}
    if link.last_applied_record_id is not None:
        previous = await session.get(CatalogueSourceRecord, link.last_applied_record_id)
        if previous is not None:
            previous_candidate = _candidate_projection(
                _candidate_from_json(previous.candidate_json)
            )
    safe_update = all(
        canonical.get(field) is None or canonical.get(field) == previous_candidate.get(field)
        for field in differences
    )
    return (
        CatalogueRecordStatus.NEEDS_REVIEW,
        CatalogueProposedAction.UPDATE if safe_update else CatalogueProposedAction.CONFLICT,
        item.id,
    )


async def process_ingestion_batch(
    sessions: async_sessionmaker[AsyncSession],
    *,
    batch_id: UUID,
    adapters: Mapping[str, CatalogueSourceAdapter] | None = None,
) -> str:
    """Fetch one snapshot and persist immutable review-ready staging records."""

    registry = dict(adapters or build_adapter_registry())
    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueIngestionBatch)
            .where(CatalogueIngestionBatch.id == batch_id)
            .with_for_update()
        )
        if batch is None:
            return "catalogue-batch-missing"
        if batch.status in {CatalogueBatchStatus.REVIEW_READY, CatalogueBatchStatus.CLOSED}:
            return "catalogue-batch-settled"
        if batch.status == CatalogueBatchStatus.FAILED:
            return "catalogue-batch-failed"
        source = await session.get(CatalogueSource, batch.source_id)
        if source is None or not source.enabled:
            batch.status = CatalogueBatchStatus.FAILED
            batch.error_code = CATALOGUE_SOURCE_UNAVAILABLE
            batch.completed_at = await _database_now(session)
            return f"failed:{CATALOGUE_SOURCE_UNAVAILABLE}"
        adapter = registry.get(source.adapter_key)
        if adapter is None or adapter.parser_version != batch.parser_version:
            batch.status = CatalogueBatchStatus.FAILED
            batch.error_code = CATALOGUE_SOURCE_UNRECOGNIZED
            batch.completed_at = await _database_now(session)
            return f"failed:{CATALOGUE_SOURCE_UNRECOGNIZED}"
        batch.status = CatalogueBatchStatus.PROCESSING
        batch.started_at = await _database_now(session)
        config = _source_config(source)
    try:
        snapshot = await adapter.fetch(config)
        records = list(adapter.parse(config, snapshot))
    except CatalogueIngestionError as exc:
        await _mark_batch_failed(sessions, batch_id, exc.code)
        return f"failed:{exc.code}"
    except Exception:
        await _mark_batch_failed(sessions, batch_id, CATALOGUE_INTERNAL_FAILURE)
        return f"failed:{CATALOGUE_INTERNAL_FAILURE}"

    keys = [record.source_record_key for record in records]
    if len(keys) != len(set(keys)):
        await _mark_batch_failed(sessions, batch_id, CATALOGUE_SOURCE_IDENTITY_DUPLICATE)
        return f"failed:{CATALOGUE_SOURCE_IDENTITY_DUPLICATE}"
    if len(snapshot.warnings) > _MAX_WARNINGS:
        await _mark_batch_failed(sessions, batch_id, CATALOGUE_PARSE_FAILED)
        return f"failed:{CATALOGUE_PARSE_FAILED}"

    raw_descriptors: list[dict[str, object]] = []
    prepared: list[
        tuple[
            CatalogueSourceRecordInput,
            bytes,
            CatalogueCandidate | None,
            dict[str, object],
            bytes,
            list[dict[str, object]],
        ]
    ] = []
    for record_input in records:
        raw_value = {
            "identity": {
                "key": record_input.source_record_key,
                "kind": record_input.identity_kind,
                "stability": record_input.identity_stability,
                "external_key": record_input.external_key,
                "source_url": record_input.source_url,
            },
            "raw_payload": record_input.raw_payload,
            "facts": record_input.facts.model_dump(mode="json"),
        }
        raw_bytes = canonical_json_bytes(raw_value)
        if len(raw_bytes) > _MAX_RAW_JSON_BYTES:
            candidate = None
            candidate_json: dict[str, object] = {}
            issues = [{"code": CATALOGUE_RECORD_INVALID, "blocking": True}]
        else:
            candidate, issues = normalize_source_record(record_input)
            candidate_json = candidate.model_dump(mode="json") if candidate is not None else {}
        raw_hash = hashlib.sha256(raw_bytes).digest()
        candidate_hash = sha256_json(candidate_json)
        raw_descriptors.append(
            {
                "source_record_key": record_input.source_record_key,
                "raw_record_sha256": raw_hash.hex(),
            }
        )
        prepared.append((record_input, raw_hash, candidate, candidate_json, candidate_hash, issues))
    record_set_hash = sha256_json(
        sorted(raw_descriptors, key=lambda row: str(row["source_record_key"]))
    )

    async with sessions.begin() as session:
        batch = await session.scalar(
            select(CatalogueIngestionBatch)
            .where(CatalogueIngestionBatch.id == batch_id)
            .with_for_update()
        )
        if batch is None:
            return "catalogue-batch-missing"
        duplicate = await session.scalar(
            select(CatalogueIngestionBatch)
            .where(
                CatalogueIngestionBatch.id != batch.id,
                CatalogueIngestionBatch.source_id == batch.source_id,
                CatalogueIngestionBatch.snapshot_sha256 == snapshot.sha256,
                CatalogueIngestionBatch.parser_version == batch.parser_version,
                CatalogueIngestionBatch.status.in_(
                    [CatalogueBatchStatus.REVIEW_READY, CatalogueBatchStatus.CLOSED]
                ),
            )
            .order_by(CatalogueIngestionBatch.completed_at.desc())
            .limit(1)
        )
        batch.snapshot_sha256 = snapshot.sha256
        batch.record_set_sha256 = record_set_hash
        batch.snapshot_storage_key = snapshot.storage_key
        batch.snapshot_media_type = snapshot.media_type
        batch.snapshot_byte_size = len(snapshot.payload)
        batch.snapshot_complete = snapshot.complete
        batch.warning_summary_json = list(snapshot.warnings)
        if duplicate is not None:
            batch.duplicate_of_batch_id = duplicate.id
            batch.status = CatalogueBatchStatus.CLOSED
            batch.completed_at = await _database_now(session)
            _audit(
                session,
                action="catalogue.batch_completed",
                resource_type="catalogue_ingestion_batch",
                resource_id=batch.id,
                metadata={"duplicate_of_batch_id": str(duplicate.id)},
            )
            return "catalogue-batch-duplicate"

        counts = {status: 0 for status in CatalogueRecordStatus}
        for record_input, raw_hash, candidate, candidate_json, candidate_hash, issues in prepared:
            if candidate is None:
                record_status = CatalogueRecordStatus.INVALID
                action = CatalogueProposedAction.NONE
                target_id = None
            else:
                record_status, action, target_id = await _classify_candidate(
                    session,
                    source_id=batch.source_id,
                    source_record_key=record_input.source_record_key,
                    identity_stability=record_input.identity_stability,
                    candidate=candidate,
                )
                if (
                    isinstance(candidate, SaratovCatalogueCandidate)
                    and candidate.curation_status == "conflict"
                ):
                    record_status = CatalogueRecordStatus.NEEDS_REVIEW
                    action = CatalogueProposedAction.CONFLICT
                    target_id = None
            if record_input.identity_stability == "stable":
                prior = await session.scalar(
                    select(CatalogueSourceRecord)
                    .where(
                        CatalogueSourceRecord.source_id == batch.source_id,
                        CatalogueSourceRecord.source_record_key == record_input.source_record_key,
                        CatalogueSourceRecord.status.in_(
                            [CatalogueRecordStatus.NEEDS_REVIEW, CatalogueRecordStatus.APPROVED]
                        ),
                    )
                    .order_by(CatalogueSourceRecord.created_at.desc())
                    .with_for_update()
                    .limit(1)
                )
                if prior is not None:
                    prior.status = CatalogueRecordStatus.SUPERSEDED
                    prior.reviewed_candidate_sha256 = None
            row = CatalogueSourceRecord(
                batch_id=batch.id,
                source_id=batch.source_id,
                source_record_key=record_input.source_record_key,
                identity_kind=record_input.identity_kind,
                identity_stability=record_input.identity_stability,
                external_key=record_input.external_key,
                source_url=record_input.source_url,
                raw_payload_json=record_input.raw_payload,
                raw_record_sha256=raw_hash,
                candidate_json=candidate_json,
                candidate_sha256=candidate_hash,
                status=record_status,
                proposed_action=action,
                target_catalogue_item_id=target_id,
                issues_json=issues,
            )
            session.add(row)
            await session.flush()
            counts[record_status] += 1
            if target_id is not None and record_input.identity_stability == "stable":
                link = await session.scalar(
                    select(CatalogueItemSourceLink)
                    .where(
                        CatalogueItemSourceLink.source_id == batch.source_id,
                        CatalogueItemSourceLink.source_record_key == record_input.source_record_key,
                    )
                    .with_for_update()
                )
                if link is not None:
                    link.latest_seen_record_id = row.id
        batch.discovered_count = len(prepared)
        batch.invalid_count = counts[CatalogueRecordStatus.INVALID]
        batch.unchanged_count = counts[CatalogueRecordStatus.UNCHANGED]
        batch.review_count = counts[CatalogueRecordStatus.NEEDS_REVIEW]
        batch.approved_count = 0
        batch.applied_count = 0
        batch.rejected_count = 0
        batch.ignored_count = 0
        batch.failed_count = 0
        batch.error_code = None
        batch.status = (
            CatalogueBatchStatus.REVIEW_READY
            if batch.review_count or batch.invalid_count
            else CatalogueBatchStatus.CLOSED
        )
        batch.completed_at = await _database_now(session)
        _audit(
            session,
            action="catalogue.batch_completed",
            resource_type="catalogue_ingestion_batch",
            resource_id=batch.id,
            metadata={"record_count": len(prepared), "complete": snapshot.complete},
        )
    return "catalogue-batch-staged"


async def _refresh_batch_counts(session: AsyncSession, batch_id: UUID) -> None:
    batch = await session.get(CatalogueIngestionBatch, batch_id)
    if batch is None:
        return
    rows = (
        await session.execute(
            select(CatalogueSourceRecord.status, func.count())
            .where(CatalogueSourceRecord.batch_id == batch_id)
            .group_by(CatalogueSourceRecord.status)
        )
    ).all()
    counts = {str(status): int(count) for status, count in rows}
    batch.invalid_count = counts.get(CatalogueRecordStatus.INVALID, 0)
    batch.unchanged_count = counts.get(CatalogueRecordStatus.UNCHANGED, 0)
    batch.review_count = counts.get(CatalogueRecordStatus.NEEDS_REVIEW, 0)
    batch.approved_count = counts.get(CatalogueRecordStatus.APPROVED, 0)
    batch.applied_count = counts.get(CatalogueRecordStatus.APPLIED, 0)
    batch.rejected_count = counts.get(CatalogueRecordStatus.REJECTED, 0)
    batch.ignored_count = counts.get(CatalogueRecordStatus.IGNORED, 0)
    batch.failed_count = 0
    nonterminal = batch.review_count + batch.approved_count + batch.invalid_count
    batch.status = CatalogueBatchStatus.REVIEW_READY if nonterminal else CatalogueBatchStatus.CLOSED


async def _review_record(session: AsyncSession, record_id: UUID) -> CatalogueSourceRecord:
    row = await session.scalar(
        select(CatalogueSourceRecord).where(CatalogueSourceRecord.id == record_id).with_for_update()
    )
    if row is None or row.status != CatalogueRecordStatus.NEEDS_REVIEW:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    return row


async def approve_catalogue_record(
    session: AsyncSession,
    *,
    record_id: UUID,
    action: Literal["create", "link", "update"],
    operator_ref: str,
    target_catalogue_item_id: UUID | None = None,
    fields: Sequence[str] = (),
) -> CatalogueSourceRecord:
    operator = _operator_ref(operator_ref)
    row = await _review_record(session, record_id)
    candidate = _candidate_from_json(row.candidate_json)
    if isinstance(candidate, SaratovCatalogueCandidate) and (
        candidate.curation_status != "approved" or action == "update"
    ):
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    metadata: dict[str, object] = {"operator_ref": operator, "action": action}
    if action == "create":
        if target_catalogue_item_id is not None:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        row.target_catalogue_item_id = None
    elif action == "link":
        if target_catalogue_item_id is None or (
            (target := await session.get(CatalogueItem, target_catalogue_item_id)) is None
            or target.merged_into_id is not None
        ):
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        existing_link = await session.scalar(
            select(CatalogueItemSourceLink).where(
                CatalogueItemSourceLink.source_id == row.source_id,
                CatalogueItemSourceLink.source_record_key == row.source_record_key,
            )
        )
        if (
            existing_link is not None
            and existing_link.catalogue_item_id != target_catalogue_item_id
        ):
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        row.target_catalogue_item_id = target_catalogue_item_id
    else:
        selected_fields = list(dict.fromkeys(fields))
        if not selected_fields or not set(selected_fields) <= UPDATABLE_FIELDS:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        target_id = target_catalogue_item_id or row.target_catalogue_item_id
        link = await session.scalar(
            select(CatalogueItemSourceLink).where(
                CatalogueItemSourceLink.source_id == row.source_id,
                CatalogueItemSourceLink.source_record_key == row.source_record_key,
            )
        )
        if link is None or target_id is None or link.catalogue_item_id != target_id:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        item = await session.get(CatalogueItem, target_id)
        if item is None or item.merged_into_id is not None:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        candidate_values = _candidate_projection(candidate)
        if any(candidate_values.get(field) is None for field in selected_fields):
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        metadata["fields"] = selected_fields
        canonical = await _item_projection(session, item)
        metadata["expected"] = {field: canonical.get(field) for field in selected_fields}
        row.target_catalogue_item_id = target_id
    row.proposed_action = action
    row.status = CatalogueRecordStatus.APPROVED
    row.reviewed_candidate_sha256 = row.candidate_sha256
    row.reviewed_at = await _database_now(session)
    row.review_metadata_json = metadata
    row.error_code = None
    _audit(
        session,
        action=f"catalogue.candidate_{action}_approved",
        resource_type="catalogue_source_record",
        resource_id=row.id,
        operator_ref=operator,
        metadata={"candidate_sha256": row.candidate_sha256.hex()},
    )
    await _refresh_batch_counts(session, row.batch_id)
    return row


def _clean_create_exclusion(
    row: CatalogueSourceRecord,
    *,
    snapshot_complete: bool | None,
    source_type: str,
) -> str | None:
    if snapshot_complete is not True:
        return "snapshot_incomplete"
    if row.status != CatalogueRecordStatus.NEEDS_REVIEW:
        return "status_not_needs_review"
    if row.proposed_action != CatalogueProposedAction.CREATE:
        return "action_not_create"
    if row.target_catalogue_item_id is not None:
        return "target_present"
    if row.issues_json:
        return "normalization_issues"
    try:
        candidate = _candidate_from_json(row.candidate_json)
    except ValidationError:
        return "candidate_invalid"
    if not candidate.manufacturer or not candidate.name or candidate.scale is None:
        return "required_fields_missing"
    if source_type == "publication_list" and (
        candidate.series is None or candidate.issue_number is None
    ):
        return "publication_identity_missing"
    if source_type == "manufacturer_catalogue" and candidate.article_number is None:
        return "article_identity_missing"
    return None


async def clean_create_preview(session: AsyncSession, *, batch_id: UUID) -> dict[str, object]:
    batch = await session.get(CatalogueIngestionBatch, batch_id)
    if batch is None:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    source = await session.get(CatalogueSource, batch.source_id)
    if source is None:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_UNRECOGNIZED)
    rows = list(
        (
            await session.execute(
                select(CatalogueSourceRecord)
                .where(CatalogueSourceRecord.batch_id == batch_id)
                .order_by(CatalogueSourceRecord.created_at, CatalogueSourceRecord.id)
            )
        ).scalars()
    )
    eligible_ids: list[UUID] = []
    exclusions: dict[str, int] = {}
    for row in rows:
        reason = _clean_create_exclusion(
            row,
            snapshot_complete=batch.snapshot_complete,
            source_type=source.source_type,
        )
        if reason is None:
            eligible_ids.append(row.id)
        else:
            exclusions[reason] = exclusions.get(reason, 0) + 1
    return {
        "batch_id": batch.id,
        "source_key": source.source_key,
        "snapshot_complete": batch.snapshot_complete,
        "eligible_count": len(eligible_ids),
        "eligible_record_ids": eligible_ids,
        "excluded_count": len(rows) - len(eligible_ids),
        "exclusions": dict(sorted(exclusions.items())),
    }


async def bulk_approve_clean_creates(
    session: AsyncSession, *, batch_id: UUID, operator_ref: str
) -> dict[str, object]:
    operator = _operator_ref(operator_ref)
    batch = await session.scalar(
        select(CatalogueIngestionBatch)
        .where(CatalogueIngestionBatch.id == batch_id)
        .with_for_update()
    )
    if batch is None:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    source = await session.get(CatalogueSource, batch.source_id)
    if source is None:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_UNRECOGNIZED)
    rows = list(
        (
            await session.execute(
                select(CatalogueSourceRecord)
                .where(CatalogueSourceRecord.batch_id == batch_id)
                .order_by(CatalogueSourceRecord.created_at, CatalogueSourceRecord.id)
                .with_for_update()
            )
        ).scalars()
    )
    approved_ids: list[UUID] = []
    exclusions: dict[str, int] = {}
    reviewed_at = await _database_now(session)
    for row in rows:
        reason = _clean_create_exclusion(
            row,
            snapshot_complete=batch.snapshot_complete,
            source_type=source.source_type,
        )
        if reason is not None:
            exclusions[reason] = exclusions.get(reason, 0) + 1
            continue
        row.target_catalogue_item_id = None
        row.proposed_action = CatalogueProposedAction.CREATE
        row.status = CatalogueRecordStatus.APPROVED
        row.reviewed_candidate_sha256 = row.candidate_sha256
        row.reviewed_at = reviewed_at
        row.review_metadata_json = {
            "operator_ref": operator,
            "action": "create",
            "bulk_policy": "clean-create-v1",
        }
        row.error_code = None
        _audit(
            session,
            action="catalogue.candidate_create_approved",
            resource_type="catalogue_source_record",
            resource_id=row.id,
            operator_ref=operator,
            metadata={
                "candidate_sha256": row.candidate_sha256.hex(),
                "bulk_policy": "clean-create-v1",
            },
        )
        approved_ids.append(row.id)
    await _refresh_batch_counts(session, batch.id)
    return {
        "batch_id": batch.id,
        "approved_count": len(approved_ids),
        "approved_record_ids": approved_ids,
        "excluded_count": len(rows) - len(approved_ids),
        "exclusions": dict(sorted(exclusions.items())),
    }


async def catalogue_batch_summary(session: AsyncSession, *, batch_id: UUID) -> dict[str, object]:
    batch = await session.get(CatalogueIngestionBatch, batch_id)
    if batch is None:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    source = await session.get(CatalogueSource, batch.source_id)
    if source is None:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_UNRECOGNIZED)
    rows = list(
        (
            await session.execute(
                select(CatalogueSourceRecord).where(CatalogueSourceRecord.batch_id == batch_id)
            )
        ).scalars()
    )
    statuses: dict[str, int] = {status.value: 0 for status in CatalogueRecordStatus}
    actions: dict[str, int] = {action.value: 0 for action in CatalogueProposedAction}
    missing: dict[str, int] = {}
    missing_factual: dict[str, int] = {}
    numeric_issues: list[int] = []
    external_counts: dict[str, int] = {}
    for row in rows:
        statuses[row.status] = statuses.get(row.status, 0) + 1
        actions[row.proposed_action] = actions.get(row.proposed_action, 0) + 1
        if row.external_key:
            external_counts[row.external_key] = external_counts.get(row.external_key, 0) + 1
        try:
            candidate = _candidate_from_json(row.candidate_json)
        except ValidationError:
            missing["candidate_invalid"] = missing.get("candidate_invalid", 0) + 1
            continue
        required = ["manufacturer", "name", "scale"]
        if source.source_type == "publication_list":
            required.extend(["series", "issue_number"])
        elif source.source_type == "manufacturer_catalogue":
            required.append("article_number")
        for field in required:
            if getattr(candidate, field) is None:
                missing[field] = missing.get(field, 0) + 1
        factual_fields = ["name", "scale"]
        if source.source_type == "publication_list":
            factual_fields.extend(["series", "issue_number", "release_date"])
        elif source.source_type == "manufacturer_catalogue":
            factual_fields.append("article_number")
        for field in factual_fields:
            if getattr(candidate, field) is None:
                missing_factual[field] = missing_factual.get(field, 0) + 1
        if candidate.issue_number and candidate.issue_number.isdigit():
            numeric_issues.append(int(candidate.issue_number))
    unique_issues = sorted(set(numeric_issues))
    gaps: list[int] = []
    if unique_issues:
        gaps = sorted(set(range(unique_issues[0], unique_issues[-1] + 1)) - set(unique_issues))
    duplicates = sorted(key for key, count in external_counts.items() if count > 1)
    clean = await clean_create_preview(session, batch_id=batch_id)
    clean.pop("eligible_record_ids", None)
    return {
        "batch": {
            "id": batch.id,
            "source_key": source.source_key,
            "status": batch.status,
            "snapshot_complete": batch.snapshot_complete,
            "warnings": batch.warning_summary_json,
            "discovered_count": batch.discovered_count,
            "valid_count": len(rows) - statuses[CatalogueRecordStatus.INVALID],
        },
        "status_counts": dict(sorted(statuses.items())),
        "action_counts": dict(sorted(actions.items())),
        "missing_required_fields": dict(sorted(missing.items())),
        "missing_factual_fields": dict(sorted(missing_factual.items())),
        "duplicate_external_keys": duplicates,
        "issue_diagnostics": {
            "numeric_count": len(numeric_issues),
            "minimum": unique_issues[0] if unique_issues else None,
            "maximum": unique_issues[-1] if unique_issues else None,
            "gaps": gaps,
        },
        "clean_create_preview": clean,
    }


async def decide_catalogue_record(
    session: AsyncSession,
    *,
    record_id: UUID,
    decision: Literal["rejected", "ignored"],
    operator_ref: str,
) -> CatalogueSourceRecord:
    operator = _operator_ref(operator_ref)
    row = await _review_record(session, record_id)
    row.status = decision
    row.proposed_action = CatalogueProposedAction.NONE
    row.reviewed_candidate_sha256 = row.candidate_sha256
    row.reviewed_at = await _database_now(session)
    row.review_metadata_json = {"operator_ref": operator, "decision": decision}
    row.error_code = None
    _audit(
        session,
        action=f"catalogue.candidate_{decision}",
        resource_type="catalogue_source_record",
        resource_id=row.id,
        operator_ref=operator,
    )
    await _refresh_batch_counts(session, row.batch_id)
    return row


async def _resolve_candidate_entities(
    mutation: CatalogueMutationService,
    candidate: CatalogueCandidate,
    *,
    source_key: str,
    source_record_key: str,
) -> tuple[
    CatalogueManufacturer, CatalogueBrand | None, CatalogueSeries | None, CatalogueScale | None
]:
    manufacturer = await mutation.resolve_or_create_manufacturer(candidate.manufacturer)
    inferred_brand = infer_catalogue_brand(
        candidate.name,
        candidate.prototype_model,
        source_key=source_key,
        source_record_key=source_record_key,
    )
    brand_name = candidate.brand or (inferred_brand.name if inferred_brand else None)
    brand = await mutation.resolve_or_create_brand(brand_name) if brand_name else None
    series = (
        await mutation.resolve_or_create_series(manufacturer.id, candidate.series)
        if candidate.series
        else None
    )
    scale = (
        await mutation.resolve_or_create_scale(candidate.scale_denominator)
        if candidate.scale_denominator is not None
        else None
    )
    return manufacturer, brand, series, scale


def _period_values(
    period: HistoricalPeriodInput | None,
) -> tuple[date | None, date | None, str | None, str | None]:
    if period is None:
        return None, None, None, None
    return period.start, period.end, period.precision, period.display_text


async def _apply_saratov_evidence(
    mutation: CatalogueMutationService,
    *,
    row: CatalogueSourceRecord,
    item: CatalogueItem,
    candidate: SaratovCatalogueCandidate,
) -> dict[str, int]:
    variants: dict[str, UUID] = {}
    for variant_fact in candidate.variants:
        variant = await mutation.create_variant(
            catalogue_item_id=item.id,
            designation=variant_fact.designation,
            execution_type=variant_fact.execution_type,
            source_record_id=row.id,
            source_fact_key=variant_fact.source_fact_key,
        )
        variants[variant_fact.source_fact_key] = variant.id

    assignments: dict[str, UUID] = {}
    for article_fact in candidate.article_assignments:
        period_start, period_end, period_precision, period_display_text = _period_values(
            article_fact.period
        )
        code = await mutation.resolve_or_create_article_code(
            namespace_key="saratov", display_code=article_fact.article_code
        )
        assignment = await mutation.create_article_assignment(
            article_code_id=code.id,
            catalogue_item_id=item.id,
            catalogue_variant_id=(
                variants[article_fact.variant_source_fact_key]
                if article_fact.variant_source_fact_key is not None
                else None
            ),
            sequence_ordinal=article_fact.sequence_ordinal,
            source_record_id=row.id,
            source_fact_key=article_fact.source_fact_key,
            period_start=period_start,
            period_end=period_end,
            period_precision=period_precision,
            period_display_text=period_display_text,
        )
        assignments[article_fact.source_fact_key] = assignment.id

    for production_fact in candidate.production_assignments:
        period_start, period_end, period_precision, period_display_text = _period_values(
            production_fact.period
        )
        manufacturer = await mutation.resolve_or_create_manufacturer(production_fact.manufacturer)
        await mutation.create_production_assignment(
            catalogue_item_id=item.id,
            catalogue_variant_id=(
                variants[production_fact.variant_source_fact_key]
                if production_fact.variant_source_fact_key is not None
                else None
            ),
            manufacturer_id=manufacturer.id,
            role=production_fact.role,
            sequence_ordinal=production_fact.sequence_ordinal,
            source_record_id=row.id,
            source_fact_key=production_fact.source_fact_key,
            period_start=period_start,
            period_end=period_end,
            period_precision=period_precision,
            period_display_text=period_display_text,
        )

    for price_fact in candidate.price_evidence:
        period_start, period_end, period_precision, period_display_text = _period_values(
            price_fact.period
        )
        await mutation.create_price_evidence(
            catalogue_item_id=item.id,
            catalogue_variant_id=(
                variants[price_fact.variant_source_fact_key]
                if price_fact.variant_source_fact_key is not None
                else None
            ),
            article_assignment_id=(
                assignments[price_fact.article_assignment_source_fact_key]
                if price_fact.article_assignment_source_fact_key is not None
                else None
            ),
            amount=price_fact.amount,
            currency_code=price_fact.currency_code,
            raw_price_text=price_fact.raw_price_text,
            source_record_id=row.id,
            source_fact_key=price_fact.source_fact_key,
            period_start=period_start,
            period_end=period_end,
            period_precision=period_precision,
            period_display_text=period_display_text,
        )

    return {
        "variants": len(candidate.variants),
        "article_assignments": len(candidate.article_assignments),
        "price_evidence": len(candidate.price_evidence),
        "production_assignments": len(candidate.production_assignments),
    }


async def _create_from_candidate(
    session: AsyncSession,
    mutation: CatalogueMutationService,
    row: CatalogueSourceRecord,
    candidate: CatalogueCandidate,
) -> tuple[CatalogueItem, dict[str, object]]:
    if isinstance(candidate, SaratovCatalogueCandidate):
        create_identity = f"saratov:{candidate.catalogue_key}"
    elif candidate.series is not None and candidate.issue_number is not None:
        create_identity = (
            f"series-issue:{normalize_catalogue_name(candidate.manufacturer, maximum_length=200)[1]}:"
            f"{normalize_catalogue_name(candidate.series, maximum_length=200)[1]}:"
            f"{candidate.issue_number}"
        )
    else:
        create_identity = (
            f"manufacturer-article-name:"
            f"{normalize_catalogue_name(candidate.manufacturer, maximum_length=200)[1]}:"
            f"{candidate.article_number or ''}:"
            f"{normalize_catalogue_name(candidate.name)[1]}"
        )
    await session.scalar(
        select(func.pg_advisory_xact_lock(func.hashtextextended(create_identity, 0)))
    )
    source = await session.get(CatalogueSource, row.source_id)
    if source is None:
        raise CatalogueIngestionError(CATALOGUE_SOURCE_UNAVAILABLE)
    manufacturer, brand, series, scale = await _resolve_candidate_entities(
        mutation,
        candidate,
        source_key=source.source_key,
        source_record_key=row.source_record_key,
    )
    await session.execute(
        select(CatalogueManufacturer.id)
        .where(CatalogueManufacturer.id == manufacturer.id)
        .with_for_update()
    )
    if series is not None:
        await session.execute(
            select(CatalogueSeries.id).where(CatalogueSeries.id == series.id).with_for_update()
        )
    collision: CatalogueItem | None = None
    if series is not None and candidate.issue_number is not None:
        collision = await session.scalar(
            select(CatalogueItem).where(
                CatalogueItem.series_id == series.id,
                CatalogueItem.issue_number == candidate.issue_number,
            )
        )
    elif candidate.article_number is not None:
        collision = await session.scalar(
            select(CatalogueItem).where(
                CatalogueItem.manufacturer_id == manufacturer.id,
                CatalogueItem.article_number == candidate.article_number,
                CatalogueItem.normalized_name == normalize_catalogue_name(candidate.name)[1],
            )
        )
    elif isinstance(candidate, SaratovCatalogueCandidate):
        collision = await session.scalar(
            select(CatalogueItem).where(
                CatalogueItem.manufacturer_id == manufacturer.id,
                CatalogueItem.normalized_name == normalize_catalogue_name(candidate.name)[1],
            )
        )
    if collision is not None:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    item = await mutation.create_item(
        manufacturer_id=manufacturer.id,
        brand_id=brand.id if brand else None,
        series_id=series.id if series else None,
        scale_id=scale.id if scale else None,
        name=candidate.name,
        article_number=candidate.article_number,
        issue_number=candidate.issue_number,
        prototype_model=candidate.prototype_model,
        colour_name=candidate.colour_name,
        release_date=candidate.release_date,
    )
    for alias in candidate.aliases:
        await mutation.resolve_or_create_alias(item.id, alias)
    evidence_counts: dict[str, int] = {}
    if isinstance(candidate, SaratovCatalogueCandidate):
        evidence_counts = await _apply_saratov_evidence(
            mutation, row=row, item=item, candidate=candidate
        )
    await mutation.create_or_update_source_link(
        source_record=row, catalogue_item_id=item.id, mark_applied=True
    )
    after = _candidate_projection(candidate)
    changes: dict[str, object] = {
        "action": "create",
        "fields": {
            key: {"before": None, "after": value}
            for key, value in after.items()
            if value not in (None, [])
        },
    }
    if evidence_counts:
        changes["evidence_counts"] = evidence_counts
    return item, changes


async def _link_candidate(
    session: AsyncSession,
    mutation: CatalogueMutationService,
    row: CatalogueSourceRecord,
    candidate: CatalogueCandidate,
) -> tuple[CatalogueItem, dict[str, object]]:
    if row.target_catalogue_item_id is None:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    item = await session.scalar(
        select(CatalogueItem)
        .where(
            CatalogueItem.id == row.target_catalogue_item_id,
            CatalogueItem.merged_into_id.is_(None),
        )
        .with_for_update()
    )
    if item is None:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    evidence_counts: dict[str, int] = {}
    if isinstance(candidate, SaratovCatalogueCandidate):
        evidence_counts = await _apply_saratov_evidence(
            mutation, row=row, item=item, candidate=candidate
        )
    try:
        await mutation.create_or_update_source_link(
            source_record=row, catalogue_item_id=item.id, mark_applied=True
        )
    except ValueError as exc:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT) from exc
    changes: dict[str, object] = {"action": "link", "fields": {}}
    if evidence_counts:
        changes["evidence_counts"] = evidence_counts
    return item, changes


async def _update_from_candidate(
    session: AsyncSession,
    mutation: CatalogueMutationService,
    row: CatalogueSourceRecord,
    candidate: CatalogueCandidate,
) -> tuple[CatalogueItem, dict[str, object]]:
    if row.target_catalogue_item_id is None:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    item = await session.scalar(
        select(CatalogueItem)
        .where(
            CatalogueItem.id == row.target_catalogue_item_id,
            CatalogueItem.merged_into_id.is_(None),
        )
        .with_for_update()
    )
    if item is None:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    metadata = row.review_metadata_json
    fields = metadata.get("fields")
    expected = metadata.get("expected")
    if not isinstance(fields, list) or not isinstance(expected, dict):
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    canonical_before = await _item_projection(session, item)
    if any(canonical_before.get(str(field)) != expected.get(str(field)) for field in fields):
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    candidate_values = _candidate_projection(candidate)
    if any(candidate_values.get(str(field)) is None for field in fields):
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)

    updates: dict[str, object] = {}
    scalar_attributes = {
        "name": "name",
        "article_number": "article_number",
        "issue_number": "issue_number",
        "prototype_model": "prototype_model",
        "colour_name": "colour_name",
        "release_date": "release_date",
    }
    if "manufacturer" in fields and item.series_id is not None and "series" not in fields:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    relationship_updates: dict[str, tuple[str, UUID]] = {}
    manufacturer_id = item.manufacturer_id
    if "manufacturer" in fields:
        manufacturer = await mutation.resolve_or_create_manufacturer(candidate.manufacturer)
        manufacturer_id = manufacturer.id
        relationship_updates["manufacturer"] = ("manufacturer_id", manufacturer.id)
    if "brand" in fields and candidate.brand is not None:
        brand = await mutation.resolve_or_create_brand(candidate.brand)
        relationship_updates["brand"] = ("brand_id", brand.id)
    if "series" in fields and candidate.series is not None:
        series = await mutation.resolve_or_create_series(manufacturer_id, candidate.series)
        relationship_updates["series"] = ("series_id", series.id)
    if "scale" in fields and candidate.scale_denominator is not None:
        scale = await mutation.resolve_or_create_scale(candidate.scale_denominator)
        relationship_updates["scale"] = ("scale_id", scale.id)
    for field in fields:
        field_name = str(field)
        if field_name in {"manufacturer", "brand", "series", "scale"}:
            relationship = relationship_updates.get(field_name)
            if relationship is None:
                raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
            attribute, value = relationship
            updates[attribute] = value
        elif field_name in scalar_attributes:
            value = getattr(candidate, scalar_attributes[field_name])
            if value is None:
                raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
            updates[scalar_attributes[field_name]] = value
        elif field_name == "aliases":
            for alias in candidate.aliases:
                await mutation.resolve_or_create_alias(item.id, alias)
        else:
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    if updates:
        await mutation.update_item_allowlisted(item, updates)
    try:
        await mutation.create_or_update_source_link(
            source_record=row, catalogue_item_id=item.id, mark_applied=True
        )
    except ValueError as exc:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT) from exc
    canonical_after = await _item_projection(session, item)
    return item, {
        "action": "update",
        "fields": {
            str(field): {
                "before": canonical_before.get(str(field)),
                "after": canonical_after.get(str(field)),
            }
            for field in fields
        },
    }


async def _apply_record_transaction(
    session: AsyncSession,
    *,
    record_id: UUID,
    expected_candidate_hash: bytes,
    operator_ref: str,
) -> str:
    operator = _operator_ref(operator_ref)
    row = await session.scalar(
        select(CatalogueSourceRecord).where(CatalogueSourceRecord.id == record_id).with_for_update()
    )
    if row is None:
        raise CatalogueIngestionError(CATALOGUE_RECORD_INVALID)
    current_candidate_hash = sha256_json(row.candidate_json)
    if row.status == CatalogueRecordStatus.APPLIED and row.applied_at is not None:
        if (
            row.candidate_sha256 != expected_candidate_hash
            or row.reviewed_candidate_sha256 != expected_candidate_hash
            or current_candidate_hash != expected_candidate_hash
        ):
            raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
        return f"catalogue-record-applied:{row.target_catalogue_item_id}"
    if (
        row.status != CatalogueRecordStatus.APPROVED
        or row.candidate_sha256 != expected_candidate_hash
        or row.reviewed_candidate_sha256 != expected_candidate_hash
        or current_candidate_hash != expected_candidate_hash
    ):
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    candidate = _candidate_from_json(row.candidate_json)
    mutation = CatalogueMutationService(session)
    if row.proposed_action == CatalogueProposedAction.CREATE:
        item, changes = await _create_from_candidate(session, mutation, row, candidate)
        audit_action = "catalogue.item_created_from_ingestion"
    elif row.proposed_action == CatalogueProposedAction.LINK:
        item, changes = await _link_candidate(session, mutation, row, candidate)
        audit_action = "catalogue.source_record_linked"
    elif row.proposed_action == CatalogueProposedAction.UPDATE:
        item, changes = await _update_from_candidate(session, mutation, row, candidate)
        audit_action = "catalogue.item_updated_from_ingestion"
    else:
        raise CatalogueIngestionError(CATALOGUE_APPLY_CONFLICT)
    row.target_catalogue_item_id = item.id
    row.applied_change_json = changes
    row.applied_at = await _database_now(session)
    row.status = CatalogueRecordStatus.APPLIED
    row.error_code = None
    await record_ingestion_assertions(
        session,
        source_record=row,
        catalogue_item=item,
        original_catalogue_item_id=item.id,
    )
    _audit(
        session,
        action=audit_action,
        resource_type="catalogue_source_record",
        resource_id=row.id,
        operator_ref=operator,
        metadata={"catalogue_item_id": str(item.id)},
    )
    await _refresh_batch_counts(session, row.batch_id)
    return f"catalogue-record-applied:{item.id}"


async def apply_catalogue_record(
    sessions: async_sessionmaker[AsyncSession],
    *,
    record_id: UUID,
    expected_candidate_hash: bytes,
    operator_ref: str,
) -> str:
    """Apply one approved record atomically and settle stale approval for review."""

    try:
        async with sessions.begin() as session:
            return await _apply_record_transaction(
                session,
                record_id=record_id,
                expected_candidate_hash=expected_candidate_hash,
                operator_ref=operator_ref,
            )
    except CatalogueIngestionError as exc:
        if exc.code == CATALOGUE_APPLY_CONFLICT:
            async with sessions.begin() as session:
                row = await session.scalar(
                    select(CatalogueSourceRecord)
                    .where(CatalogueSourceRecord.id == record_id)
                    .with_for_update()
                )
                if row is not None and row.status == CatalogueRecordStatus.APPROVED:
                    row.status = CatalogueRecordStatus.NEEDS_REVIEW
                    row.proposed_action = CatalogueProposedAction.CONFLICT
                    row.reviewed_candidate_sha256 = None
                    row.error_code = CATALOGUE_APPLY_CONFLICT
                    await _refresh_batch_counts(session, row.batch_id)
        raise


async def mark_catalogue_job_terminal_failure(
    session: AsyncSession, *, job_kind: str, resource_id: UUID
) -> None:
    if job_kind == "catalogue_ingest_batch":
        batch = await session.scalar(
            select(CatalogueIngestionBatch)
            .where(CatalogueIngestionBatch.id == resource_id)
            .with_for_update()
        )
        if batch is not None and batch.status in {
            CatalogueBatchStatus.QUEUED,
            CatalogueBatchStatus.PROCESSING,
        }:
            batch.status = CatalogueBatchStatus.FAILED
            batch.error_code = CATALOGUE_INTERNAL_FAILURE
            batch.failed_count = max(batch.failed_count, 1)
            batch.completed_at = await _database_now(session)
    elif job_kind == "catalogue_apply_record":
        row = await session.scalar(
            select(CatalogueSourceRecord)
            .where(CatalogueSourceRecord.id == resource_id)
            .with_for_update()
        )
        if row is not None and row.status == CatalogueRecordStatus.APPROVED:
            row.status = CatalogueRecordStatus.NEEDS_REVIEW
            row.proposed_action = CatalogueProposedAction.CONFLICT
            row.reviewed_candidate_sha256 = None
            row.error_code = CATALOGUE_INTERNAL_FAILURE
            await _refresh_batch_counts(session, row.batch_id)


def source_record_not_seen_in_latest_complete_batch(
    *,
    link: CatalogueItemSourceLink,
    latest_complete_batch_record_ids: set[UUID],
) -> bool:
    """Derived absence marker; it never mutates Catalogue or provenance."""

    return link.latest_seen_record_id not in latest_complete_batch_record_ids
