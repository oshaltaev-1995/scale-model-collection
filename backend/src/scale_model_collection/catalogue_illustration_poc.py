"""Isolated P3.6A Catalogue illustration feasibility tooling.

This module deliberately has no database dependency. It resolves a reviewed manifest, discovers
rights-eligible Wikimedia Commons references, prepares versioned generation packets, evaluates
local candidates, and renders an ignored human-review bundle.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from io import BytesIO
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlsplit, urlunsplit

import httpx
from PIL import Image, ImageChops, ImageStat, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from scale_model_collection.catalogue_illustration_visual_standard import (
    ManualVisualStandardAssessment,
    inspect_visual_standard_raster,
)

ILLUSTRATION_TEMPLATE_VERSION = "COLLECTOR_CATALOGUE_ILLUSTRATION_V1"
POC_STATE_VERSION = "p3.6a-state-1"
MAX_REFERENCE_BYTES = 20 * 1024 * 1024
MAX_REFERENCE_PIXELS = 50_000_000
MAX_REFERENCE_DIMENSION = 12_000
MIN_REFERENCE_DIMENSION = 800
MAX_CORRECTION_RETRIES = 2
USER_AGENT = "ScaleModelCollection-P3.6A/1.0 (github.com/oshaltaev-1995)"

API_HOSTS = frozenset({"www.wikidata.org", "commons.wikimedia.org", "api.openverse.org"})
IMAGE_HOSTS = frozenset({"upload.wikimedia.org", "thumb.wikimedia.org"})
REFERENCE_PAGE_HOSTS = frozenset({"commons.wikimedia.org"})
ALLOWED_IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
REJECTED_TITLE_TERMS = frozenset(
    {
        "scale model",
        "diecast",
        "toy",
        "miniature",
        "drawing",
        "blueprint",
        "cutaway",
        "interior",
        "engine",
        "wreck",
        "damaged",
        "custom",
        "modified",
        "restomod",
        "tuned",
    }
)


class ResolutionConfidence(StrEnum):
    EXACT = "exact"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNRESOLVED = "unresolved"


class TargetGranularity(StrEnum):
    EXACT_MODIFICATION = "exact_modification"
    BASE_VEHICLE = "base_vehicle"
    VEHICLE_FAMILY = "vehicle_family"
    VEHICLE_TYPE = "vehicle_type"
    GENERIC_FALLBACK = "generic_fallback"


class PocState(StrEnum):
    UNRESOLVED = "unresolved"
    RESOLVED = "resolved"
    REFERENCE_SEARCHING = "reference_searching"
    REFERENCES_FOUND = "references_found"
    NO_ELIGIBLE_REFERENCE = "no_eligible_reference"
    LOW_CONFIDENCE = "low_confidence"
    GENERATION_READY = "generation_ready"
    GENERATING = "generating"
    GENERATED = "generated"
    QA_FAILED = "qa_failed"
    RETRYING = "retrying"
    NEEDS_HUMAN_REVIEW = "needs_human_review"
    APPROVED_FOR_FUTURE_INTEGRATION = "approved_for_future_integration"
    REJECTED = "rejected"


class VehicleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,79}$")
    requested_name: str = Field(min_length=1, max_length=160)
    canonical_name: str = Field(min_length=1, max_length=160)
    manufacturer: str = Field(min_length=1, max_length=120)
    model: str = Field(min_length=1, max_length=80)
    modification: str | None = Field(default=None, max_length=160)
    family: str | None = Field(default=None, max_length=160)
    production_years: str | None = Field(default=None, max_length=80)
    body_type: str = Field(min_length=1, max_length=120)
    aliases: list[str] = Field(min_length=1, max_length=30)
    qid: str | None = Field(default=None, pattern=r"^Q[1-9][0-9]*$")
    commons_category: str | None = Field(default=None, min_length=1, max_length=200)
    resolution_confidence: ResolutionConfidence
    ambiguity_notes: str | None = Field(default=None, max_length=500)

    @field_validator("aliases")
    @classmethod
    def aliases_are_unique(cls, value: list[str]) -> list[str]:
        if len({normalize_identity(item) for item in value}) != len(value):
            raise ValueError("aliases must be unique after normalization")
        return value


class PocManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest_version: Literal["p3.6a-vehicles-1"]
    generation_template: Literal["COLLECTOR_CATALOGUE_ILLUSTRATION_V1"]
    vehicles: list[VehicleSpec]

    @model_validator(mode="after")
    def selected_set_is_exact(self) -> PocManifest:
        if len(self.vehicles) != 30:
            raise ValueError("P3.6A manifest must contain exactly 30 vehicles")
        keys = [vehicle.key for vehicle in self.vehicles]
        if len(set(keys)) != len(keys):
            raise ValueError("vehicle keys must be unique")
        names = {vehicle.requested_name for vehicle in self.vehicles}
        if "Москвич-2140" not in names:
            raise ValueError("selected Москвич-2140 is missing")
        if names & {"Москвич Пикап", "Москвич-2335"}:
            raise ValueError("unselected pickup entered the manifest")
        return self


class LicenceMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str
    name: str
    url: str | None = None
    author: str | None = None
    attribution_text: str | None = None
    copyright_status: str | None = None
    eligible: bool
    exclusion_reason: str | None = None


class ReferenceCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_system: Literal["wikimedia_commons", "openverse"]
    source_page_url: str
    original_file_url: str
    retrieval_url: str | None = None
    canonical_entity_qid: str | None = None
    title: str
    description: str | None = None
    creator: str | None = None
    licence: LicenceMetadata
    retrieved_at: datetime
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    mime_type: str
    checksum: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    raw_metadata: dict[str, object]
    matching_confidence: ResolutionConfidence
    rank_score: int = 0
    exclusion_reason: str | None = None


class ResolvedIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requested_name: str
    canonical_name: str
    manufacturer: str
    model: str
    modification: str | None = None
    family: str | None = None
    production_years: str | None = None
    body_type: str
    aliases: list[str]
    qid: str | None = None
    source_urls: list[str]
    confidence: ResolutionConfidence
    ambiguity_notes: str | None = None


class GenerationPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_version: Literal["p3.6a-generation-packet-1"]
    vehicle_key: str
    canonical_vehicle_name: str
    aliases: list[str]
    manufacturer: str
    production_years: str | None = None
    body_type: str
    target_modification: str | None = None
    target_granularity: TargetGranularity
    critical_visual_characteristics: list[str]
    known_ambiguity: str | None = None
    selected_references: list[ReferenceCandidate]
    licence_summary: list[str]
    generation_template_version: Literal["COLLECTOR_CATALOGUE_ILLUSTRATION_V1"]
    generation_provider: str
    generation_model: str
    output_specification: dict[str, str]
    prompt: str


class QaCategoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    score: int = Field(ge=0, le=100)
    result: Literal["pass", "fail", "review"]
    detail: str


class SemanticQaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_vehicle_identity: int = Field(ge=0, le=100)
    body_type: int = Field(ge=0, le=100)
    door_count: int = Field(ge=0, le=100)
    body_proportions: int = Field(ge=0, le=100)
    wheelbase_impression: int = Field(ge=0, le=100)
    window_geometry: int = Field(ge=0, le=100)
    roofline: int = Field(ge=0, le=100)
    bonnet_and_boot: int = Field(ge=0, le=100)
    grille: int = Field(ge=0, le=100)
    headlights: int = Field(ge=0, le=100)
    taillights: int = Field(ge=0, le=100)
    wheels_and_hubcaps: int = Field(ge=0, le=100)
    obvious_artifacts: int = Field(ge=0, le=100)
    registration_plates: int = Field(ge=0, le=100)
    random_text: int = Field(ge=0, le=100)
    watermarks: int = Field(ge=0, le=100)
    problems: list[str] = Field(default_factory=list, max_length=30)
    confidence: ResolutionConfidence
    visual_standard: ManualVisualStandardAssessment | None = None


class QaResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qa_version: Literal["p3.6a-qa-1"]
    vehicle_key: str
    candidate_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    total_score: int = Field(ge=0, le=100)
    categories: list[QaCategoryResult]
    detected_problems: list[str]
    confidence: ResolutionConfidence
    recommendation: Literal["pass", "fail", "review"]


class AttemptRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempt: int = Field(ge=1, le=MAX_CORRECTION_RETRIES + 1)
    provider: str
    model: str
    template_version: str
    candidate_path: str
    correction_instructions: list[str] = Field(default_factory=list)
    qa: QaResult | None = None


class VehicleRunResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_key: str
    requested_name: str
    state: PocState
    identity: ResolvedIdentity
    references: list[ReferenceCandidate] = Field(default_factory=list)
    packet: GenerationPacket | None = None
    attempts: list[AttemptRecord] = Field(default_factory=list)
    selected_attempt: int | None = None
    target_granularity: TargetGranularity | None = None
    warnings: list[str] = Field(default_factory=list)
    suggested_action: Literal[
        "approve_for_later_integration",
        "reject",
        "regenerate",
        "identity_review_required",
        "licence_review_required",
        "use_family_fallback",
        "leave_missing",
    ] = "leave_missing"


class PocRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_version: Literal["p3.6a-state-1"]
    manifest_version: str
    created_at: datetime
    updated_at: datetime
    vehicles: list[VehicleRunResult]
    human_seconds_per_approved_asset: float | None = None


def normalize_identity(value: str) -> str:
    """Normalize identity without transliteration or lookalike merging."""

    return " ".join(unicodedata.normalize("NFKC", value).strip().split()).casefold()


def search_aliases(vehicle: VehicleSpec) -> list[str]:
    """Return deterministic, deduplicated reviewed and punctuation variants."""

    candidates = [vehicle.requested_name, vehicle.canonical_name, *vehicle.aliases]
    expanded: list[str] = []
    for candidate in candidates:
        expanded.extend([candidate, candidate.replace("-", " "), candidate.replace("–", "-")])
    unique: dict[str, str] = {}
    for candidate in expanded:
        clean = " ".join(candidate.split())
        unique.setdefault(normalize_identity(clean), clean)
    return list(unique.values())


def load_manifest(path: Path) -> PocManifest:
    return PocManifest.model_validate_json(path.read_text(encoding="utf-8"))


def validate_remote_url(url: str, *, purpose: Literal["api", "image", "reference_page"]) -> None:
    parsed = urlsplit(url)
    allowed = {
        "api": API_HOSTS,
        "image": IMAGE_HOSTS,
        "reference_page": REFERENCE_PAGE_HOSTS,
    }[purpose]
    if (
        parsed.scheme != "https"
        or parsed.hostname not in allowed
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
        or bool(parsed.fragment)
    ):
        raise ValueError(f"unapproved {purpose} URL")


def _plain(value: object) -> str | None:
    if not isinstance(value, Mapping):
        return None
    raw = value.get("value")
    if not isinstance(raw, str):
        return None
    clean = re.sub(r"<[^>]+>", " ", raw)
    clean = html.unescape(" ".join(clean.split()))
    return clean or None


def classify_licence(
    *,
    identifier: str | None,
    name: str | None,
    url: str | None,
    author: str | None,
    attribution_text: str | None,
    copyright_status: str | None,
) -> LicenceMetadata:
    raw = (identifier or name or "").strip()
    normalized = normalize_identity(raw).replace("_", " ")
    is_pd = normalized in {"pd", "public domain", "public domain mark"} or normalized.startswith(
        "public domain"
    )
    is_cc0 = normalized == "cc0" or normalized.startswith("cc0 ")
    is_cc_by = bool(re.fullmatch(r"cc by(?: [1-4](?:\.0)?)?", normalized))
    eligible = is_pd or is_cc0 or is_cc_by
    reason: str | None = None
    if not eligible:
        if any(token in normalized for token in ("by-sa", "by-nc", "by-nd")):
            reason = "licence_not_allowlisted"
        else:
            reason = "licence_unknown_or_ambiguous"
    elif is_cc_by and (not author or not url or not attribution_text):
        eligible = False
        reason = "cc_by_attribution_incomplete"
    canonical = "public-domain" if is_pd else "cc0" if is_cc0 else "cc-by" if is_cc_by else raw
    return LicenceMetadata(
        identifier=canonical,
        name=name or raw or "unknown",
        url=url,
        author=author,
        attribution_text=attribution_text,
        copyright_status=copyright_status,
        eligible=eligible,
        exclusion_reason=reason,
    )


def parse_commons_candidates(
    payload: Mapping[str, object], *, qid: str | None, retrieved_at: datetime
) -> list[ReferenceCandidate]:
    query = payload.get("query")
    if not isinstance(query, Mapping):
        return []
    pages = query.get("pages")
    if not isinstance(pages, Mapping):
        return []
    parsed: list[ReferenceCandidate] = []
    for page in pages.values():
        if not isinstance(page, Mapping):
            continue
        title = page.get("title")
        imageinfo = page.get("imageinfo")
        if not isinstance(title, str) or not isinstance(imageinfo, Sequence) or not imageinfo:
            continue
        info = imageinfo[0]
        if not isinstance(info, Mapping):
            continue
        ext = info.get("extmetadata")
        if not isinstance(ext, Mapping):
            ext = {}
        file_url = info.get("url")
        retrieval_url = info.get("thumburl")
        page_url = info.get("descriptionurl")
        width = info.get("width")
        height = info.get("height")
        mime = info.get("mime")
        if not (
            isinstance(file_url, str)
            and isinstance(page_url, str)
            and isinstance(width, int)
            and isinstance(height, int)
            and isinstance(mime, str)
        ):
            continue
        if width <= 0 or height <= 0:
            continue
        try:
            validate_remote_url(file_url, purpose="image")
            if isinstance(retrieval_url, str):
                validate_remote_url(retrieval_url, purpose="image")
            else:
                retrieval_url = None
            validate_remote_url(page_url, purpose="reference_page")
        except ValueError:
            continue
        licence = classify_licence(
            identifier=_plain(ext.get("LicenseShortName")),
            name=_plain(ext.get("License")) or _plain(ext.get("LicenseShortName")),
            url=_plain(ext.get("LicenseUrl")),
            author=_plain(ext.get("Artist")),
            attribution_text=_plain(ext.get("Credit")) or _plain(ext.get("Artist")),
            copyright_status=_plain(ext.get("Copyrighted")),
        )
        description = _plain(ext.get("ImageDescription")) or _plain(ext.get("ObjectName"))
        candidate = ReferenceCandidate(
            source_system="wikimedia_commons",
            source_page_url=page_url,
            original_file_url=file_url,
            retrieval_url=retrieval_url,
            canonical_entity_qid=qid,
            title=title.removeprefix("File:"),
            description=description,
            creator=licence.author,
            licence=licence,
            retrieved_at=retrieved_at,
            width=width,
            height=height,
            mime_type=mime,
            raw_metadata={
                "pageid": page.get("pageid"),
                "title": title,
                "imageinfo": {
                    "width": width,
                    "height": height,
                    "mime": mime,
                    "mediatype": info.get("mediatype"),
                    "sha1": info.get("sha1"),
                    "thumbnail_width": info.get("thumbwidth"),
                    "thumbnail_height": info.get("thumbheight"),
                    "extmetadata": {
                        key: _plain(ext.get(key))
                        for key in (
                            "LicenseShortName",
                            "License",
                            "LicenseUrl",
                            "Artist",
                            "Credit",
                            "Copyrighted",
                            "ImageDescription",
                        )
                    },
                },
            },
            matching_confidence=ResolutionConfidence.MEDIUM,
        )
        parsed.append(candidate)
    return parsed


def verify_openverse_candidate(candidate: ReferenceCandidate) -> ReferenceCandidate:
    """Fail closed unless Openverse points to an approved primary source page."""

    if candidate.source_system != "openverse":
        return candidate
    try:
        validate_remote_url(candidate.source_page_url, purpose="reference_page")
    except ValueError:
        return candidate.model_copy(
            update={
                "exclusion_reason": "openverse_primary_source_not_verified",
                "licence": candidate.licence.model_copy(
                    update={"eligible": False, "exclusion_reason": "primary_source_not_verified"}
                ),
            }
        )
    return candidate


def rank_reference(vehicle: VehicleSpec, candidate: ReferenceCandidate) -> ReferenceCandidate:
    title = normalize_identity(candidate.title)
    description = normalize_identity(candidate.description or "")
    text = f"{title} {description}"
    exclusion = candidate.exclusion_reason or candidate.licence.exclusion_reason
    if candidate.mime_type not in ALLOWED_IMAGE_TYPES:
        exclusion = "unsupported_mime_type"
    elif min(candidate.width, candidate.height) < MIN_REFERENCE_DIMENSION:
        exclusion = "image_too_small"
    elif any(term in text for term in REJECTED_TITLE_TERMS):
        exclusion = "reference_subject_rejected"
    score = 0
    model_tokens = [normalize_identity(vehicle.model), normalize_identity(vehicle.canonical_name)]
    score += 35 if any(token and token in text for token in model_tokens) else 0
    score += 15 if normalize_identity(vehicle.manufacturer) in text else 0
    score += 10 if vehicle.body_type.split()[0] in text else 0
    score += min(20, int(math.log2(max(1, candidate.width * candidate.height / 1_000_000)) * 5))
    score += {"public-domain": 20, "cc0": 18, "cc-by": 10}.get(candidate.licence.identifier, 0)
    if not candidate.licence.eligible:
        score -= 100
    confidence = (
        ResolutionConfidence.HIGH
        if score >= 55
        else ResolutionConfidence.MEDIUM
        if score >= 30
        else ResolutionConfidence.LOW
    )
    return candidate.model_copy(
        update={
            "rank_score": score,
            "matching_confidence": confidence,
            "exclusion_reason": exclusion,
        }
    )


def select_references(
    vehicle: VehicleSpec, candidates: Sequence[ReferenceCandidate], *, limit: int = 3
) -> list[ReferenceCandidate]:
    ranked = [
        rank_reference(vehicle, verify_openverse_candidate(candidate)) for candidate in candidates
    ]
    eligible = [
        candidate
        for candidate in ranked
        if candidate.licence.eligible and candidate.exclusion_reason is None
    ]
    return sorted(
        eligible,
        key=lambda candidate: (-candidate.rank_score, candidate.title, candidate.source_page_url),
    )[:limit]


def resolve_from_manifest(vehicle: VehicleSpec) -> ResolvedIdentity:
    sources = [f"https://www.wikidata.org/wiki/{vehicle.qid}"] if vehicle.qid else []
    return ResolvedIdentity(
        requested_name=vehicle.requested_name,
        canonical_name=vehicle.canonical_name,
        manufacturer=vehicle.manufacturer,
        model=vehicle.model,
        modification=vehicle.modification,
        family=vehicle.family,
        production_years=vehicle.production_years,
        body_type=vehicle.body_type,
        aliases=search_aliases(vehicle),
        qid=vehicle.qid,
        source_urls=sources,
        confidence=vehicle.resolution_confidence,
        ambiguity_notes=vehicle.ambiguity_notes,
    )


def target_granularity(
    vehicle: VehicleSpec, references: Sequence[ReferenceCandidate]
) -> TargetGranularity:
    if vehicle.resolution_confidence == ResolutionConfidence.EXACT and references:
        return TargetGranularity.EXACT_MODIFICATION
    if vehicle.resolution_confidence == ResolutionConfidence.HIGH and references:
        return (
            TargetGranularity.BASE_VEHICLE
            if not vehicle.family
            else TargetGranularity.VEHICLE_FAMILY
        )
    if references:
        return TargetGranularity.VEHICLE_TYPE
    return TargetGranularity.GENERIC_FALLBACK


def build_generation_packet(
    vehicle: VehicleSpec,
    references: Sequence[ReferenceCandidate],
    *,
    provider: str,
    model: str,
) -> GenerationPacket:
    if vehicle.resolution_confidence in {ResolutionConfidence.LOW, ResolutionConfidence.UNRESOLVED}:
        raise ValueError("low-confidence identity is not generation-ready")
    if not references:
        raise ValueError("eligible references are required")
    granularity = target_granularity(vehicle, references)
    critical = [
        vehicle.body_type,
        "correct door count for the documented body",
        "correct wheelbase impression and body proportions",
        "correct roofline and window geometry",
        "correct grille and headlight arrangement",
        "period-appropriate wheels and hubcaps",
        "complete vehicle with no crop through bodywork",
    ]
    prompt = "\n".join(
        [
            "Use case: product-mockup",
            "Asset type: proprietary Collector Catalogue vehicle illustration POC",
            f"Primary request: create a recognizable illustration of {vehicle.canonical_name}",
            "Scene/backdrop: genuinely transparent or uniform museum-ivory background; no scenery",
            f"Subject: {vehicle.canonical_name}, {vehicle.body_type}, {vehicle.production_years or 'period-correct'}",
            "Style/medium: detailed vector-like museum catalogue illustration; restrained premium finish",
            "Composition/framing: front three-quarter view, complete vehicle visible, consistent scale and crop",
            "Lighting/mood: soft archival studio light, museum warmth and precise geometry",
            "Color palette: historically plausible vehicle colour; graphite, warm ivory and subtle brass only as neutral presentation accents",
            "Constraints: use references for vehicle identity and geometry; preserve exact body style and door count; no registration plate text",
            "Avoid: scenery, people, packaging, stands, ecommerce styling, toy styling, random text, watermarks, invented badges or lettering",
            f"Critical visual characteristics: {'; '.join(critical)}",
            f"Identity granularity: {granularity.value}",
            f"Known ambiguity: {vehicle.ambiguity_notes or 'none recorded'}",
        ]
    )
    licence_summary = [
        f"{reference.licence.name}: {reference.source_page_url}" for reference in references
    ]
    return GenerationPacket(
        packet_version="p3.6a-generation-packet-1",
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
        selected_references=list(references),
        licence_summary=licence_summary,
        generation_template_version=ILLUSTRATION_TEMPLATE_VERSION,
        generation_provider=provider,
        generation_model=model,
        output_specification={
            "master": "high-quality PNG",
            "derivative": "WebP, 960 px maximum edge",
            "background": "transparent preferred; uniform museum ivory accepted",
        },
        prompt=prompt,
    )


def _technical_qa(path: Path) -> tuple[list[QaCategoryResult], list[str], str]:
    data = path.read_bytes()
    checksum = hashlib.sha256(data).hexdigest()
    problems: list[str] = []
    categories: list[QaCategoryResult] = []
    try:
        with Image.open(BytesIO(data)) as opened:
            opened.load()
            image = opened.convert("RGBA")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("candidate is not a supported decodable image") from exc
    width, height = image.size
    resolution_score = 100 if min(width, height) >= 768 else max(0, int(min(width, height) / 7.68))
    categories.append(
        QaCategoryResult(
            category="resolution",
            score=resolution_score,
            result="pass" if resolution_score >= 80 else "fail",
            detail=f"{width}×{height}",
        )
    )
    if resolution_score < 80:
        problems.append("candidate resolution is below the POC review target")
    alpha = image.getchannel("A")
    alpha_extrema = alpha.getextrema()
    alpha_minimum = alpha_extrema[0]
    transparent = isinstance(alpha_minimum, int | float) and alpha_minimum < 255
    rgb = image.convert("RGB")
    corners = [
        rgb.getpixel((0, 0)),
        rgb.getpixel((width - 1, 0)),
        rgb.getpixel((0, height - 1)),
        rgb.getpixel((width - 1, height - 1)),
    ]
    spread = max(max(channel) - min(channel) for channel in zip(*corners, strict=True))
    step_x = max(1, width // 128)
    step_y = max(1, height // 128)
    border = [
        *(rgb.getpixel((x, 0)) for x in range(0, width, step_x)),
        *(rgb.getpixel((x, height - 1)) for x in range(0, width, step_x)),
        *(rgb.getpixel((0, y)) for y in range(0, height, step_y)),
        *(rgb.getpixel((width - 1, y)) for y in range(0, height, step_y)),
    ]
    border_image = Image.new("RGB", (len(border), 1))
    border_image.putdata(border)
    border_variance = sum(ImageStat.Stat(border_image).var) / 3
    neutral = spread <= 25 and border_variance <= 12
    background_score = 100 if transparent else 90 if neutral else 40
    categories.append(
        QaCategoryResult(
            category="background",
            score=background_score,
            result="pass" if background_score >= 80 else "fail",
            detail=(
                "alpha present"
                if transparent
                else f"corner colour spread {spread}; border variance {border_variance:.1f}"
            ),
        )
    )
    if background_score < 80:
        problems.append("background is neither transparent nor uniformly neutral")
    if transparent:
        bbox = alpha.getbbox()
    else:
        background = Image.new("RGB", rgb.size, corners[0])
        difference = ImageChops.difference(rgb, background).convert("L")
        difference = difference.point(lambda value: 255 if value > 20 else 0)
        bbox = difference.getbbox()
    if bbox is None:
        crop_score = 0
        crop_detail = "no foreground detected"
    else:
        left, top, right, bottom = bbox
        margins = (left / width, top / height, (width - right) / width, (height - bottom) / height)
        minimum_margin = min(margins)
        crop_score = 100 if minimum_margin >= 0.02 else 55
        crop_detail = "margins=" + ",".join(f"{margin:.3f}" for margin in margins)
    categories.append(
        QaCategoryResult(
            category="crop",
            score=crop_score,
            result="pass" if crop_score >= 80 else "review" if crop_score >= 50 else "fail",
            detail=crop_detail,
        )
    )
    if crop_score < 80:
        problems.append("foreground may touch or exceed the intended crop")
    brightness = ImageStat.Stat(rgb.resize((64, 64))).mean
    style_score = 85 if 25 < sum(brightness) / 3 < 245 else 55
    categories.append(
        QaCategoryResult(
            category="style_template",
            score=style_score,
            result="pass" if style_score >= 80 else "review",
            detail="bounded luminance and catalogue output format",
        )
    )
    return categories, problems, checksum


def _visual_standard_categories(
    candidate_path: Path,
    manual: ManualVisualStandardAssessment | None,
) -> tuple[list[QaCategoryResult], list[str]]:
    raster = inspect_visual_standard_raster(candidate_path)
    categories = [
        QaCategoryResult(
            category="canonical_canvas",
            score=100 if raster.exact_canvas else 0,
            result="pass" if raster.exact_canvas else "fail",
            detail=f"{raster.width}×{raster.height}; exact 1536×1024 required",
        ),
        QaCategoryResult(
            category="canonical_background",
            score=100 if raster.background_compliant else 0,
            result="pass" if raster.background_compliant else "fail",
            detail=(
                f"border mean delta {raster.border_mean_delta:.2f}; "
                f"p95 {raster.border_p95_delta}; corner spread {raster.corner_patch_spread:.2f}"
            ),
        ),
        QaCategoryResult(
            category="canonical_subject_scale",
            score={"pass": 100, "review": 70, "fail": 0}[raster.passenger_car_target],
            result=raster.passenger_car_target,
            detail=(
                f"width ratio {raster.subject_width_ratio}; "
                f"height ratio {raster.subject_height_ratio}; passenger-car band is advisory"
            ),
        ),
        QaCategoryResult(
            category="canonical_clipping",
            score={"pass": 100, "review": 65, "fail": 0}[raster.clipping],
            result=raster.clipping,
            detail=f"margins {raster.margins}",
        ),
    ]
    problems = list(raster.problems)
    if manual is None:
        categories.append(
            QaCategoryResult(
                category="canonical_visual_review",
                score=50,
                result="review",
                detail="orientation, camera, lighting and late-V2/R4 calibration not recorded",
            )
        )
        problems.append("canonical visual-standard review must be recorded")
        return categories, problems

    manual_flags = (
        manual.camera_at_headlamp_height,
        manual.complete_vehicle_visible,
        manual.balanced_framing,
        manual.restrained_catalogue_lighting,
        manual.uniform_studio_background,
        manual.calibrated_against_late_v2_r4,
    )
    if manual.orientation == "noncompliant" or not all(manual_flags):
        manual_result: Literal["pass", "fail", "review"] = "fail"
        manual_score = 0
        problems.append("manual canonical visual-standard assessment failed")
    elif manual.orientation == "uncertain":
        manual_result = "review"
        manual_score = 60
        problems.append("canonical orientation remains uncertain")
    else:
        manual_result = "pass"
        manual_score = 100
    problems.extend(manual.notes)
    categories.append(
        QaCategoryResult(
            category="canonical_visual_review",
            score=manual_score,
            result=manual_result,
            detail=(
                f"orientation={manual.orientation}; camera/framing/lighting/background/"
                "calibration explicitly assessed"
            ),
        )
    )
    return categories, problems


def evaluate_candidate(
    *,
    vehicle_key: str,
    candidate_path: Path,
    semantic: SemanticQaInput | None,
    enforce_visual_standard: bool = False,
) -> QaResult:
    categories, problems, checksum = _technical_qa(candidate_path)
    if enforce_visual_standard:
        standard_categories, standard_problems = _visual_standard_categories(
            candidate_path,
            semantic.visual_standard if semantic is not None else None,
        )
        categories.extend(standard_categories)
        problems.extend(standard_problems)
    confidence = ResolutionConfidence.MEDIUM
    if semantic is None:
        for category in (
            "overall_vehicle_identity",
            "body_type",
            "door_count",
            "body_proportions",
            "wheelbase_impression",
            "window_geometry",
            "roofline",
            "bonnet_and_boot",
            "grille",
            "headlights",
            "taillights",
            "wheels_and_hubcaps",
            "obvious_artifacts",
            "registration_plates",
            "random_text",
            "watermarks",
        ):
            categories.append(
                QaCategoryResult(
                    category=category,
                    score=50,
                    result="review",
                    detail="semantic vision assessment not recorded",
                )
            )
        problems.append("semantic vehicle QA requires a recorded vision assessment")
    else:
        confidence = semantic.confidence
        for category, score in semantic.model_dump(
            exclude={"problems", "confidence", "visual_standard"}
        ).items():
            if not isinstance(score, int):
                raise TypeError("semantic QA scores must be integers")
            categories.append(
                QaCategoryResult(
                    category=category,
                    score=score,
                    result="pass" if score >= 80 else "review" if score >= 60 else "fail",
                    detail="recorded automated vision comparison against packet references",
                )
            )
        problems.extend(semantic.problems)
    total = round(sum(category.score for category in categories) / len(categories))
    has_failure = any(category.result == "fail" for category in categories)
    has_required_standard_review = enforce_visual_standard and any(
        category.result == "review"
        and category.category in {"canonical_clipping", "canonical_visual_review"}
        for category in categories
    )
    recommendation: Literal["pass", "fail", "review"] = (
        "fail"
        if has_failure or total < 60
        else "review"
        if has_required_standard_review
        else "pass"
        if total >= 80 and semantic
        else "review"
    )
    return QaResult(
        qa_version="p3.6a-qa-1",
        vehicle_key=vehicle_key,
        candidate_sha256=checksum,
        total_score=total,
        categories=categories,
        detected_problems=sorted(set(problems)),
        confidence=confidence,
        recommendation=recommendation,
    )


def correction_prompt(qa: QaResult, *, prior_attempts: int) -> list[str]:
    if prior_attempts > MAX_CORRECTION_RETRIES:
        return []
    return [
        f"Correct only this verified problem: {problem}. Preserve vehicle identity, body type, composition, and approved style."
        for problem in qa.detected_problems[:8]
    ]


def compute_metrics(run: PocRun) -> dict[str, float | int | None]:
    total = len(run.vehicles)
    if total == 0:
        raise ValueError("run has no vehicles")
    resolved = sum(
        v.identity.confidence not in {ResolutionConfidence.UNRESOLVED, ResolutionConfidence.LOW}
        for v in run.vehicles
    )
    exact_resolved = sum(v.identity.confidence == ResolutionConfidence.EXACT for v in run.vehicles)
    refs = sum(bool(v.references) for v in run.vehicles)
    pd_cc0 = sum(
        any(r.licence.identifier in {"public-domain", "cc0"} for r in v.references)
        for v in run.vehicles
    )
    cc_by = sum(any(r.licence.identifier == "cc-by" for r in v.references) for v in run.vehicles)
    generated = [v for v in run.vehicles if v.attempts]
    first_pass = sum(
        v.attempts[0].qa is not None and v.attempts[0].qa.recommendation == "pass"
        for v in generated
    )
    final_pass = sum(
        any(a.qa is not None and a.qa.recommendation == "pass" for a in v.attempts)
        for v in generated
    )
    retries = sum(max(0, len(v.attempts) - 1) for v in generated)
    exact = sum(
        bool(v.attempts) and v.target_granularity == TargetGranularity.EXACT_MODIFICATION
        for v in run.vehicles
    )
    family = sum(
        bool(v.attempts) and v.target_granularity == TargetGranularity.VEHICLE_FAMILY
        for v in run.vehicles
    )
    return {
        "vehicle_count": total,
        "identity_resolution_coverage": resolved / total,
        "exact_modification_resolution_rate": exact_resolved / total,
        "eligible_reference_coverage": refs / total,
        "public_domain_cc0_coverage": pd_cc0 / total,
        "cc_by_coverage": cc_by / total,
        "generation_success_rate": len(generated) / total,
        "first_attempt_qa_pass_rate": first_pass / len(generated) if generated else 0.0,
        "final_qa_pass_rate": final_pass / len(generated) if generated else 0.0,
        "average_retries": retries / len(generated) if generated else 0.0,
        "exact_illustration_coverage": exact / total,
        "family_fallback_coverage": family / total,
        "unresolved_rate": (total - resolved) / total,
        "human_seconds_per_approved_asset": run.human_seconds_per_approved_asset,
    }


def new_run(manifest: PocManifest, *, now: datetime | None = None) -> PocRun:
    timestamp = now or datetime.now(UTC)
    return PocRun(
        state_version=POC_STATE_VERSION,
        manifest_version=manifest.manifest_version,
        created_at=timestamp,
        updated_at=timestamp,
        vehicles=[
            VehicleRunResult(
                vehicle_key=vehicle.key,
                requested_name=vehicle.requested_name,
                state=(
                    PocState.RESOLVED
                    if vehicle.resolution_confidence
                    not in {ResolutionConfidence.LOW, ResolutionConfidence.UNRESOLVED}
                    else PocState.LOW_CONFIDENCE
                ),
                identity=resolve_from_manifest(vehicle),
                suggested_action=(
                    "identity_review_required" if vehicle.ambiguity_notes else "leave_missing"
                ),
            )
            for vehicle in manifest.vehicles
        ],
    )


def save_run(run: PocRun, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(run.model_dump_json(indent=2), encoding="utf-8")
    temporary.replace(path)


def load_or_initialize_run(manifest: PocManifest, path: Path) -> PocRun:
    if not path.exists():
        run = new_run(manifest)
        save_run(run, path)
        return run
    run = PocRun.model_validate_json(path.read_text(encoding="utf-8"))
    if run.manifest_version != manifest.manifest_version:
        raise ValueError("state manifest version mismatch")
    if [row.vehicle_key for row in run.vehicles] != [row.key for row in manifest.vehicles]:
        raise ValueError("state vehicle set mismatch")
    return run


class WikimediaPocClient:
    """Bounded client for Wikidata identity verification and Commons file metadata."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _get_json(self, url: str, params: Mapping[str, str]) -> dict[str, object]:
        validate_remote_url(url, purpose="api")
        timeout = httpx.Timeout(20.0, connect=8.0, read=20.0, write=8.0, pool=8.0)
        own = self._client is None
        client = self._client or httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
            follow_redirects=False,
        )
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
            if media_type != "application/json" or len(response.content) > 5 * 1024 * 1024:
                raise ValueError("unexpected source response")
            value = response.json()
            if not isinstance(value, dict):
                raise ValueError("unexpected source payload")
            return value
        finally:
            if own:
                await client.aclose()

    async def verify_qids(self, qids: Sequence[str]) -> set[str]:
        payload = await self._get_json(
            "https://www.wikidata.org/w/api.php",
            {
                "action": "wbgetentities",
                "format": "json",
                "props": "labels|aliases|descriptions|claims|sitelinks",
                "languages": "ru|en",
                "ids": "|".join(qids),
            },
        )
        entities = payload.get("entities")
        if not isinstance(entities, Mapping):
            return set()
        return {
            qid
            for qid, value in entities.items()
            if isinstance(qid, str) and isinstance(value, Mapping) and "missing" not in value
        }

    async def commons_category(self, vehicle: VehicleSpec) -> list[ReferenceCandidate]:
        if not vehicle.commons_category:
            return []
        payload = await self._get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "generator": "categorymembers",
                "gcmtitle": f"Category:{vehicle.commons_category}",
                "gcmnamespace": "6",
                "gcmtype": "file",
                "gcmlimit": "40",
                "prop": "imageinfo",
                "iiprop": "url|size|mime|mediatype|sha1|extmetadata",
                "iiurlwidth": "1600",
                "iiextmetadatafilter": "LicenseShortName|License|LicenseUrl|Artist|Credit|Copyrighted|ImageDescription|ObjectName",
                "iiextmetadatalanguage": "en",
            },
        )
        return parse_commons_candidates(payload, qid=vehicle.qid, retrieved_at=datetime.now(UTC))


