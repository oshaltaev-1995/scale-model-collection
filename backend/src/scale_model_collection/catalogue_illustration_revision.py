"""P3.6A-R1 reference-coverage and visual-consistency revision tooling.

The revision is deliberately layered over the immutable P3.6A experiment. It performs deeper
lawful discovery, re-verifies Openverse discoveries against Wikimedia Commons, requires an
image-level semantic gate before a reference becomes generation-ready, and records batch-level
consistency QA. It has no application database dependency and cannot publish Catalogue media.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit, urlunsplit

import httpx
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, model_validator

from scale_model_collection.catalogue_illustration_poc import (
    MAX_REFERENCE_BYTES,
    AttemptRecord,
    PocRun,
    QaResult,
    ReferenceCandidate,
    ResolutionConfidence,
    TargetGranularity,
    VehicleSpec,
    classify_licence,
    compute_metrics,
    normalize_identity,
    parse_commons_candidates,
    rank_reference,
    search_aliases,
    target_granularity,
    validate_remote_url,
)

R1_STATE_VERSION = "p3.6a-r1-state-1"
R1_PACKET_VERSION = "p3.6a-r1-generation-packet-2"
R1_TEMPLATE_VERSION = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2"
R1_REFERENCE_QA_VERSION = "p3.6a-r1-reference-qa-1"
R1_BATCH_QA_VERSION = "p3.6a-r1-batch-qa-1"
R1_USER_AGENT = "ScaleModelCollection-P3.6A-R1/1.0 (github.com/oshaltaev-1995)"
MAX_QUERY_ALIASES = 8
MAX_DEEP_CANDIDATES = 8
MAX_SELECTED_REFERENCES = 3
MAX_SOURCE_PAGES = 2


class ReferenceVisualSemanticInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_key: str = Field(min_length=1)
    candidate_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    identity_match: int = Field(ge=0, le=100)
    body_type_match: int = Field(ge=0, le=100)
    single_dominant_vehicle: int = Field(ge=0, le=100)
    exterior_view: int = Field(ge=0, le=100)
    original_configuration: int = Field(ge=0, le=100)
    unobstructed_geometry: int = Field(ge=0, le=100)
    watermark_free: int = Field(ge=0, le=100)
    useful_angle: int = Field(ge=0, le=100)
    identity_granularity: TargetGranularity
    problems: list[str] = Field(default_factory=list, max_length=20)
    confidence: ResolutionConfidence


class ReferenceVisualAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_version: Literal["p3.6a-r1-reference-qa-1"]
    vehicle_key: str
    candidate_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    technical_score: int = Field(ge=0, le=100)
    semantic_score: int = Field(ge=0, le=100)
    total_score: int = Field(ge=0, le=100)
    identity_granularity: TargetGranularity
    problems: list[str]
    confidence: ResolutionConfidence
    recommendation: Literal["pass", "reject", "review"]


class R1Reference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: ReferenceCandidate
    local_path: str
    discovered_via: list[Literal["baseline", "commons_category", "commons_search", "openverse"]]
    visual_assessment: ReferenceVisualAssessment | None = None


class GenerationPacketV2(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_version: Literal["p3.6a-r1-generation-packet-2"]
    vehicle_key: str
    canonical_vehicle_name: str
    aliases: list[str]
    manufacturer: str
    production_years: str | None
    body_type: str
    target_modification: str | None
    target_granularity: TargetGranularity
    critical_visual_characteristics: list[str]
    known_ambiguity: str | None
    selected_references: list[ReferenceCandidate]
    reference_assessments: list[ReferenceVisualAssessment]
    licence_summary: list[str]
    generation_template_version: Literal["COLLECTOR_CATALOGUE_ILLUSTRATION_V2"]
    generation_provider: str
    generation_model: str
    style_anchor: dict[str, str]
    output_specification: dict[str, str]
    prompt: str


class BatchConsistencyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_keys: list[str] = Field(min_length=2)
    viewpoint: int = Field(ge=0, le=100)
    framing_and_scale: int = Field(ge=0, le=100)
    background: int = Field(ge=0, le=100)
    lighting: int = Field(ge=0, le=100)
    rendering_detail: int = Field(ge=0, le=100)
    palette_cohesion: int = Field(ge=0, le=100)
    outlier_vehicle_keys: list[str] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list, max_length=20)
    confidence: ResolutionConfidence

    @model_validator(mode="after")
    def outliers_belong_to_batch(self) -> BatchConsistencyInput:
        if not set(self.outlier_vehicle_keys).issubset(self.vehicle_keys):
            raise ValueError("batch outliers must belong to the assessed vehicle set")
        return self


class BatchConsistencyResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qa_version: Literal["p3.6a-r1-batch-qa-1"]
    vehicle_keys: list[str]
    total_score: int = Field(ge=0, le=100)
    outlier_vehicle_keys: list[str]
    problems: list[str]
    confidence: ResolutionConfidence
    recommendation: Literal["pass", "review", "fail"]


class DiscoveryCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    commons_category_candidates: int = 0
    commons_search_candidates: int = 0
    commons_html_candidates: int = 0
    openverse_results: int = 0
    openverse_wikimedia_results: int = 0
    openverse_unverifiable_results: int = 0
    primary_verified_candidates: int = 0
    downloaded_shortlist: int = 0


class R1VehicleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_key: str
    discovery_completed: bool = False
    discovery_counts: DiscoveryCounts = Field(default_factory=DiscoveryCounts)
    reference_candidates: list[R1Reference] = Field(default_factory=list)
    accepted_reference_checksums: list[str] = Field(default_factory=list)
    packet_v2: GenerationPacketV2 | None = None
    attempts: list[AttemptRecord] = Field(default_factory=list)
    selected_attempt: int | None = None
    warnings: list[str] = Field(default_factory=list)


class R1Run(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_version: Literal["p3.6a-r1-state-1"]
    manifest_version: str
    baseline_state_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    baseline_metrics: dict[str, float | int | None]
    created_at: datetime
    updated_at: datetime
    vehicles: list[R1VehicleResult]
    batch_consistency: BatchConsistencyResult | None = None


class DeepDiscoveryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidates: list[ReferenceCandidate]
    discovered_via: dict[str, list[str]]
    counts: DiscoveryCounts
    warnings: list[str] = Field(default_factory=list)


def semantic_assessments_for_vehicle(
    rows: Sequence[ReferenceVisualSemanticInput], vehicle_key: str
) -> dict[str, ReferenceVisualSemanticInput]:
    return {row.candidate_checksum: row for row in rows if row.vehicle_key == vehicle_key}


def commons_html_identity_queries(vehicle: VehicleSpec) -> list[str]:
    aliases = search_aliases(vehicle)
    return sorted(
        dict.fromkeys([vehicle.canonical_name, vehicle.model, *aliases]),
        key=lambda value: (-len(value), value.casefold()),
    )[:3]


def initialize_r1_run(baseline: PocRun, *, baseline_bytes: bytes) -> R1Run:
    now = datetime.now(UTC)
    return R1Run(
        state_version=R1_STATE_VERSION,
        manifest_version=baseline.manifest_version,
        baseline_state_sha256=hashlib.sha256(baseline_bytes).hexdigest(),
        baseline_metrics=compute_metrics(baseline),
        created_at=now,
        updated_at=now,
        vehicles=[R1VehicleResult(vehicle_key=row.vehicle_key) for row in baseline.vehicles],
    )


def load_or_initialize_r1_run(baseline: PocRun, baseline_path: Path, state_path: Path) -> R1Run:
    baseline_bytes = baseline_path.read_bytes()
    baseline_sha256 = hashlib.sha256(baseline_bytes).hexdigest()
    if not state_path.exists():
        run = initialize_r1_run(baseline, baseline_bytes=baseline_bytes)
        save_r1_run(run, state_path)
        return run
    run = R1Run.model_validate_json(state_path.read_text(encoding="utf-8"))
    if run.baseline_state_sha256 != baseline_sha256:
        raise ValueError("R1 state baseline SHA-256 mismatch")
    if run.manifest_version != baseline.manifest_version:
        raise ValueError("R1 state manifest version mismatch")
    if [row.vehicle_key for row in run.vehicles] != [row.vehicle_key for row in baseline.vehicles]:
        raise ValueError("R1 state vehicle set mismatch")
    return run


def save_r1_run(run: R1Run, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(run.model_dump_json(indent=2), encoding="utf-8")
    temporary.replace(path)


def _candidate_identity(candidate: ReferenceCandidate) -> str:
    parsed = urlsplit(candidate.original_file_url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def merge_discoveries(
    sources: Sequence[tuple[str, Sequence[ReferenceCandidate]]],
) -> tuple[list[ReferenceCandidate], dict[str, list[str]]]:
    candidates: dict[str, ReferenceCandidate] = {}
    provenance: dict[str, set[str]] = {}
    for source, rows in sources:
        for candidate in rows:
            identity = _candidate_identity(candidate)
            candidates.setdefault(identity, candidate)
            provenance.setdefault(identity, set()).add(source)
    return list(candidates.values()), {
        key: sorted(value) for key, value in sorted(provenance.items())
    }


def parse_openverse_pageids(payload: Mapping[str, object]) -> tuple[set[str], int, int]:
    """Return Commons page IDs only; all other Openverse results remain discovery-only."""

    results = payload.get("results")
    if not isinstance(results, Sequence):
        return set(), 0, 0
    pageids: set[str] = set()
    total = 0
    unverifiable = 0
    for result in results:
        if not isinstance(result, Mapping):
            continue
        total += 1
        landing = result.get("foreign_landing_url")
        source = result.get("source")
        if not isinstance(landing, str) or source != "wikimedia":
            unverifiable += 1
            continue
        try:
            validate_remote_url(landing, purpose="reference_page")
        except ValueError:
            unverifiable += 1
            continue
        values = parse_qs(urlsplit(landing).query).get("curid", [])
        if values and values[0].isdigit():
            pageids.add(values[0])
        else:
            unverifiable += 1
    return pageids, total, unverifiable


def parse_openverse_candidates(
    payload: Mapping[str, object], *, qid: str | None, retrieved_at: datetime
) -> tuple[list[ReferenceCandidate], int, int]:
    """Parse Commons-hosted Openverse results pending primary-page verification."""

    results = payload.get("results")
    if not isinstance(results, Sequence):
        return [], 0, 0
    parsed: list[ReferenceCandidate] = []
    total = 0
    unverifiable = 0
    for result in results:
        if not isinstance(result, Mapping):
            continue
        total += 1
        landing = result.get("foreign_landing_url")
        file_url = result.get("url")
        source = result.get("source")
        title = result.get("title")
        width = result.get("width")
        height = result.get("height")
        filetype = result.get("filetype")
        if not (
            source == "wikimedia"
            and isinstance(landing, str)
            and isinstance(file_url, str)
            and isinstance(title, str)
            and isinstance(width, int)
            and isinstance(height, int)
            and width > 0
            and height > 0
            and isinstance(filetype, str)
        ):
            unverifiable += 1
            continue
        try:
            validate_remote_url(landing, purpose="reference_page")
            validate_remote_url(file_url, purpose="image")
        except ValueError:
            unverifiable += 1
            continue
        raw_identifier = result.get("license")
        version = result.get("license_version")
        if not isinstance(raw_identifier, str):
            unverifiable += 1
            continue
        identifier = {
            "pdm": "Public Domain Mark",
            "cc0": "CC0",
            "by": f"CC BY {version}" if isinstance(version, str) else "CC BY",
        }.get(raw_identifier, raw_identifier)
        creator = result.get("creator") if isinstance(result.get("creator"), str) else None
        attribution = (
            result.get("attribution") if isinstance(result.get("attribution"), str) else creator
        )
        licence_url = (
            result.get("license_url") if isinstance(result.get("license_url"), str) else None
        )
        licence = classify_licence(
            identifier=identifier,
            name=identifier,
            url=licence_url,
            author=creator,
            attribution_text=attribution,
            copyright_status=None,
        )
        mime = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
        }.get(filetype.casefold())
        if mime is None:
            unverifiable += 1
            continue
        parsed.append(
            ReferenceCandidate(
                source_system="openverse",
                source_page_url=landing,
                original_file_url=file_url,
                canonical_entity_qid=qid,
                title=title,
                description=(
                    result.get("description")
                    if isinstance(result.get("description"), str)
                    else None
                ),
                creator=creator,
                licence=licence,
                retrieved_at=retrieved_at,
                width=width,
                height=height,
                mime_type=mime,
                raw_metadata={
                    "openverse_id": result.get("id"),
                    "provider": result.get("provider"),
                    "source": source,
                    "foreign_landing_url": landing,
                    "licence": raw_identifier,
                    "licence_version": version,
                },
                matching_confidence=ResolutionConfidence.MEDIUM,
                exclusion_reason=None if licence.eligible else licence.exclusion_reason,
            )
        )
    return parsed, total, unverifiable


def verify_commons_primary_page(
    candidate: ReferenceCandidate, page_html: str
) -> ReferenceCandidate:
    """Verify an Openverse licence against Commons' file-page licence template."""

    normalized_html = html.unescape(page_html).replace("&#95;", "_")
    short_match = re.search(
        r'<span[^>]*class="[^"]*licensetpl_short[^"]*"[^>]*>(.*?)</span>',
        normalized_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    link_match = re.search(
        r'<span[^>]*class="[^"]*licensetpl_link[^"]*"[^>]*>(.*?)</span>',
        normalized_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if short_match is None:
        return candidate.model_copy(
            update={
                "exclusion_reason": "primary_licence_marker_missing",
                "licence": candidate.licence.model_copy(
                    update={"eligible": False, "exclusion_reason": "primary_licence_marker_missing"}
                ),
            }
        )
    primary_name = " ".join(re.sub(r"<[^>]+>", " ", short_match.group(1)).split())
    primary_url = (
        " ".join(re.sub(r"<[^>]+>", " ", link_match.group(1)).split())
        if link_match
        else candidate.licence.url
    )
    primary = classify_licence(
        identifier=primary_name,
        name=primary_name,
        url=primary_url,
        author=candidate.creator,
        attribution_text=candidate.licence.attribution_text,
        copyright_status=candidate.licence.copyright_status,
    )
    matches = primary.identifier == candidate.licence.identifier
    if not primary.eligible or not matches:
        reason = "primary_licence_not_allowlisted" if not primary.eligible else "licence_mismatch"
        return candidate.model_copy(
            update={
                "exclusion_reason": reason,
                "licence": primary.model_copy(
                    update={"eligible": False, "exclusion_reason": reason}
                ),
            }
        )
    raw = dict(candidate.raw_metadata)
    raw["primary_verification"] = {
        "system": "wikimedia_commons_file_page",
        "licence_name": primary_name,
        "licence_url": primary_url,
    }
    return candidate.model_copy(
        update={"licence": primary, "exclusion_reason": None, "raw_metadata": raw}
    )


def parse_commons_search_links(page_html: str) -> list[str]:
    normalized = html.unescape(page_html)
    links: dict[str, None] = {}
    for match in re.finditer(r'href="(/wiki/File:[^"]+)"', normalized):
        path = match.group(1)
        url = f"https://commons.wikimedia.org{path}"
        try:
            validate_remote_url(url, purpose="reference_page")
        except ValueError:
            continue
        links.setdefault(url, None)
    return list(links)


def parse_commons_file_page(
    page_url: str, page_html: str, *, qid: str | None, retrieved_at: datetime
) -> ReferenceCandidate | None:
    """Extract bounded factual metadata from one authoritative Commons file page."""

    normalized = html.unescape(page_html).replace("&#95;", "_")
    full_image = re.search(
        r'<div class="fullImageLink"[^>]*>.*?<a href="([^"]+)".*?<img[^>]*data-file-width="(\d+)"[^>]*data-file-height="(\d+)"',
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    mime_match = re.search(
        r'<span class="mime-type">([^<]+)</span>', normalized, flags=re.IGNORECASE
    )
    short_match = re.search(
        r'<span[^>]*class="[^"]*licensetpl_short[^"]*"[^>]*>(.*?)</span>',
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if full_image is None or mime_match is None or short_match is None:
        return None
    file_url = full_image.group(1)
    width = int(full_image.group(2))
    height = int(full_image.group(3))
    mime = " ".join(mime_match.group(1).split()).lower()
    link_match = re.search(
        r'<span[^>]*class="[^"]*licensetpl_link[^"]*"[^>]*>(.*?)</span>',
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    author_match = re.search(
        r'id="fileinfotpl_aut"[^>]*>.*?</td>\s*<td[^>]*>(.*?)</td>',
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    author = (
        " ".join(re.sub(r"<[^>]+>", " ", author_match.group(1)).split()) if author_match else None
    )
    licence_name = " ".join(re.sub(r"<[^>]+>", " ", short_match.group(1)).split())
    licence_url = (
        " ".join(re.sub(r"<[^>]+>", " ", link_match.group(1)).split()) if link_match else None
    )
    licence = classify_licence(
        identifier=licence_name,
        name=licence_name,
        url=licence_url,
        author=author,
        attribution_text=author,
        copyright_status=None,
    )
    title = unquote(urlsplit(page_url).path.rsplit("/", 1)[-1]).removeprefix("File:")
    og_image = re.search(
        r'<meta property="og:image" content="([^"]+)"', normalized, flags=re.IGNORECASE
    )
    retrieval_url = og_image.group(1) if og_image else None
    try:
        validate_remote_url(page_url, purpose="reference_page")
        validate_remote_url(file_url, purpose="image")
        if retrieval_url:
            validate_remote_url(retrieval_url, purpose="image")
    except ValueError:
        return None
    return ReferenceCandidate(
        source_system="wikimedia_commons",
        source_page_url=page_url,
        original_file_url=file_url,
        retrieval_url=retrieval_url,
        canonical_entity_qid=qid,
        title=title,
        creator=author,
        licence=licence,
        retrieved_at=retrieved_at,
        width=width,
        height=height,
        mime_type=mime,
        raw_metadata={
            "primary_verification": {
                "system": "wikimedia_commons_file_page",
                "licence_name": licence_name,
                "licence_url": licence_url,
            }
        },
        matching_confidence=ResolutionConfidence.MEDIUM,
        exclusion_reason=None if licence.eligible else licence.exclusion_reason,
    )


def shortlist_candidates(
    vehicle: VehicleSpec,
    candidates: Sequence[ReferenceCandidate],
    *,
    limit: int = MAX_DEEP_CANDIDATES,
) -> list[ReferenceCandidate]:
    ranked = [rank_reference(vehicle, candidate) for candidate in candidates]
    eligible = [
        candidate
        for candidate in ranked
        if candidate.licence.eligible and candidate.exclusion_reason is None
    ]
    return sorted(
        eligible,
        key=lambda candidate: (-candidate.rank_score, candidate.title, candidate.source_page_url),
    )[:limit]


def evaluate_reference_visual(
    *,
    vehicle_key: str,
    candidate: ReferenceCandidate,
    candidate_path: Path,
    semantic: ReferenceVisualSemanticInput | None,
) -> ReferenceVisualAssessment:
    data = candidate_path.read_bytes()
    checksum = hashlib.sha256(data).hexdigest()
    if candidate.checksum != checksum:
        raise ValueError("reference bytes do not match recorded checksum")
    if semantic is not None and semantic.candidate_checksum != checksum:
        raise ValueError("semantic assessment checksum does not match reference")
    try:
        with Image.open(BytesIO(data)) as image:
            image.load()
            width, height = image.size
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("reference is not a decodable image") from exc
    problems: list[str] = []
    minimum_edge = min(width, height)
    aspect = width / height
    technical_score = 100
    if minimum_edge < 800:
        technical_score -= 40
        problems.append("reference is below the 800 px minimum edge")
    if not 0.5 <= aspect <= 3.0:
        technical_score -= 30
        problems.append("reference aspect ratio is unsuitable for vehicle geometry")
    if len(data) > MAX_REFERENCE_BYTES:
        technical_score = 0
        problems.append("reference exceeds the bounded byte limit")
    if semantic is None:
        return ReferenceVisualAssessment(
            assessment_version=R1_REFERENCE_QA_VERSION,
            vehicle_key=vehicle_key,
            candidate_checksum=checksum,
            width=width,
            height=height,
            technical_score=max(0, technical_score),
            semantic_score=0,
            total_score=max(0, technical_score // 2),
            identity_granularity=TargetGranularity.GENERIC_FALLBACK,
            problems=[*problems, "semantic reference assessment is required"],
            confidence=ResolutionConfidence.LOW,
            recommendation="review",
        )
    semantic_values = [
        semantic.identity_match,
        semantic.body_type_match,
        semantic.single_dominant_vehicle,
        semantic.exterior_view,
        semantic.original_configuration,
        semantic.unobstructed_geometry,
        semantic.watermark_free,
        semantic.useful_angle,
    ]
    semantic_score = round(sum(semantic_values) / len(semantic_values))
    problems.extend(semantic.problems)
    hard_failure = min(semantic_values[:7]) < 60
    total_score = round(max(0, technical_score) * 0.25 + semantic_score * 0.75)
    recommendation: Literal["pass", "reject", "review"]
    if hard_failure or total_score < 65:
        recommendation = "reject"
    elif total_score >= 82 and semantic.confidence in {
        ResolutionConfidence.EXACT,
        ResolutionConfidence.HIGH,
    }:
        recommendation = "pass"
    else:
        recommendation = "review"
    return ReferenceVisualAssessment(
        assessment_version=R1_REFERENCE_QA_VERSION,
        vehicle_key=vehicle_key,
        candidate_checksum=checksum,
        width=width,
        height=height,
        technical_score=max(0, technical_score),
        semantic_score=semantic_score,
        total_score=total_score,
        identity_granularity=semantic.identity_granularity,
        problems=sorted(set(problems)),
        confidence=semantic.confidence,
        recommendation=recommendation,
    )


def accepted_references(vehicle: R1VehicleResult) -> list[R1Reference]:
    accepted = [
        row
        for row in vehicle.reference_candidates
        if row.visual_assessment is not None
        and row.visual_assessment.recommendation == "pass"
        and row.candidate.checksum in vehicle.accepted_reference_checksums
    ]
    return sorted(
        accepted,
        key=lambda row: (-row.visual_assessment.total_score, -row.candidate.rank_score),  # type: ignore[union-attr]
    )[:MAX_SELECTED_REFERENCES]


def build_generation_packet_v2(
    vehicle: VehicleSpec,
    references: Sequence[R1Reference],
    *,
    provider: str,
    model: str,
) -> GenerationPacketV2:
    if not references:
        raise ValueError("visually accepted references are required")
    if vehicle.resolution_confidence in {ResolutionConfidence.LOW, ResolutionConfidence.UNRESOLVED}:
        raise ValueError("low-confidence identity is not generation-ready")
    assessments = [row.visual_assessment for row in references]
    if any(row is None or row.recommendation != "pass" for row in assessments):
        raise ValueError("every selected reference must pass the R1 visual gate")
    candidates = [row.candidate for row in references]
    granularities = {row.identity_granularity for row in assessments if row is not None}
    granularity = target_granularity(vehicle, candidates)
    if TargetGranularity.VEHICLE_FAMILY in granularities:
        granularity = TargetGranularity.VEHICLE_FAMILY
    critical = [
        vehicle.body_type,
        "correct door count and body configuration",
        "correct wheelbase, overhangs, roofline, and greenhouse",
        "correct grille, headlight, taillight, and bumper arrangement",
        "period-appropriate factory wheels and trim",
        "complete unmodified vehicle with no crop through bodywork",
    ]
    style_anchor = {
        "viewpoint": "front-left three-quarter, eye level at headlamp height",
        "framing": "complete vehicle, centred, approximately 78% of canvas width",
        "background": "uniform museum ivory #F3EAD8, no texture or checkerboard",
        "lighting": "soft upper-left archival studio key, restrained shadow directly below",
        "rendering": "precise museum catalogue illustration, realistic proportions, consistent detail",
        "palette": "historically plausible muted factory colour; no decorative graphics",
    }
    prompt = "\n".join(
        [
            "Use case: product-mockup",
            "Asset type: proprietary Collector Catalogue vehicle illustration revision",
            f"Primary request: create a historically recognizable illustration of {vehicle.canonical_name}",
            f"Subject: {vehicle.canonical_name}, {vehicle.body_type}, {vehicle.production_years or 'period-correct'}",
            *(f"Style anchor {key}: {value}" for key, value in style_anchor.items()),
            "Constraints: use the supplied lawful references only for vehicle identity and geometry; preserve exact body type and door count",
            "Constraints: show one complete vehicle only; no registration text, logos rendered as random text, people, scenery, packaging, or stands",
            "Avoid: toy/diecast appearance, tuning, custom wheels, special liveries, damage, watermarks, baked transparency grids, invented panels or badges",
            f"Critical visual characteristics: {'; '.join(critical)}",
            f"Identity granularity: {granularity.value}",
            f"Known ambiguity: {vehicle.ambiguity_notes or 'none recorded'}",
        ]
    )
    return GenerationPacketV2(
        packet_version=R1_PACKET_VERSION,
        vehicle_key=vehicle.key,
        canonical_vehicle_name=vehicle.canonical_name,
        aliases=search_aliases(vehicle),
        manufacturer=vehicle.manufacturer,
        production_years=vehicle.production_years,
        body_type=vehicle.body_type,
        target_modification=vehicle.modification,
        target_granularity=granularity,
        critical_visual_characteristics=critical,
        known_ambiguity=vehicle.ambiguity_notes,
        selected_references=candidates,
        reference_assessments=[row for row in assessments if row is not None],
        licence_summary=[
            f"{row.candidate.licence.name}: {row.candidate.source_page_url}" for row in references
        ],
        generation_template_version=R1_TEMPLATE_VERSION,
        generation_provider=provider,
        generation_model=model,
        style_anchor=style_anchor,
        output_specification={
            "master": "high-quality PNG",
            "derivative": "WebP, 960 px maximum edge",
            "canvas": "1536×1024 landscape preferred",
            "background": "uniform museum ivory #F3EAD8",
        },
        prompt=prompt,
    )


def evaluate_batch_consistency(value: BatchConsistencyInput) -> BatchConsistencyResult:
    scores = [
        value.viewpoint,
        value.framing_and_scale,
        value.background,
        value.lighting,
        value.rendering_detail,
        value.palette_cohesion,
    ]
    total = round(sum(scores) / len(scores))
    recommendation: Literal["pass", "review", "fail"] = (
        "fail" if min(scores) < 55 or total < 65 else "pass" if total >= 82 else "review"
    )
    return BatchConsistencyResult(
        qa_version=R1_BATCH_QA_VERSION,
        vehicle_keys=value.vehicle_keys,
        total_score=total,
        outlier_vehicle_keys=value.outlier_vehicle_keys,
        problems=value.problems,
        confidence=value.confidence,
        recommendation=recommendation,
    )


def compute_r1_metrics(baseline: PocRun, revision: R1Run) -> dict[str, float | int | None]:
    total = len(revision.vehicles)
    accepted_keys = {row.vehicle_key for row in revision.vehicles if accepted_references(row)}
    baseline_generated = {row.vehicle_key for row in baseline.vehicles if row.attempts}
    revision_generated = {row.vehicle_key for row in revision.vehicles if row.attempts}
    combined_generated = baseline_generated | revision_generated
    passed = set()
    exact = set()
    family = set()
    for baseline_row in baseline.vehicles:
        if any(
            attempt.qa and attempt.qa.recommendation == "pass" for attempt in baseline_row.attempts
        ):
            passed.add(baseline_row.vehicle_key)
        if (
            baseline_row.attempts
            and baseline_row.target_granularity == TargetGranularity.EXACT_MODIFICATION
        ):
            exact.add(baseline_row.vehicle_key)
        if (
            baseline_row.attempts
            and baseline_row.target_granularity == TargetGranularity.VEHICLE_FAMILY
        ):
            family.add(baseline_row.vehicle_key)
    for revision_row in revision.vehicles:
        if any(
            attempt.qa and attempt.qa.recommendation == "pass" for attempt in revision_row.attempts
        ):
            passed.add(revision_row.vehicle_key)
        if revision_row.attempts and revision_row.packet_v2:
            if revision_row.packet_v2.target_granularity == TargetGranularity.EXACT_MODIFICATION:
                exact.add(revision_row.vehicle_key)
            if revision_row.packet_v2.target_granularity == TargetGranularity.VEHICLE_FAMILY:
                family.add(revision_row.vehicle_key)
    return {
        "vehicle_count": total,
        "baseline_reference_coverage": revision.baseline_metrics["eligible_reference_coverage"],
        "r1_reference_coverage": len(accepted_keys) / total,
        "reference_coverage_gain": (
            len(accepted_keys) / total
            - float(revision.baseline_metrics["eligible_reference_coverage"] or 0)
        ),
        "generation_coverage": len(combined_generated) / total,
        "final_qa_pass_coverage": len(passed) / total,
        "exact_illustration_coverage": len(exact) / total,
        "family_fallback_coverage": len(family) / total,
        "new_generation_attempts": sum(len(row.attempts) for row in revision.vehicles),
        "batch_consistency_score": (
            revision.batch_consistency.total_score if revision.batch_consistency else None
        ),
    }


class DeepReferenceClient:
    """Bounded Commons/Openverse discovery with primary Commons re-verification."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _get_json(self, url: str, params: Mapping[str, str]) -> dict[str, object]:
        validate_remote_url(url, purpose="api")
        own = self._client is None
        client = self._client or httpx.AsyncClient(
            headers={"User-Agent": R1_USER_AGENT, "Accept": "application/json"},
            timeout=httpx.Timeout(25.0, connect=8.0, read=25.0, write=8.0, pool=8.0),
            follow_redirects=False,
        )
        try:
            for retry in range(5):
                await asyncio.sleep(0.4)
                response = await client.get(url, params=params)
                if response.status_code in {429, 502, 503, 504} and retry < 4:
                    await response.aread()
                    retry_after = response.headers.get("retry-after")
                    delay = (
                        min(60, int(retry_after))
                        if retry_after and retry_after.isdigit()
                        else min(30, 5 * (retry + 1))
                    )
                    await asyncio.sleep(delay)
                    continue
                response.raise_for_status()
                media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                if media_type != "application/json" or len(response.content) > 8 * 1024 * 1024:
                    raise ValueError("unexpected source response")
                value = response.json()
                if not isinstance(value, dict):
                    raise ValueError("unexpected source payload")
                return value
            raise ValueError("source retry limit reached")
        finally:
            if own:
                await client.aclose()

    async def _get_html(self, url: str) -> str:
        validate_remote_url(url, purpose="reference_page")
        own = self._client is None
        client = self._client or httpx.AsyncClient(
            headers={"User-Agent": R1_USER_AGENT, "Accept": "text/html"},
            timeout=httpx.Timeout(25.0, connect=8.0, read=25.0, write=8.0, pool=8.0),
            follow_redirects=False,
        )
        try:
            for retry in range(4):
                await asyncio.sleep(0.4)
                response = await client.get(url, headers={"Accept": "text/html"})
                if response.status_code in {429, 502, 503, 504} and retry < 3:
                    await response.aread()
                    await asyncio.sleep(min(30, 5 * (retry + 1)))
                    continue
                response.raise_for_status()
                media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                if media_type != "text/html" or len(response.content) > 8 * 1024 * 1024:
                    raise ValueError("unexpected primary source page")
                return response.text
            raise ValueError("primary source retry limit reached")
        finally:
            if own:
                await client.aclose()

    @staticmethod
    def _commons_image_params() -> dict[str, str]:
        return {
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "url|size|mime|mediatype|sha1|extmetadata",
            "iiurlwidth": "1600",
            "iiextmetadatafilter": "LicenseShortName|License|LicenseUrl|Artist|Credit|Copyrighted|ImageDescription|ObjectName",
            "iiextmetadatalanguage": "en",
        }

    async def commons_category_deep(self, vehicle: VehicleSpec) -> list[ReferenceCandidate]:
        if not vehicle.commons_category:
            return []
        rows: list[ReferenceCandidate] = []
        continuation: str | None = None
        for _page in range(MAX_SOURCE_PAGES):
            params = {
                **self._commons_image_params(),
                "generator": "categorymembers",
                "gcmtitle": f"Category:{vehicle.commons_category}",
                "gcmnamespace": "6",
                "gcmtype": "file",
                "gcmlimit": "50",
            }
            if continuation:
                params["gcmcontinue"] = continuation
            payload = await self._get_json("https://commons.wikimedia.org/w/api.php", params)
            rows.extend(
                parse_commons_candidates(payload, qid=vehicle.qid, retrieved_at=datetime.now(UTC))
            )
            value = payload.get("continue")
            continuation = value.get("gcmcontinue") if isinstance(value, Mapping) else None
            if not isinstance(continuation, str):
                break
        return rows

    async def commons_html_deep(self, vehicle: VehicleSpec) -> list[ReferenceCandidate]:
        licence_templates = (
            "Cc-by-4.0",
            "Cc-by-3.0",
            "Cc-by-2.5",
            "Cc-by-2.0",
            "Cc-zero",
            "PD-self",
        )
        # Prefer descriptive aliases. A short model code can otherwise fill the
        # result page with adjacent body styles before a discriminating alias
        # such as "Lada Samara 5-door" is exercised.
        identity_queries = commons_html_identity_queries(vehicle)
        page_links: dict[str, None] = {}
        for identity in dict.fromkeys(identity_queries):
            for template in licence_templates:
                query = f'"{identity}" hastemplate:"{template}"'
                url = "https://commons.wikimedia.org/w/index.php?" + urlencode(
                    {
                        "title": "Special:Search",
                        "search": query,
                        "ns6": "1",
                        "limit": "50",
                    }
                )
                page = await self._get_html(url)
                for link in parse_commons_search_links(page):
                    page_links.setdefault(link, None)
                if len(page_links) >= 24:
                    break
            if len(page_links) >= 24:
                break
        candidates: list[ReferenceCandidate] = []
        rejected_title_terms = (
            "scale model",
            "diecast",
            "toy",
            "drawing",
            "interior",
            "engine",
            "wreck",
        )
        for page_url in list(page_links)[:24]:
            title = normalize_identity(unquote(urlsplit(page_url).path.rsplit("/", 1)[-1]))
            if any(term in title for term in rejected_title_terms):
                continue
            try:
                page = await self._get_html(page_url)
            except ValueError, httpx.HTTPError:
                continue
            candidate = parse_commons_file_page(
                page_url, page, qid=vehicle.qid, retrieved_at=datetime.now(UTC)
            )
            if candidate is not None and candidate.licence.eligible:
                candidates.append(candidate)
            if len(candidates) >= MAX_DEEP_CANDIDATES * 2:
                break
        return candidates

    async def commons_search_deep(self, vehicle: VehicleSpec) -> list[ReferenceCandidate]:
        aliases = search_aliases(vehicle)[:MAX_QUERY_ALIASES]
        queries = [aliases[index : index + 4] for index in range(0, len(aliases), 4)]
        if vehicle.qid:
            queries.append([f"haswbstatement:P180={vehicle.qid}"])
        rows: list[ReferenceCandidate] = []
        for query_group in queries:
            continuation: str | None = None
            for _page in range(MAX_SOURCE_PAGES):
                if len(query_group) == 1 and query_group[0].startswith("haswbstatement:"):
                    search = query_group[0]
                else:
                    aliases_query = " OR ".join(f'"{query}"' for query in query_group)
                    search = f"({aliases_query}) filetype:bitmap"
                params = {
                    **self._commons_image_params(),
                    "generator": "search",
                    "gsrsearch": search,
                    "gsrnamespace": "6",
                    "gsrlimit": "40",
                }
                if continuation:
                    params["gsroffset"] = continuation
                payload = await self._get_json("https://commons.wikimedia.org/w/api.php", params)
                rows.extend(
                    parse_commons_candidates(
                        payload, qid=vehicle.qid, retrieved_at=datetime.now(UTC)
                    )
                )
                value = payload.get("continue")
                continuation = value.get("gsroffset") if isinstance(value, Mapping) else None
                if not isinstance(continuation, int | str):
                    break
                continuation = str(continuation)
        return rows

    async def openverse_pageids(self, vehicle: VehicleSpec) -> tuple[list[str], int, int]:
        aliases = search_aliases(vehicle)[:MAX_QUERY_ALIASES]
        pageids: set[str] = set()
        total_results = 0
        unverifiable = 0
        for alias in aliases:
            for page in range(1, MAX_SOURCE_PAGES + 1):
                payload = await self._get_json(
                    "https://api.openverse.org/v1/images/",
                    {
                        "q": alias,
                        "license": "cc0,pdm,by",
                        "page_size": "50",
                        "page": str(page),
                    },
                )
                results = payload.get("results")
                if not isinstance(results, Sequence) or not results:
                    break
                parsed_ids, parsed_total, parsed_unverifiable = parse_openverse_pageids(payload)
                pageids.update(parsed_ids)
                total_results += parsed_total
                unverifiable += parsed_unverifiable
        return sorted(pageids, key=int), total_results, unverifiable

    async def openverse_candidates_deep(
        self, vehicle: VehicleSpec
    ) -> tuple[list[ReferenceCandidate], int, int]:
        aliases = search_aliases(vehicle)[:MAX_QUERY_ALIASES]
        rows: list[ReferenceCandidate] = []
        total_results = 0
        unverifiable = 0
        for alias in aliases:
            for page in range(1, MAX_SOURCE_PAGES + 1):
                payload = await self._get_json(
                    "https://api.openverse.org/v1/images/",
                    {
                        "q": alias,
                        "license": "cc0,pdm,by",
                        "source": "wikimedia",
                        "page_size": "50",
                        "page": str(page),
                    },
                )
                parsed, count, rejected = parse_openverse_candidates(
                    payload, qid=vehicle.qid, retrieved_at=datetime.now(UTC)
                )
                rows.extend(parsed)
                total_results += count
                unverifiable += rejected
                results = payload.get("results")
                if not isinstance(results, Sequence) or not results:
                    break
        merged, _provenance = merge_discoveries([("openverse", rows)])
        return merged, total_results, unverifiable

    async def verify_openverse_primary(
        self, vehicle: VehicleSpec, candidates: Sequence[ReferenceCandidate]
    ) -> list[ReferenceCandidate]:
        verified: list[ReferenceCandidate] = []
        shortlist = shortlist_candidates(vehicle, candidates, limit=MAX_DEEP_CANDIDATES * 2)
        for candidate in shortlist:
            try:
                page = await self._get_html(candidate.source_page_url)
                primary = verify_commons_primary_page(candidate, page)
            except ValueError, httpx.HTTPError:
                continue
            if primary.licence.eligible and primary.exclusion_reason is None:
                verified.append(primary)
        return verified

    async def commons_by_pageids(
        self, vehicle: VehicleSpec, pageids: Sequence[str]
    ) -> list[ReferenceCandidate]:
        rows: list[ReferenceCandidate] = []
        for start in range(0, len(pageids), 50):
            payload = await self._get_json(
                "https://commons.wikimedia.org/w/api.php",
                {
                    **self._commons_image_params(),
                    "pageids": "|".join(pageids[start : start + 50]),
                },
            )
            rows.extend(
                parse_commons_candidates(payload, qid=vehicle.qid, retrieved_at=datetime.now(UTC))
            )
        return rows

    async def discover(
        self,
        vehicle: VehicleSpec,
        *,
        direct_commons: bool = True,
        commons_html: bool = True,
        openverse: bool = True,
    ) -> DeepDiscoveryResult:
        warnings: list[str] = []
        category: list[ReferenceCandidate] = []
        search: list[ReferenceCandidate] = []
        html_candidates: list[ReferenceCandidate] = []
        if direct_commons:
            try:
                category = await self.commons_category_deep(vehicle)
            except (ValueError, httpx.HTTPError) as exc:
                warnings.append(f"Commons category discovery unavailable: {type(exc).__name__}")
            try:
                search = await self.commons_search_deep(vehicle)
            except (ValueError, httpx.HTTPError) as exc:
                warnings.append(f"Commons search discovery unavailable: {type(exc).__name__}")
        if commons_html:
            try:
                html_candidates = await self.commons_html_deep(vehicle)
            except (ValueError, httpx.HTTPError) as exc:
                warnings.append(f"Commons HTML discovery unavailable: {type(exc).__name__}")
        if openverse:
            try:
                openverse_raw, openverse_count, unverifiable = await self.openverse_candidates_deep(
                    vehicle
                )
                openverse_candidates = await self.verify_openverse_primary(vehicle, openverse_raw)
            except (ValueError, httpx.HTTPError) as exc:
                warnings.append(f"Openverse discovery unavailable: {type(exc).__name__}")
                openverse_raw = []
                openverse_candidates = []
                openverse_count = 0
                unverifiable = 0
        else:
            openverse_raw = []
            openverse_candidates = []
            openverse_count = 0
            unverifiable = 0
        merged, provenance = merge_discoveries(
            [
                ("commons_category", category),
                ("commons_search", search),
                ("commons_search", html_candidates),
                ("openverse", openverse_candidates),
            ]
        )
        return DeepDiscoveryResult(
            candidates=merged,
            discovered_via=provenance,
            counts=DiscoveryCounts(
                commons_category_candidates=len(category),
                commons_search_candidates=len(search),
                commons_html_candidates=len(html_candidates),
                openverse_results=openverse_count,
                openverse_wikimedia_results=len(openverse_raw),
                openverse_unverifiable_results=unverifiable,
                primary_verified_candidates=len(merged),
            ),
            warnings=warnings,
        )


def render_contact_sheet(vehicle: R1VehicleResult, artifacts: Path, destination: Path) -> None:
    tile_width, tile_height = 420, 330
    columns = 2
    rows = max(1, (len(vehicle.reference_candidates) + columns - 1) // columns)
    sheet = Image.new("RGB", (columns * tile_width, rows * tile_height), "#f3ead8")
    draw = ImageDraw.Draw(sheet)
    for index, reference in enumerate(vehicle.reference_candidates):
        path = artifacts / reference.local_path
        with Image.open(path) as source:
            source.load()
            preview = ImageOps.contain(source.convert("RGB"), (tile_width - 20, tile_height - 58))
        x = (index % columns) * tile_width
        y = (index // columns) * tile_height
        sheet.paste(preview, (x + (tile_width - preview.width) // 2, y + 8))
        checksum = reference.candidate.checksum or "missing"
        label = f"{index + 1}. {checksum[:10]}  {reference.candidate.title[:48]}"
        draw.rectangle((x, y + tile_height - 42, x + tile_width, y + tile_height), fill="#17211d")
        draw.text((x + 8, y + tile_height - 32), label, fill="#f3ead8")
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, "JPEG", quality=88, optimize=True)


def _selected_attempt(
    attempts: Sequence[AttemptRecord], selected: int | None
) -> AttemptRecord | None:
    return next((row for row in attempts if row.attempt == selected), None)


def render_r1_review_bundle(
    baseline: PocRun, revision: R1Run, artifacts: Path, destination: Path
) -> None:
    metrics = compute_r1_metrics(baseline, revision)
    baseline_by_key = {row.vehicle_key: row for row in baseline.vehicles}
    cards: list[str] = []
    for row in revision.vehicles:
        base = baseline_by_key[row.vehicle_key]
        new_attempt = _selected_attempt(row.attempts, row.selected_attempt)
        old_attempt = _selected_attempt(base.attempts, base.selected_attempt)
        attempt = new_attempt or old_attempt
        if new_attempt:
            candidate_path = quote(f"../{new_attempt.candidate_path}")
        elif old_attempt:
            candidate_path = quote(f"../../{old_attempt.candidate_path}")
        else:
            candidate_path = ""
        accepted = accepted_references(row)
        references = (
            "".join(
                f'<li><a href="{html.escape(value.candidate.source_page_url)}">{html.escape(value.candidate.title)}</a> — {html.escape(value.candidate.licence.name)} — visual {value.visual_assessment.total_score if value.visual_assessment else "pending"}</li>'
                for value in accepted
            )
            or "<li>No R1 generation-ready reference</li>"
        )
        qa: QaResult | None = attempt.qa if attempt else None
        cards.append(
            "<article class=card>"
            f"<h2>{html.escape(base.requested_name)}</h2>"
            f"<p>references: {len(accepted)} · candidates: {len(row.reference_candidates)} · attempts: {len(base.attempts) + len(row.attempts)}</p>"
            + (
                f'<img src="{candidate_path}" alt="Experimental candidate for {html.escape(base.requested_name)}">'
                if candidate_path
                else "<div class=missing>No generated candidate</div>"
            )
            + f"<p>QA: {qa.total_score if qa else 'pending'} · source: {'R1' if new_attempt else 'baseline' if old_attempt else 'none'}</p>"
            f"<details><summary>Accepted references</summary><ul>{references}</ul></details>"
            "</article>"
        )
    metric_rows = "".join(
        f"<tr><th>{html.escape(key)}</th><td>{html.escape(str(value))}</td></tr>"
        for key, value in metrics.items()
    )
    batch = revision.batch_consistency
    batch_text = (
        f"{batch.total_score} · {batch.recommendation} · outliers: {', '.join(batch.outlier_vehicle_keys) or 'none'}"
        if batch
        else "pending"
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>P3.6A-R1 Catalogue Illustration Review</title><style>
body{{margin:0;background:#13201b;color:#efe7d5;font:15px system-ui}}header{{padding:24px;background:#09110e}}
main{{padding:24px}}table{{border-collapse:collapse;margin-bottom:24px}}th,td{{padding:6px 10px;border:1px solid #877044;text-align:left}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:18px}}.card{{background:#f3ead8;color:#17211d;border-radius:10px;padding:16px;box-shadow:0 6px 22px #0007}}
.card img{{width:100%;aspect-ratio:3/2;object-fit:contain;background:#f3ead8;border-radius:6px}}.missing{{aspect-ratio:3/2;display:grid;place-items:center;background:#d8cfbd;color:#5d5649}}a{{color:#725519}}
</style></head><body><header><h1>P3.6A-R1 Reference Coverage &amp; Visual Consistency</h1><p>Experimental evidence only. Nothing here is approved or published Catalogue media.</p><p>Batch consistency: {html.escape(batch_text)}</p></header>
<main><table>{metric_rows}</table><section class="grid">{"".join(cards)}</section></main></body></html>"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(document, encoding="utf-8")


def discovery_totals(run: R1Run) -> dict[str, int]:
    totals: Counter[str] = Counter()
    for row in run.vehicles:
        for key, value in row.discovery_counts.model_dump().items():
            totals[key] += value
    return dict(sorted(totals.items()))