async def download_reference(
    candidate: ReferenceCandidate, destination: Path
) -> ReferenceCandidate:
    validate_remote_url(candidate.original_file_url, purpose="image")
    selected_url = candidate.retrieval_url or candidate.original_file_url
    validate_remote_url(selected_url, purpose="image")
    if await asyncio.to_thread(destination.exists):
        existing = await asyncio.to_thread(destination.read_bytes)
        if len(existing) > MAX_REFERENCE_BYTES:
            raise ValueError("cached reference exceeds byte limit")
        try:
            with Image.open(BytesIO(existing)) as cached:
                cached.load()
                cached_type = Image.MIME.get(cached.format or "")
                cached_width, cached_height = cached.size
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("cached reference is not a decodable image") from exc
        if cached_type != candidate.mime_type:
            raise ValueError("cached reference MIME type differs from source metadata")
        if (
            cached_width > MAX_REFERENCE_DIMENSION
            or cached_height > MAX_REFERENCE_DIMENSION
            or cached_width * cached_height > MAX_REFERENCE_PIXELS
        ):
            raise ValueError("cached reference dimensions exceed limits")
        return candidate.model_copy(update={"checksum": hashlib.sha256(existing).hexdigest()})
    parsed_url = urlsplit(selected_url)
    download_url = urlunsplit((parsed_url.scheme, parsed_url.netloc, parsed_url.path, "", ""))
    timeout = httpx.Timeout(30.0, connect=8.0, read=30.0, write=8.0, pool=8.0)
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept": "image/jpeg,image/png,image/webp"},
        timeout=timeout,
        follow_redirects=False,
    ) as client:
        for retry in range(3):
            async with client.stream("GET", download_url) as response:
                if response.status_code == 429 and retry < 2:
                    await response.aread()
                    await asyncio.sleep(2 ** (retry + 1))
                    continue
                try:
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    raise ValueError("reference source request failed") from exc
                media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                if media_type not in ALLOWED_IMAGE_TYPES:
                    raise ValueError("download is not an allowlisted image MIME type")
                chunks = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_REFERENCE_BYTES:
                        raise ValueError("reference exceeds byte limit")
                    chunks.append(chunk)
                break
        else:
            raise ValueError("reference source retry limit reached")
    data = b"".join(chunks)
    try:
        with Image.open(BytesIO(data)) as image:
            image.load()
            width, height = image.size
            detected = Image.MIME.get(image.format or "")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("downloaded content is not a decodable image") from exc
    if detected != media_type:
        raise ValueError("declared and detected image MIME types differ")
    if (
        width > MAX_REFERENCE_DIMENSION
        or height > MAX_REFERENCE_DIMENSION
        or width * height > MAX_REFERENCE_PIXELS
    ):
        raise ValueError("reference dimensions exceed limits")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(destination)
    return candidate.model_copy(update={"checksum": hashlib.sha256(data).hexdigest()})


def render_review_bundle(run: PocRun, destination: Path) -> None:
    metrics = compute_metrics(run)
    rows: list[str] = []
    for result in run.vehicles:
        attempt = next(
            (item for item in result.attempts if item.attempt == result.selected_attempt), None
        )
        candidate = quote(attempt.candidate_path) if attempt else ""
        references = (
            "".join(
                f'<li><a href="{html.escape(reference.source_page_url)}">{html.escape(reference.title)}</a> — {html.escape(reference.licence.name)}</li>'
                for reference in result.references
            )
            or "<li>No eligible reference selected</li>"
        )
        warnings = "".join(f"<li>{html.escape(item)}</li>" for item in result.warnings)
        qa = attempt.qa if attempt else None
        rows.append(
            "<article class=card>"
            f"<h2>{html.escape(result.requested_name)}</h2>"
            f"<p><b>{html.escape(result.identity.canonical_name)}</b> · {html.escape((result.target_granularity or TargetGranularity.GENERIC_FALLBACK).value)} · {html.escape(result.identity.confidence.value)}</p>"
            + (
                f'<img src="{candidate}" alt="Generated candidate for {html.escape(result.requested_name)}">'
                if candidate
                else "<div class=missing>No generated candidate</div>"
            )
            + f"<p>QA: {qa.total_score if qa else 'pending'} · retries: {max(0, len(result.attempts) - 1)} · action: {html.escape(result.suggested_action)}</p>"
            f"<details><summary>References and warnings</summary><ul>{references}{warnings}</ul></details>"
            "</article>"
        )
    metric_rows = "".join(
        f"<tr><th>{html.escape(key)}</th><td>{html.escape(str(value))}</td></tr>"
        for key, value in metrics.items()
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>P3.6A Catalogue Illustration Review</title><style>
body{{margin:0;background:#13201b;color:#efe7d5;font:15px system-ui}}header{{padding:24px;background:#09110e}}
main{{padding:24px}}table{{border-collapse:collapse;margin-bottom:24px}}th,td{{padding:6px 10px;border:1px solid #877044;text-align:left}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:18px}}.card{{background:#f3ead8;color:#17211d;border-radius:10px;padding:16px;box-shadow:0 6px 22px #0007}}
.card img{{width:100%;aspect-ratio:4/3;object-fit:contain;background:#e9dfca;border-radius:6px}}.missing{{aspect-ratio:4/3;display:grid;place-items:center;background:#d8cfbd;color:#5d5649}}a{{color:#725519}}
</style></head><body><header><h1>P3.6A Catalogue Illustration Feasibility Review</h1><p>Experimental assets only. Nothing here is approved or published Catalogue media.</p></header>
<main><table>{metric_rows}</table><section class="grid">{"".join(rows)}</section></main></body></html>"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(document, encoding="utf-8")
