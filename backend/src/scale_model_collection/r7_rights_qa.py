"""Fail-closed R7 rights, provenance, legal-review, and QA boundary.

The module is intentionally provider-neutral and has no participant HTTP surface.  Engineering
policy checks validate evidence shape; they do not make legal conclusions.  Ambiguous evidence is
recorded as an unresolved blocker and cannot be resolved by this package.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from io import BytesIO
from typing import Final, cast
from uuid import UUID, uuid5

from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.models import CatalogueItem, User, UserStatus
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityDenied,
    R7AuthorityKind,
    R7Conflict,
    R7EvidenceWriteRequest,
    R7FoundationError,
    R7FoundationRepository,
    R7OperationKind,
    R7OperationRequest,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_json_bytes,
    canonical_packet_evidence_fingerprint,
    canonical_sha256,
    canonical_source_url,
    validate_packet_evidence_binding,
)
from scale_model_collection.r7_models import (
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7LegalReviewCase,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RightsDisposition,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

R7_RIGHTS_POLICY_VERSION: Final = "r7-rights-policy-v1"
R7_TECHNICAL_QA_RULESET_VERSION: Final = "r7-technical-qa-v1"
R7_FACTUAL_QA_RULESET_VERSION: Final = "r7-factual-visual-qa-v2"
R7_SOURCE_REFERENCE_CHECKSUM_VERSION: Final = "r7-source-reference-checksum-v2"
R7_PUBLIC_ATTRIBUTION_PROJECTION_VERSION: Final = "r7-public-attribution-v1"
R7_PUBLIC_ATTRIBUTION_DELIMITER: Final = " · "
R7_QA_TOOL_VERSION: Final = "oma-r7e-local-v1"
R7_TEST_STUB_MODEL_VERSION: Final = "r7e-deterministic-test-stub-v1"
R7_OWNER_POLICY_CAPABILITY: Final = "owner_engineering_policy_v1"

_R7E_NAMESPACE = UUID("34d394c0-8bef-56ad-8ae4-0cb8ab9a7e5c")
_CODE = re.compile(r"[a-z0-9_]{1,80}")
_REFERENCE_KEY = re.compile(r"[a-z0-9][a-z0-9_.:-]{0,119}")
_SUPPORTED_LICENCES = frozenset({"public-domain", "cc0-1.0", "cc-by-4.0"})
_BLOCKED_DISPOSITIONS = frozenset(
    {"unknown", "unverified", "restricted", "forbidden", "legal_review_required"}
)
_SOURCE_TYPES = frozenset({"url", "local_identifier", "manufacturer_record", "catalogue_evidence"})
_SOURCE_ROLES = frozenset({"generation_input", "visual_verification_only"})
_TRANSFORMATION_USES = frozenset(
    {"generation_and_transformation", "verification_only", "not_permitted", "unknown"}
)
_RIGHTS_METADATA_KEYS = frozenset(
    {"evidence_reference", "licence", "source_record_kind", "terms_version"}
)
_FINDING_CODES = frozenset(
    {
        "colour_consistent",
        "geometry_consistent",
        "identity_consistent",
        "markings_consistent",
        "reference_coverage_incomplete",
        "visual_ambiguity",
    }
)
_FINDING_OUTCOMES = frozenset({"pass", "fail", "needs_review"})
_MANDATORY_FINDING_CODES: Final = (
    "identity_consistent",
    "geometry_consistent",
    "colour_consistent",
    "markings_consistent",
)
_BLOCKING_FINDING_CODES = frozenset({"reference_coverage_incomplete", "visual_ambiguity"})
_PRIVATE_PACKET_KEYS = frozenset(
    {
        "access_token",
        "collection_item_id",
        "credential",
        "email",
        "password",
        "private_media",
        "private_storage",
        "prompt_history",
        "secret",
        "session_token",
        "storage_key",
        "user_id",
    }
)


class R7EligibilityError(R7FoundationError):
    """One exact R7 graph is not currently eligible for a downstream effect."""


@dataclass(frozen=True)
class R7RightsPolicyInput:
    disposition: str
    licence_policy_identifier: str
    attribution_required: bool
    attribution_text: str | None
    transformation_use: str
    restrictions: tuple[str, ...]


@dataclass(frozen=True)
class R7RightsPolicyDecision:
    eligible: bool
    effective_disposition: str
    issue_codes: tuple[str, ...]


@dataclass(frozen=True)
class R7LegalReviewProjection:
    case_id: str
    state: str
    issue_codes: tuple[str, ...]
    policy_version: str

    def as_dict(self) -> dict[str, object]:
        return {
            "case_id": self.case_id,
            "issue_codes": list(self.issue_codes),
            "policy_version": self.policy_version,
            "state": self.state,
        }


@dataclass(frozen=True)
class R7PublicAttributionProjection:
    """Server-derived public credit for one exact eligible packet reference set."""

    attribution_required: bool
    public_attribution: str | None
    projection_version: str
    rights_set_fingerprint: bytes
    projection_fingerprint: bytes
    credits: tuple[str, ...]


@dataclass(frozen=True)
class R7SourceReferenceCommand:
    job_id: UUID
    subject_identity_version_id: UUID
    reference_key: str
    version_number: int
    supersedes_id: UUID | None
    source_identifier: str
    source_type: str
    source_role: str
    author_publisher: str | None
    accessed_on: date
    rights_metadata: dict[str, object]
    restrictions: tuple[str, ...]
    retained_asset_checksum: bytes | None
    retention_permission_reference: str | None
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7RightsDispositionCommand:
    job_id: UUID
    source_reference_version_id: UUID
    version_number: int
    supersedes_id: UUID | None
    disposition: str
    restrictions: tuple[str, ...]
    licence_policy_identifier: str
    attribution_required: bool
    attribution_text: str | None
    transformation_use: str
    decision_authority: str
    decision_capability: str
    decision_reference: str
    decided_at: datetime
    legal_review_idempotency_key: UUID
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7EvidenceReplay:
    resource: R7SourceReferenceVersion | R7RightsDisposition
    replayed: bool


@dataclass(frozen=True)
class R7RightsRecordResult:
    disposition: R7RightsDisposition
    legal_review_case: R7LegalReviewCase | None
    replayed: bool


@dataclass(frozen=True)
class R7PacketEligibility:
    job: R7MediaRecoveryJob
    item: CatalogueItem
    subject: R7SubjectIdentityVersion
    packet: R7GenerationPacket
    reference_rows: tuple[tuple[int, R7SourceReferenceVersion, R7RightsDisposition], ...]
    public_attribution: R7PublicAttributionProjection
    technical_qa: R7TechnicalQaResult | None = None
    factual_qa: R7FactualVisualQaResult | None = None


@dataclass(frozen=True)
class R7TechnicalQaCommand:
    job_id: UUID
    subject_identity_version_id: UUID
    generation_packet_id: UUID
    attempt_id: UUID
    external_result_id: UUID
    run_number: int
    supersedes_id: UUID | None
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7FactualQaCommand:
    job_id: UUID
    subject_identity_version_id: UUID
    generation_packet_id: UUID
    external_result_id: UUID
    run_number: int
    supersedes_id: UUID | None
    evidence_mode: str
    findings: tuple[dict[str, object], ...]
    model_version: str
    operator_evidence_reference: str | None
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7CompleteAttemptCommand:
    job_id: UUID
    attempt_id: UUID
    external_result_id: UUID
    technical_qa_result_id: UUID
    factual_visual_qa_result_id: UUID
    expected_version: int
    idempotency_key: UUID
    audit_correlation_id: UUID


@dataclass(frozen=True)
class R7RasterFacts:
    checksum: bytes
    byte_size: int
    media_type: str
    width: int
    height: int


def _bounded_text(
    value: str | None,
    *,
    maximum: int,
    code: str,
    optional: bool = False,
) -> str | None:
    if value is None:
        if optional:
            return None
        raise R7Conflict(code)
    normalized = value.strip()
    if not normalized:
        if optional:
            return None
        raise R7Conflict(code)
    if len(normalized) > maximum or any(ord(character) < 32 for character in normalized):
        raise R7Conflict(code)
    return normalized


def _bounded_codes(values: tuple[str, ...] | list[str], *, code: str) -> tuple[str, ...]:
    normalized = tuple(sorted({value.strip() for value in values}))
    if len(normalized) > 20 or any(not _CODE.fullmatch(value) for value in normalized):
        raise R7Conflict(code)
    return normalized


def _validate_rights_metadata(value: dict[str, object]) -> dict[str, object]:
    if set(value) - _RIGHTS_METADATA_KEYS or len(value) > len(_RIGHTS_METADATA_KEYS):
        raise R7Conflict("rights_metadata_invalid")
    normalized: dict[str, object] = {}
    for key in sorted(value):
        item = value[key]
        if (
            not isinstance(item, (str, bool))
            or isinstance(item, str)
            and (
                not item.strip() or len(item.strip()) > 500 or any(ord(char) < 32 for char in item)
            )
        ):
            raise R7Conflict("rights_metadata_invalid")
        normalized[key] = item.strip() if isinstance(item, str) else item
    if len(canonical_json_bytes(normalized)) > 4096:
        raise R7Conflict("rights_metadata_invalid")
    return normalized


def _canonical_source_identifier(source_identifier: str, source_type: str) -> str:
    if source_type not in _SOURCE_TYPES:
        raise R7Conflict("source_type_invalid")
    candidate = cast(
        str,
        _bounded_text(source_identifier, maximum=2048, code="source_identifier_invalid"),
    )
    if source_type == "url":
        return canonical_source_url(candidate)
    if ".." in candidate or candidate.startswith(("/", "\\")) or "@" in candidate:
        raise R7Conflict("source_identifier_invalid")
    return candidate


def evaluate_rights_policy(value: R7RightsPolicyInput) -> R7RightsPolicyDecision:
    disposition = value.disposition.strip().lower()
    licence = value.licence_policy_identifier.strip().lower()
    transformation = value.transformation_use.strip().lower()
    issues: set[str] = set()
    if disposition in _BLOCKED_DISPOSITIONS:
        issues.add(f"disposition_{disposition}")
    elif disposition != "allowed":
        issues.add("disposition_invalid")
    if not licence:
        issues.add("licence_policy_missing")
    elif licence not in _SUPPORTED_LICENCES:
        issues.add("licence_policy_unsupported")
    if transformation not in _TRANSFORMATION_USES:
        issues.add("transformation_use_invalid")
    elif transformation != "generation_and_transformation":
        issues.add("transformation_use_ineligible")
    if value.restrictions:
        issues.add("usage_restrictions_present")
    attribution = value.attribution_text.strip() if value.attribution_text else None
    if licence == "cc-by-4.0" and (not value.attribution_required or not attribution):
        issues.add("attribution_incomplete")
    if licence in {"public-domain", "cc0-1.0"} and value.attribution_required:
        issues.add("attribution_policy_inconsistent")
    eligible = disposition == "allowed" and not issues
    effective = (
        "allowed"
        if eligible
        else (disposition if disposition in _BLOCKED_DISPOSITIONS else "legal_review_required")
    )
    return R7RightsPolicyDecision(eligible, effective, tuple(sorted(issues)))


def canonical_r7e_reference_checksum(
    *,
    job_id: UUID,
    subject_identity_version_id: UUID,
    reference_key: str,
    source_identifier: str,
    canonical_source_identifier: str,
    source_type: str,
    source_role: str,
    author_publisher: str | None,
    accessed_on: date,
    rights_metadata: dict[str, object],
    restrictions: list[str] | tuple[str, ...],
    version: int,
    policy_version: str,
    retained_asset_checksum: bytes | None,
    retention_permission_reference: str | None,
) -> bytes:
    if (
        job_id.int == 0
        or subject_identity_version_id.int == 0
        or not _REFERENCE_KEY.fullmatch(reference_key)
        or version < 1
        or policy_version != R7_RIGHTS_POLICY_VERSION
    ):
        raise R7Conflict("reference_version_invalid")
    if source_role not in _SOURCE_ROLES:
        raise R7Conflict("source_role_invalid")
    original_identifier = cast(
        str,
        _bounded_text(source_identifier, maximum=2048, code="source_identifier_invalid"),
    )
    canonical_identifier = _canonical_source_identifier(original_identifier, source_type)
    if canonical_source_identifier != canonical_identifier:
        raise R7Conflict("canonical_source_identifier_mismatch")
    publisher = _bounded_text(
        author_publisher,
        maximum=500,
        code="author_publisher_invalid",
        optional=True,
    )
    metadata = _validate_rights_metadata(rights_metadata)
    normalized_restrictions = _bounded_codes(list(restrictions), code="restrictions_invalid")
    permission = _bounded_text(
        retention_permission_reference,
        maximum=300,
        code="retention_permission_invalid",
        optional=True,
    )
    if retained_asset_checksum is not None:
        if len(retained_asset_checksum) != 32:
            raise R7Conflict("retained_asset_checksum_invalid")
        if permission is None:
            raise R7Conflict("retention_permission_required")
    elif permission is not None:
        raise R7Conflict("retention_permission_invalid")
    return canonical_sha256(
        {
            "accessed_on": accessed_on.isoformat(),
            "author_publisher": publisher,
            "canonical_source_identifier": canonical_identifier,
            "checksum_version": R7_SOURCE_REFERENCE_CHECKSUM_VERSION,
            "job_id": str(job_id),
            "policy_version": policy_version,
            "reference_key": reference_key,
            "reference_version": version,
            "restrictions": list(normalized_restrictions),
            "retained_asset_checksum": (
                retained_asset_checksum.hex() if retained_asset_checksum is not None else None
            ),
            "retention_permission_reference": permission,
            "rights_metadata": metadata,
            "source_identifier": original_identifier,
            "source_role": source_role,
            "source_type": source_type,
            "subject_identity_version_id": str(subject_identity_version_id),
        }
    )


def canonical_r7e_disposition_fingerprint(
    *,
    source_reference_id: UUID,
    source_reference_checksum: bytes,
    version: int,
    disposition: str,
    restrictions: tuple[str, ...],
    licence_policy_identifier: str,
    attribution_required: bool,
    attribution_text: str | None,
    transformation_use: str,
    decision_authority: str,
    decision_capability: str,
    decision_reference: str,
    decided_at: datetime,
    policy_version: str,
) -> bytes:
    if len(source_reference_checksum) != 32 or version < 1:
        raise R7Conflict("rights_fingerprint_input_invalid")
    if decided_at.tzinfo is None:
        raise R7Conflict("rights_decision_time_invalid")
    return canonical_sha256(
        {
            "attribution_required": attribution_required,
            "attribution_text": attribution_text.strip() if attribution_text else None,
            "decision_authority": decision_authority,
            "decision_capability": decision_capability,
            "decision_reference": decision_reference.strip(),
            "decided_at": decided_at.astimezone(UTC).isoformat(timespec="microseconds"),
            "disposition": disposition,
            "licence_policy_identifier": licence_policy_identifier,
            "policy_version": policy_version,
            "restrictions": list(restrictions),
            "source_reference_checksum": source_reference_checksum.hex(),
            "source_reference_id": str(source_reference_id),
            "transformation_use": transformation_use,
            "version": version,
        }
    )


def packet_output_constraints(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != {
        "allowed_media_types",
        "max_bytes",
        "max_height",
        "max_width",
    }:
        raise R7EligibilityError("packet_output_constraints_invalid")
    media_types = value.get("allowed_media_types")
    if (
        not isinstance(media_types, list)
        or not media_types
        or len(media_types) > 3
        or any(item not in {"image/jpeg", "image/png", "image/webp"} for item in media_types)
        or len(set(cast(list[str], media_types))) != len(media_types)
    ):
        raise R7EligibilityError("packet_output_constraints_invalid")
    normalized: dict[str, object] = {"allowed_media_types": sorted(cast(list[str], media_types))}
    for key, maximum in (("max_bytes", 20_000_000), ("max_width", 8192), ("max_height", 8192)):
        item = value.get(key)
        if isinstance(item, bool) or not isinstance(item, int) or item < 1 or item > maximum:
            raise R7EligibilityError("packet_output_constraints_invalid")
        normalized[key] = item
    return normalized


def validate_packet_output_facts(
    constraints: object,
    *,
    byte_size: int,
    media_type: str,
    width: int,
    height: int,
) -> tuple[str, ...]:
    value = packet_output_constraints(constraints)
    failures: list[str] = []
    if media_type not in cast(list[str], value["allowed_media_types"]):
        failures.append("packet_media_type_denied")
    if byte_size > cast(int, value["max_bytes"]):
        failures.append("packet_max_bytes_exceeded")
    if width > cast(int, value["max_width"]):
        failures.append("packet_max_width_exceeded")
    if height > cast(int, value["max_height"]):
        failures.append("packet_max_height_exceeded")
    if byte_size < 1 or width < 1 or height < 1:
        failures.append("result_facts_invalid")
    return tuple(failures)


def inspect_raster_bytes(body: bytes, *, claimed_media_type: str) -> R7RasterFacts:
    """Decode one already bounded raster and reject animation or decompression-risk input."""

    if not body or len(body) > 20_000_000:
        raise R7EligibilityError("result_size_invalid")
    if claimed_media_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise R7EligibilityError("result_media_type_invalid")
    try:
        with Image.open(BytesIO(body)) as image:
            width, height = image.size
            frames = getattr(image, "n_frames", 1)
            detected_format = (image.format or "").upper()
            if frames != 1:
                raise R7EligibilityError("result_animation_denied")
            if width < 1 or height < 1 or width > 8192 or height > 8192:
                raise R7EligibilityError("result_dimensions_invalid")
            image.load()
    except R7EligibilityError:
        raise
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError, ValueError) as exc:
        raise R7EligibilityError("result_decode_invalid") from exc
    media_type = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}.get(
        detected_format
    )
    if media_type is None:
        raise R7EligibilityError("result_media_type_invalid")
    if media_type != claimed_media_type:
        raise R7EligibilityError("result_media_type_mismatch")
    return R7RasterFacts(hashlib.sha256(body).digest(), len(body), media_type, width, height)


def validate_factual_findings(
    findings: list[dict[str, object]] | tuple[dict[str, object], ...],
) -> tuple[dict[str, object], ...]:
    if len(findings) > 6:
        raise R7Conflict("factual_findings_invalid")
    normalized_by_code: dict[str, dict[str, object]] = {}
    for item in findings:
        if set(item) not in ({"code", "outcome"}, {"code", "detail", "outcome"}):
            raise R7Conflict("factual_findings_invalid")
        code, outcome, detail = item.get("code"), item.get("outcome"), item.get("detail")
        if code not in _FINDING_CODES or outcome not in _FINDING_OUTCOMES:
            raise R7Conflict("factual_findings_invalid")
        if code in normalized_by_code:
            raise R7Conflict("factual_findings_duplicate")
        if code in _MANDATORY_FINDING_CODES and outcome != "pass":
            raise R7Conflict("factual_findings_mandatory_failed")
        if code in _BLOCKING_FINDING_CODES and outcome == "pass":
            raise R7Conflict("factual_findings_blocker_invalid")
        normalized_item: dict[str, object] = {"code": code}
        if detail is not None:
            if (
                not isinstance(detail, str)
                or not detail.strip()
                or len(detail.strip()) > 300
                or any(ord(character) < 32 for character in detail)
            ):
                raise R7Conflict("factual_findings_invalid")
            normalized_item["detail"] = detail.strip()
        normalized_item["outcome"] = outcome
        normalized_by_code[code] = normalized_item
    if set(_MANDATORY_FINDING_CODES) - normalized_by_code.keys():
        raise R7Conflict("factual_findings_incomplete")
    normalized = [normalized_by_code[code] for code in _MANDATORY_FINDING_CODES]
    normalized.extend(
        normalized_by_code[code]
        for code in sorted(_BLOCKING_FINDING_CODES)
        if code in normalized_by_code
    )
    if len(canonical_json_bytes(normalized)) > 8192:
        raise R7Conflict("factual_findings_invalid")
    return tuple(normalized)


def factual_findings_outcome(findings: tuple[dict[str, object], ...]) -> str:
    """Derive the only permitted aggregate outcome for a complete v2 rubric."""

    blocker_outcomes = {
        cast(str, finding["outcome"])
        for finding in findings
        if finding["code"] in _BLOCKING_FINDING_CODES
    }
    if "fail" in blocker_outcomes:
        return "fail"
    if "needs_review" in blocker_outcomes:
        return "needs_review"
    return "pass"


def project_r7_public_attribution(
    *,
    reference_rows: tuple[tuple[int, R7SourceReferenceVersion, R7RightsDisposition], ...],
    rights_set_fingerprint: bytes,
) -> R7PublicAttributionProjection:
    """Project only Owner-recorded public credit from one exact eligible rights set."""

    if len(rights_set_fingerprint) != 32:
        raise R7EligibilityError("attribution_projection_invalid")
    credits: list[str] = []
    seen: set[str] = set()
    for _ordinal, _source, rights in reference_rows:
        if rights.licence_policy_identifier != "cc-by-4.0":
            continue
        raw = rights.attribution_text
        if raw is None or any(ord(character) < 32 or ord(character) == 127 for character in raw):
            raise R7EligibilityError("attribution_projection_invalid")
        credit = " ".join(raw.split())
        if not credit or len(credit) > 1000:
            raise R7EligibilityError("attribution_projection_invalid")
        if credit not in seen:
            seen.add(credit)
            credits.append(credit)
    public_attribution = R7_PUBLIC_ATTRIBUTION_DELIMITER.join(credits) or None
    if public_attribution is not None and len(public_attribution) > 1000:
        raise R7EligibilityError("attribution_projection_too_long")
    required = public_attribution is not None
    projection_fingerprint = canonical_sha256(
        {
            "attribution_required": required,
            "credits": credits,
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "projection_version": R7_PUBLIC_ATTRIBUTION_PROJECTION_VERSION,
            "public_attribution": public_attribution,
            "rights_set_fingerprint": rights_set_fingerprint.hex(),
        }
    )
    return R7PublicAttributionProjection(
        attribution_required=required,
        public_attribution=public_attribution,
        projection_version=R7_PUBLIC_ATTRIBUTION_PROJECTION_VERSION,
        rights_set_fingerprint=rights_set_fingerprint,
        projection_fingerprint=projection_fingerprint,
        credits=tuple(credits),
    )


def _contains_private_key(value: object) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in _PRIVATE_PACKET_KEYS or _contains_private_key(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_private_key(item) for item in value)
    return False


def _technical_checks(failures: tuple[str, ...]) -> tuple[dict[str, object], ...]:
    if failures:
        return tuple({"code": code, "outcome": "fail"} for code in sorted(set(failures)))
    return (
        {"code": "checksum_matches", "outcome": "pass"},
        {"code": "packet_constraints_match", "outcome": "pass"},
        {"code": "single_frame_supported_raster", "outcome": "pass"},
    )


def _temporary_result_key(job_id: UUID, result_id: UUID) -> str:
    return f"r7-results/{job_id}/{result_id}/output"


class R7RightsEvidenceService:
    """Owner-only immutable source/rights recorder and protected unresolved queue."""

    def __init__(self, repository: R7FoundationRepository | None = None) -> None:
        self.repository = repository or R7FoundationRepository()

    async def _owner_scope(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        job_id: UUID,
        operation: R7OperationKind,
    ) -> tuple[R7MediaRecoveryJob, UUID]:
        principal = await self.repository.principal(session, actor)
        self.repository.policy._authorize_actor_operation(principal, operation)
        job = await session.scalar(
            select(R7MediaRecoveryJob)
            .where(R7MediaRecoveryJob.id == job_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            job is None
            or principal.actor_kind != R7ActorKind.USER
            or principal.authority_kind != R7AuthorityKind.OWNER
            or principal.user_id is None
            or principal.user_id != job.authorized_owner_user_id
        ):
            raise R7AuthorityDenied("resource_scope_denied")
        return job, principal.user_id

    async def record_source_reference(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        command: R7SourceReferenceCommand,
    ) -> R7EvidenceReplay:
        await self._owner_scope(
            session,
            actor=actor,
            job_id=command.job_id,
            operation=R7OperationKind.SOURCE_REFERENCE_RECORD,
        )
        if (
            command.audit_correlation_id.int == 0
            or command.subject_identity_version_id.int == 0
            or not _REFERENCE_KEY.fullmatch(command.reference_key)
            or command.version_number < 1
        ):
            raise R7Conflict("source_reference_identity_invalid")
        subject = await session.get(
            R7SubjectIdentityVersion, command.subject_identity_version_id, with_for_update=True
        )
        if subject is None or subject.job_id != command.job_id:
            raise R7AuthorityDenied("resource_scope_denied")
        source_identifier = cast(
            str,
            _bounded_text(
                command.source_identifier,
                maximum=2048,
                code="source_identifier_invalid",
            ),
        )
        canonical_identifier = _canonical_source_identifier(source_identifier, command.source_type)
        publisher = _bounded_text(
            command.author_publisher,
            maximum=500,
            code="author_publisher_invalid",
            optional=True,
        )
        metadata = _validate_rights_metadata(command.rights_metadata)
        restrictions = _bounded_codes(list(command.restrictions), code="restrictions_invalid")
        permission = _bounded_text(
            command.retention_permission_reference,
            maximum=300,
            code="retention_permission_invalid",
            optional=True,
        )
        checksum = canonical_r7e_reference_checksum(
            job_id=command.job_id,
            subject_identity_version_id=subject.id,
            reference_key=command.reference_key,
            source_identifier=source_identifier,
            canonical_source_identifier=canonical_identifier,
            source_type=command.source_type,
            source_role=command.source_role,
            author_publisher=publisher,
            accessed_on=command.accessed_on,
            rights_metadata=metadata,
            restrictions=restrictions,
            version=command.version_number,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            retained_asset_checksum=command.retained_asset_checksum,
            retention_permission_reference=permission,
        )
        existing = await session.scalar(
            select(R7SourceReferenceVersion).where(
                R7SourceReferenceVersion.job_id == command.job_id,
                R7SourceReferenceVersion.reference_key == command.reference_key,
                R7SourceReferenceVersion.version_number == command.version_number,
            )
        )
        if existing is not None:
            exact = (
                existing.subject_identity_version_id == subject.id
                and existing.supersedes_id == command.supersedes_id
                and existing.source_identifier == source_identifier
                and existing.canonical_source_identifier == canonical_identifier
                and existing.source_type == command.source_type
                and existing.source_role == command.source_role
                and existing.author_publisher == publisher
                and existing.accessed_on == command.accessed_on
                and existing.rights_metadata_json == metadata
                and existing.restrictions_json == list(restrictions)
                and existing.reference_record_checksum == checksum
                and existing.retained_asset_checksum == command.retained_asset_checksum
                and existing.retained_asset_allowed == (command.retained_asset_checksum is not None)
                and existing.retention_permission_reference == permission
                and existing.policy_version == R7_RIGHTS_POLICY_VERSION
                and existing.created_by_actor_id == actor.id
                and existing.audit_correlation_id == command.audit_correlation_id
            )
            if not exact:
                raise R7Conflict("source_reference_replay_conflict")
            return R7EvidenceReplay(existing, True)
        await self._validate_source_predecessor(session, command)
        row = R7SourceReferenceVersion(
            schema_version=2,
            job_id=command.job_id,
            subject_identity_version_id=subject.id,
            reference_key=command.reference_key,
            version_number=command.version_number,
            supersedes_id=command.supersedes_id,
            source_identifier=source_identifier,
            canonical_source_identifier=canonical_identifier,
            source_type=command.source_type,
            source_role=command.source_role,
            author_publisher=publisher,
            accessed_on=command.accessed_on,
            rights_metadata_json=metadata,
            restrictions_json=list(restrictions),
            reference_record_checksum=checksum,
            retained_asset_checksum=command.retained_asset_checksum,
            retained_asset_allowed=command.retained_asset_checksum is not None,
            retention_permission_reference=permission,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            created_by_actor_id=actor.id,
            audit_correlation_id=command.audit_correlation_id,
        )
        session.add(row)
        await session.flush([row])
        return R7EvidenceReplay(row, False)

    @staticmethod
    async def _validate_source_predecessor(
        session: AsyncSession, command: R7SourceReferenceCommand
    ) -> None:
        if command.version_number == 1:
            if command.supersedes_id is not None:
                raise R7Conflict("source_reference_predecessor_invalid")
            return
        predecessor = (
            await session.scalar(
                select(R7SourceReferenceVersion)
                .where(R7SourceReferenceVersion.id == command.supersedes_id)
                .with_for_update()
            )
            if command.supersedes_id is not None
            else None
        )
        if (
            predecessor is None
            or predecessor.job_id != command.job_id
            or predecessor.subject_identity_version_id != command.subject_identity_version_id
            or predecessor.reference_key != command.reference_key
            or predecessor.version_number + 1 != command.version_number
            or await session.scalar(
                select(func.count())
                .select_from(R7SourceReferenceVersion)
                .where(R7SourceReferenceVersion.supersedes_id == predecessor.id)
            )
        ):
            raise R7Conflict("source_reference_predecessor_invalid")

    async def record_rights_disposition(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        command: R7RightsDispositionCommand,
    ) -> R7RightsRecordResult:
        _, owner_id = await self._owner_scope(
            session,
            actor=actor,
            job_id=command.job_id,
            operation=R7OperationKind.RIGHTS_DISPOSITION_RECORD,
        )
        if (
            command.audit_correlation_id.int == 0
            or command.legal_review_idempotency_key.int == 0
            or command.version_number < 1
            or command.decision_authority != "owner"
            or command.decision_capability != R7_OWNER_POLICY_CAPABILITY
            or command.decided_at.tzinfo is None
        ):
            raise R7AuthorityDenied("rights_authority_invalid")
        source = await session.scalar(
            select(R7SourceReferenceVersion)
            .where(R7SourceReferenceVersion.id == command.source_reference_version_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if source is None or source.job_id != command.job_id:
            raise R7AuthorityDenied("resource_scope_denied")
        if source.policy_version != R7_RIGHTS_POLICY_VERSION or await session.scalar(
            select(func.count())
            .select_from(R7SourceReferenceVersion)
            .where(R7SourceReferenceVersion.supersedes_id == source.id)
        ):
            raise R7Conflict("source_reference_stale")
        restrictions = _bounded_codes(list(command.restrictions), code="restrictions_invalid")
        licence = cast(
            str,
            _bounded_text(
                command.licence_policy_identifier,
                maximum=120,
                code="licence_policy_invalid",
            ),
        ).lower()
        attribution = _bounded_text(
            command.attribution_text,
            maximum=1000,
            code="attribution_invalid",
            optional=True,
        )
        decision_reference = cast(
            str,
            _bounded_text(
                command.decision_reference,
                maximum=300,
                code="decision_reference_invalid",
            ),
        )
        policy_decision = evaluate_rights_policy(
            R7RightsPolicyInput(
                disposition=command.disposition,
                licence_policy_identifier=licence,
                attribution_required=command.attribution_required,
                attribution_text=attribution,
                transformation_use=command.transformation_use,
                restrictions=restrictions,
            )
        )
        effective_disposition = policy_decision.effective_disposition
        fingerprint = canonical_r7e_disposition_fingerprint(
            source_reference_id=source.id,
            source_reference_checksum=source.reference_record_checksum,
            version=command.version_number,
            disposition=effective_disposition,
            restrictions=restrictions,
            licence_policy_identifier=licence,
            attribution_required=command.attribution_required,
            attribution_text=attribution,
            transformation_use=command.transformation_use,
            decision_authority="owner",
            decision_capability=R7_OWNER_POLICY_CAPABILITY,
            decision_reference=decision_reference,
            decided_at=command.decided_at,
            policy_version=R7_RIGHTS_POLICY_VERSION,
        )
        existing = await session.scalar(
            select(R7RightsDisposition).where(
                R7RightsDisposition.source_reference_version_id == source.id,
                R7RightsDisposition.version_number == command.version_number,
            )
        )
        if existing is not None:
            exact = (
                existing.supersedes_id == command.supersedes_id
                and existing.disposition == effective_disposition
                and existing.restrictions_json == list(restrictions)
                and existing.source_reference_checksum == source.reference_record_checksum
                and existing.policy_version == R7_RIGHTS_POLICY_VERSION
                and existing.licence_policy_identifier == licence
                and existing.attribution_required == command.attribution_required
                and existing.attribution_text == attribution
                and existing.transformation_use == command.transformation_use
                and existing.decision_capability == R7_OWNER_POLICY_CAPABILITY
                and existing.decision_authority == "owner"
                and existing.decision_authority_user_id == owner_id
                and existing.decision_reference == decision_reference
                and existing.decided_at == command.decided_at
                and existing.disposition_fingerprint == fingerprint
                and existing.created_by_actor_id == actor.id
                and existing.audit_correlation_id == command.audit_correlation_id
            )
            if not exact:
                raise R7Conflict("rights_disposition_replay_conflict")
            review_case = await session.scalar(
                select(R7LegalReviewCase).where(
                    R7LegalReviewCase.rights_disposition_id == existing.id,
                    R7LegalReviewCase.state == "open",
                )
            )
            return R7RightsRecordResult(existing, review_case, True)
        await self._validate_rights_predecessor(session, source.id, command)
        row = R7RightsDisposition(
            source_reference_version_id=source.id,
            version_number=command.version_number,
            supersedes_id=command.supersedes_id,
            disposition=effective_disposition,
            restrictions_json=list(restrictions),
            source_reference_checksum=source.reference_record_checksum,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            licence_policy_identifier=licence,
            attribution_required=command.attribution_required,
            attribution_text=attribution,
            transformation_use=command.transformation_use,
            decision_capability=R7_OWNER_POLICY_CAPABILITY,
            decision_authority="owner",
            decision_authority_user_id=owner_id,
            decision_reference=decision_reference,
            decided_at=command.decided_at,
            disposition_fingerprint=fingerprint,
            created_by_actor_id=actor.id,
            audit_correlation_id=command.audit_correlation_id,
        )
        session.add(row)
        await session.flush([row])
        review_case = None
        if policy_decision.issue_codes and effective_disposition != "forbidden":
            review_case = await self._open_legal_review(
                session,
                actor=actor,
                source=source,
                rights=row,
                issue_codes=policy_decision.issue_codes,
                idempotency_key=command.legal_review_idempotency_key,
                audit_correlation_id=command.audit_correlation_id,
            )
        return R7RightsRecordResult(row, review_case, False)

    @staticmethod
    async def _validate_rights_predecessor(
        session: AsyncSession,
        source_id: UUID,
        command: R7RightsDispositionCommand,
    ) -> None:
        if command.version_number == 1:
            if command.supersedes_id is not None:
                raise R7Conflict("rights_predecessor_invalid")
            return
        predecessor = (
            await session.scalar(
                select(R7RightsDisposition)
                .where(R7RightsDisposition.id == command.supersedes_id)
                .with_for_update()
            )
            if command.supersedes_id is not None
            else None
        )
        if (
            predecessor is None
            or predecessor.source_reference_version_id != source_id
            or predecessor.version_number + 1 != command.version_number
            or await session.scalar(
                select(func.count())
                .select_from(R7RightsDisposition)
                .where(R7RightsDisposition.supersedes_id == predecessor.id)
            )
        ):
            raise R7Conflict("rights_predecessor_invalid")

    @staticmethod
    async def _open_legal_review(
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        source: R7SourceReferenceVersion,
        rights: R7RightsDisposition,
        issue_codes: tuple[str, ...],
        idempotency_key: UUID,
        audit_correlation_id: UUID,
    ) -> R7LegalReviewCase:
        issues = _bounded_codes(list(issue_codes), code="legal_review_issues_invalid")
        request_fingerprint = canonical_sha256(
            {
                "issues": list(issues),
                "policy_version": R7_RIGHTS_POLICY_VERSION,
                "reference_fingerprint": source.reference_record_checksum.hex(),
                "rights_fingerprint": rights.disposition_fingerprint.hex(),
                "rights_id": str(rights.id),
            }
        )
        values = {
            "id": uuid5(_R7E_NAMESPACE, f"legal-review:{idempotency_key}"),
            "schema_version": 1,
            "job_id": source.job_id,
            "subject_identity_version_id": source.subject_identity_version_id,
            "source_reference_version_id": source.id,
            "rights_disposition_id": rights.id,
            "reference_fingerprint": source.reference_record_checksum,
            "rights_fingerprint": rights.disposition_fingerprint,
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "issue_codes_json": list(issues),
            "idempotency_key": idempotency_key,
            "request_fingerprint": request_fingerprint,
            "state": "open",
            "created_by_actor_id": actor.id,
            "audit_correlation_id": audit_correlation_id,
        }
        created = (
            await session.execute(
                insert(R7LegalReviewCase)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["idempotency_key"])
                .returning(R7LegalReviewCase.id)
            )
        ).scalar_one_or_none()
        row = await session.scalar(
            select(R7LegalReviewCase).where(R7LegalReviewCase.idempotency_key == idempotency_key)
        )
        if row is None or any(getattr(row, key) != value for key, value in values.items()):
            raise R7Conflict("legal_review_idempotency_conflict")
        del created
        return row

    async def legal_review_queue(
        self,
        session: AsyncSession,
        *,
        viewer_user_id: UUID,
        job_id: UUID,
    ) -> tuple[R7LegalReviewProjection, ...]:
        viewer = await session.get(User, viewer_user_id)
        job = await session.get(R7MediaRecoveryJob, job_id)
        if (
            viewer is None
            or viewer.status != UserStatus.ACTIVE
            or not (viewer.is_owner_admin or viewer.is_catalogue_reviewer)
            or job is None
            or (viewer.is_owner_admin and viewer.id != job.authorized_owner_user_id)
        ):
            raise R7AuthorityDenied("legal_review_queue_denied")
        rows = list(
            await session.scalars(
                select(R7LegalReviewCase)
                .where(R7LegalReviewCase.job_id == job_id, R7LegalReviewCase.state == "open")
                .order_by(R7LegalReviewCase.created_at, R7LegalReviewCase.id)
                .limit(100)
            )
        )
        return tuple(
            R7LegalReviewProjection(
                case_id=f"case_{row.id.hex}",
                state=row.state,
                issue_codes=tuple(row.issue_codes_json),
                policy_version=row.policy_version,
            )
            for row in rows
        )


def _canonical_reference_checksum_from_row(source: R7SourceReferenceVersion) -> bytes:
    if source.schema_version < 2 or source.policy_version != R7_RIGHTS_POLICY_VERSION:
        raise R7EligibilityError("rights_not_eligible")
    return canonical_r7e_reference_checksum(
        job_id=source.job_id,
        subject_identity_version_id=source.subject_identity_version_id,
        reference_key=source.reference_key,
        source_identifier=source.source_identifier,
        canonical_source_identifier=source.canonical_source_identifier or "",
        source_type=source.source_type,
        source_role=source.source_role,
        author_publisher=source.author_publisher,
        accessed_on=source.accessed_on,
        rights_metadata=source.rights_metadata_json,
        restrictions=source.restrictions_json,
        version=source.version_number,
        policy_version=source.policy_version,
        retained_asset_checksum=source.retained_asset_checksum,
        retention_permission_reference=source.retention_permission_reference,
    )


def _canonical_disposition_fingerprint_from_row(
    source: R7SourceReferenceVersion, rights: R7RightsDisposition
) -> bytes:
    if (
        rights.policy_version != R7_RIGHTS_POLICY_VERSION
        or rights.source_reference_checksum is None
        or rights.licence_policy_identifier is None
        or rights.attribution_required is None
        or rights.transformation_use is None
        or rights.decision_capability is None
    ):
        raise R7EligibilityError("rights_not_eligible")
    return canonical_r7e_disposition_fingerprint(
        source_reference_id=source.id,
        source_reference_checksum=rights.source_reference_checksum,
        version=rights.version_number,
        disposition=rights.disposition,
        restrictions=tuple(rights.restrictions_json),
        licence_policy_identifier=rights.licence_policy_identifier,
        attribution_required=rights.attribution_required,
        attribution_text=rights.attribution_text,
        transformation_use=rights.transformation_use,
        decision_authority=rights.decision_authority,
        decision_capability=rights.decision_capability,
        decision_reference=rights.decision_reference,
        decided_at=rights.decided_at,
        policy_version=rights.policy_version,
    )


async def validate_r7_packet_eligibility(
    session: AsyncSession,
    *,
    job_id: UUID,
    packet_id: UUID,
    require_current_job: bool = True,
    technical_qa_result_id: UUID | None = None,
    factual_visual_qa_result_id: UUID | None = None,
    external_result_id: UUID | None = None,
    lock: bool = False,
) -> R7PacketEligibility:
    """Recompute one exact graph used by R7D and R7C; no state is inferred."""

    statement = select(R7MediaRecoveryJob).where(R7MediaRecoveryJob.id == job_id)
    if lock:
        statement = statement.with_for_update()
    job = await session.scalar(statement.execution_options(populate_existing=True))
    if job is None or require_current_job and job.state != "running":
        raise R7EligibilityError("parent_job_phase_denied")
    owner = await session.get(User, job.authorized_owner_user_id, with_for_update=lock)
    item = await session.get(CatalogueItem, job.catalogue_item_id, with_for_update=lock)
    if (
        owner is None
        or owner.status != UserStatus.ACTIVE
        or not owner.is_owner_admin
        or item is None
        or item.merged_into_id is not None
        or (require_current_job and item.editorial_state == "deleted")
        or item_facts_fingerprint(item) != job.expected_item_facts_fingerprint
    ):
        raise R7EligibilityError("resource_scope_denied")
    packet = await session.get(R7GenerationPacket, packet_id, with_for_update=lock)
    subject = (
        await session.get(
            R7SubjectIdentityVersion,
            packet.subject_identity_version_id,
            with_for_update=lock,
        )
        if packet is not None
        else None
    )
    if (
        packet is None
        or subject is None
        or packet.job_id != job.id
        or subject.job_id != job.id
        or subject.catalogue_item_id != item.id
        or subject.facts_fingerprint != job.expected_item_facts_fingerprint
        or packet.assembly_state != "sealed"
        or not packet.sanitized_for_provider
        or packet.reference_set_fingerprint is None
        or packet.packet_checksum != canonical_sha256(packet.packet_json)
        or not packet.transformation_description.strip()
        or _contains_private_key(packet.packet_json)
    ):
        raise R7EligibilityError("packet_not_eligible")
    instructions = packet.packet_json.get("rendering_instructions")
    output_constraints = packet.packet_json.get("output_constraints")
    if not isinstance(instructions, dict) or packet.instruction_checksum != canonical_sha256(
        instructions
    ):
        raise R7EligibilityError("packet_instruction_mismatch")
    packet_output_constraints(output_constraints)
    if await session.scalar(
        select(func.count())
        .select_from(R7GenerationPacket)
        .where(R7GenerationPacket.supersedes_id == packet.id)
    ) or await session.scalar(
        select(func.count())
        .select_from(R7SubjectIdentityVersion)
        .where(R7SubjectIdentityVersion.supersedes_id == subject.id)
    ):
        raise R7EligibilityError("packet_not_current")
    seal_actor = await session.get(R7OperationActor, packet.sealed_by_actor_id)
    if (
        seal_actor is None
        or seal_actor.actor_kind != R7ActorKind.USER
        or seal_actor.authority_kind != R7AuthorityKind.OWNER
        or seal_actor.user_id != job.authorized_owner_user_id
        or seal_actor.operation_kind != R7OperationKind.PACKET_RECORD
        or packet.seal_audit_correlation_id is None
    ):
        raise R7EligibilityError("packet_seal_invalid")
    try:
        validate_packet_evidence_binding(
            packet=packet,
            subject_id=subject.id,
            subject_identity_fingerprint=subject.identity_fingerprint,
            subject_facts=subject.identity_json,
            expected_item_facts_fingerprint=job.expected_item_facts_fingerprint,
            authorized_owner_user_id=job.authorized_owner_user_id,
        )
    except R7Conflict as exc:
        raise R7EligibilityError("packet_evidence_invalid") from exc
    refs = list(
        (
            await session.execute(
                select(
                    R7GenerationPacketReference.ordinal,
                    R7SourceReferenceVersion,
                    R7RightsDisposition,
                )
                .join(
                    R7SourceReferenceVersion,
                    R7SourceReferenceVersion.id
                    == R7GenerationPacketReference.source_reference_version_id,
                )
                .join(
                    R7RightsDisposition,
                    R7RightsDisposition.id == R7GenerationPacketReference.rights_disposition_id,
                )
                .where(R7GenerationPacketReference.packet_id == packet.id)
                .order_by(R7GenerationPacketReference.ordinal)
            )
        ).all()
    )
    if packet.evidence_mode == R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING and not refs:
        raise R7EligibilityError("rights_not_eligible")
    if packet.evidence_mode != R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING and refs:
        raise R7EligibilityError("packet_evidence_invalid")
    fingerprint_rows: list[tuple[int, UUID, bytes, UUID, bytes]] = []
    for ordinal, source, rights in refs:
        if (
            source.job_id != job.id
            or source.subject_identity_version_id != subject.id
            or source.source_role != "generation_input"
            or source.canonical_source_identifier
            != _canonical_source_identifier(source.source_identifier, source.source_type)
            or rights.source_reference_version_id != source.id
            or rights.source_reference_checksum != source.reference_record_checksum
            or rights.decision_authority != "owner"
            or rights.decision_authority_user_id != job.authorized_owner_user_id
            or rights.decision_capability != R7_OWNER_POLICY_CAPABILITY
        ):
            raise R7EligibilityError("rights_not_eligible")
        if _canonical_reference_checksum_from_row(source) != source.reference_record_checksum:
            raise R7EligibilityError("reference_checksum_mismatch")
        if (
            _canonical_disposition_fingerprint_from_row(source, rights)
            != rights.disposition_fingerprint
        ):
            raise R7EligibilityError("rights_fingerprint_mismatch")
        decision = evaluate_rights_policy(
            R7RightsPolicyInput(
                disposition=rights.disposition,
                licence_policy_identifier=rights.licence_policy_identifier or "",
                attribution_required=bool(rights.attribution_required),
                attribution_text=rights.attribution_text,
                transformation_use=rights.transformation_use or "",
                restrictions=tuple(rights.restrictions_json),
            )
        )
        if not decision.eligible:
            raise R7EligibilityError("rights_not_eligible")
        if await session.scalar(
            select(func.count())
            .select_from(R7SourceReferenceVersion)
            .where(R7SourceReferenceVersion.supersedes_id == source.id)
        ) or await session.scalar(
            select(func.count())
            .select_from(R7RightsDisposition)
            .where(R7RightsDisposition.supersedes_id == rights.id)
        ):
            raise R7EligibilityError("rights_not_eligible")
        if await session.scalar(
            select(func.count())
            .select_from(R7LegalReviewCase)
            .where(
                R7LegalReviewCase.source_reference_version_id == source.id,
                R7LegalReviewCase.rights_disposition_id == rights.id,
                R7LegalReviewCase.reference_fingerprint == source.reference_record_checksum,
                R7LegalReviewCase.rights_fingerprint == rights.disposition_fingerprint,
                R7LegalReviewCase.state == "open",
            )
        ):
            raise R7EligibilityError("legal_review_blocking")
        fingerprint_rows.append(
            (
                ordinal,
                source.id,
                source.reference_record_checksum,
                rights.id,
                rights.disposition_fingerprint,
            )
        )
    try:
        current_rights_fingerprint = canonical_packet_evidence_fingerprint(
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            platform_reference_pixels_supplied=packet.platform_reference_pixels_supplied,
            owner_external_reference_use_declared=packet.owner_external_reference_use_declared,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
            owner_reference_attestation_fingerprint=(
                packet.owner_reference_attestation_fingerprint
            ),
            membership_rows=fingerprint_rows,
        )
    except R7Conflict as exc:
        raise R7EligibilityError("packet_evidence_invalid") from exc
    if current_rights_fingerprint != packet.reference_set_fingerprint:
        raise R7EligibilityError("packet_reference_fingerprint_mismatch")
    reference_rows = tuple((ordinal, source, rights) for ordinal, source, rights in refs)
    public_attribution = project_r7_public_attribution(
        reference_rows=reference_rows,
        rights_set_fingerprint=current_rights_fingerprint,
    )
    technical: R7TechnicalQaResult | None = None
    factual: R7FactualVisualQaResult | None = None
    qa_ids = (technical_qa_result_id, factual_visual_qa_result_id, external_result_id)
    if any(value is not None for value in qa_ids):
        if any(value is None for value in qa_ids):
            raise R7EligibilityError("qa_scope_invalid")
        technical = await session.get(
            R7TechnicalQaResult, cast(UUID, technical_qa_result_id), with_for_update=lock
        )
        factual = await session.get(
            R7FactualVisualQaResult,
            cast(UUID, factual_visual_qa_result_id),
            with_for_update=lock,
        )
        result = await session.get(
            R7ExternalResultReceipt, cast(UUID, external_result_id), with_for_update=lock
        )
        await _validate_current_qa(session, job, subject, packet, result, technical, factual)
    return R7PacketEligibility(
        job,
        item,
        subject,
        packet,
        reference_rows,
        public_attribution,
        technical,
        factual,
    )


async def _validate_current_qa(
    session: AsyncSession,
    job: R7MediaRecoveryJob,
    subject: R7SubjectIdentityVersion,
    packet: R7GenerationPacket,
    result: R7ExternalResultReceipt | None,
    technical: R7TechnicalQaResult | None,
    factual: R7FactualVisualQaResult | None,
) -> None:
    constraints = packet_output_constraints(packet.packet_json.get("output_constraints"))
    if (
        result is None
        or technical is None
        or factual is None
        or result.job_id != job.id
        or result.state != "accepted_for_qa"
        or technical.job_id != job.id
        or technical.external_result_id != result.id
        or technical.generation_packet_id != packet.id
        or technical.result_checksum != result.output_checksum
        or technical.packet_checksum != packet.packet_checksum
        or technical.instruction_checksum != packet.instruction_checksum
        or technical.reference_set_fingerprint != packet.reference_set_fingerprint
        or technical.output_constraints_fingerprint != canonical_sha256(constraints)
        or technical.byte_size != result.byte_size
        or technical.media_type != result.media_type
        or technical.width != result.width
        or technical.height != result.height
        or technical.policy_version != R7_RIGHTS_POLICY_VERSION
        or technical.outcome != "pass"
        or factual.job_id != job.id
        or factual.subject_identity_version_id != subject.id
        or factual.generation_packet_id != packet.id
        or factual.external_result_id != result.id
        or factual.subject_fingerprint != subject.identity_fingerprint
        or factual.packet_checksum != packet.packet_checksum
        or factual.instruction_checksum != packet.instruction_checksum
        or factual.reference_set_fingerprint != packet.reference_set_fingerprint
        or factual.result_checksum != result.output_checksum
        or factual.policy_version != R7_RIGHTS_POLICY_VERSION
        or factual.ruleset_version != R7_FACTUAL_QA_RULESET_VERSION
        or factual.outcome != "pass"
    ):
        raise R7EligibilityError("qa_not_eligible")
    if validate_packet_output_facts(
        constraints,
        byte_size=result.byte_size,
        media_type=result.media_type,
        width=result.width,
        height=result.height,
    ):
        raise R7EligibilityError("qa_not_eligible")
    if await session.scalar(
        select(func.count())
        .select_from(R7TechnicalQaResult)
        .where(R7TechnicalQaResult.supersedes_id == technical.id)
    ) or await session.scalar(
        select(func.count())
        .select_from(R7FactualVisualQaResult)
        .where(R7FactualVisualQaResult.supersedes_id == factual.id)
    ):
        raise R7EligibilityError("qa_not_current")
    expected_technical_evidence = canonical_sha256(
        {
            "byte_size": technical.byte_size,
            "checks": technical.checks_json,
            "height": technical.height,
            "instruction_checksum": technical.instruction_checksum.hex(),
            "media_type": technical.media_type,
            "outcome": technical.outcome,
            "output_constraints_fingerprint": technical.output_constraints_fingerprint.hex(),
            "packet_checksum": technical.packet_checksum.hex(),
            "policy_version": technical.policy_version,
            "reference_set_fingerprint": cast(bytes, technical.reference_set_fingerprint).hex(),
            "result_checksum": technical.result_checksum.hex(),
            "ruleset_version": technical.ruleset_version,
            "run_number": technical.run_number,
            "tool_version": technical.tool_version,
            "width": technical.width,
        }
    )
    if technical.evidence_checksum != expected_technical_evidence:
        raise R7EligibilityError("qa_evidence_checksum_mismatch")
    normalized_findings = validate_factual_findings(factual.findings_json)
    if factual_findings_outcome(normalized_findings) != factual.outcome:
        raise R7EligibilityError("qa_not_eligible")
    expected_factual_evidence = canonical_sha256(
        {
            "evidence_mode": factual.evidence_mode,
            "findings": list(normalized_findings),
            "instruction_checksum": factual.instruction_checksum.hex(),
            "model_version": factual.model_version,
            "operator_evidence_reference": factual.operator_evidence_reference,
            "outcome": factual.outcome,
            "packet_checksum": factual.packet_checksum.hex(),
            "policy_version": factual.policy_version,
            "reference_set_fingerprint": cast(bytes, factual.reference_set_fingerprint).hex(),
            "result_checksum": factual.result_checksum.hex(),
            "ruleset_version": factual.ruleset_version,
            "run_number": factual.run_number,
            "subject_fingerprint": factual.subject_fingerprint.hex(),
            "tool_version": factual.tool_version,
        }
    )
    if factual.evidence_checksum != expected_factual_evidence:
        raise R7EligibilityError("qa_evidence_checksum_mismatch")


class R7QaService:
    """Bounded local QA recorder; it never calls a provider or creates CatalogueMedia."""

    def __init__(
        self,
        storage: ObjectStorage,
        settings: Settings,
        repository: R7FoundationRepository | None = None,
    ) -> None:
        self.storage = storage
        self.settings = settings
        self.repository = repository or R7FoundationRepository()

    async def _worker(
        self,
        session: AsyncSession,
        actor: R7OperationActor,
        operation: R7OperationKind,
        job_id: UUID,
        resource_id: UUID,
        audit_correlation_id: UUID,
    ) -> None:
        principal = await self.repository.principal(session, actor)
        self.repository.policy.authorize_evidence(
            principal,
            R7EvidenceWriteRequest(
                operation_kind=operation,
                job_id=job_id,
                resource_id=resource_id,
                request_fingerprint=canonical_sha256(
                    {
                        "audit_correlation_id": str(audit_correlation_id),
                        "operation": operation,
                        "resource_id": str(resource_id),
                    }
                ),
                authorization_reference="r7e-bounded-qa",
                audit_correlation_id=audit_correlation_id,
            ),
        )
        if (
            principal.actor_kind != R7ActorKind.WORKER
            or principal.authority_kind != R7AuthorityKind.BOUNDED_WORKER
            or principal.non_user_identity != "r7-ingress-worker"
        ):
            raise R7AuthorityDenied("qa_worker_required")

    async def record_technical_qa(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        command: R7TechnicalQaCommand,
    ) -> R7TechnicalQaResult:
        await self._worker(
            session,
            actor,
            R7OperationKind.TECHNICAL_QA_RECORD,
            command.job_id,
            command.external_result_id,
            command.audit_correlation_id,
        )
        context = await validate_r7_packet_eligibility(
            session,
            job_id=command.job_id,
            packet_id=command.generation_packet_id,
            lock=True,
        )
        result = await session.get(
            R7ExternalResultReceipt, command.external_result_id, with_for_update=True
        )
        attempt = await session.get(R7RenderAttempt, command.attempt_id, with_for_update=True)
        if (
            result is None
            or attempt is None
            or context.subject.id != command.subject_identity_version_id
            or attempt.id != result.attempt_id
            or attempt.job_id != context.job.id
            or attempt.generation_packet_id != context.packet.id
            or attempt.state != R7AttemptState.QA_PENDING
            or result.job_id != context.job.id
            or result.state != "accepted_for_qa"
            or command.run_number < 1
        ):
            raise R7EligibilityError("qa_scope_invalid")
        await self._validate_qa_predecessor(
            session,
            model=R7TechnicalQaResult,
            result_id=result.id,
            run_number=command.run_number,
            supersedes_id=command.supersedes_id,
        )
        constraints = packet_output_constraints(
            context.packet.packet_json.get("output_constraints")
        )
        failures = list(
            validate_packet_output_facts(
                constraints,
                byte_size=result.byte_size,
                media_type=result.media_type,
                width=result.width,
                height=result.height,
            )
        )
        body: bytes | None = None
        key = _temporary_result_key(context.job.id, result.id)
        try:
            metadata = await self.storage.head(key=key)
        except (StorageNotFound, StorageError) as exc:
            raise R7EligibilityError("result_storage_unavailable") from exc
        if metadata.byte_size != result.byte_size:
            failures.append("stored_size_mismatch")
        if metadata.byte_size > cast(int, constraints["max_bytes"]):
            failures.append("packet_max_bytes_exceeded")
        else:
            try:
                body = await self.storage.get(key=key)
            except (StorageNotFound, StorageError) as exc:
                raise R7EligibilityError("result_storage_unavailable") from exc
        if body is not None:
            try:
                raster = inspect_raster_bytes(body, claimed_media_type=result.media_type)
            except R7EligibilityError as exc:
                failures.append(exc.code)
            else:
                if raster.checksum != result.output_checksum:
                    failures.append("stored_checksum_mismatch")
                if (
                    raster.byte_size != result.byte_size
                    or raster.width != result.width
                    or raster.height != result.height
                ):
                    failures.append("stored_result_facts_mismatch")
                failures.extend(
                    validate_packet_output_facts(
                        constraints,
                        byte_size=raster.byte_size,
                        media_type=raster.media_type,
                        width=raster.width,
                        height=raster.height,
                    )
                )
        checks = _technical_checks(tuple(failures))
        outcome = "fail" if failures else "pass"
        evidence = {
            "byte_size": result.byte_size,
            "checks": list(checks),
            "height": result.height,
            "instruction_checksum": context.packet.instruction_checksum.hex(),
            "media_type": result.media_type,
            "outcome": outcome,
            "output_constraints_fingerprint": canonical_sha256(constraints).hex(),
            "packet_checksum": context.packet.packet_checksum.hex(),
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "reference_set_fingerprint": cast(
                bytes, context.packet.reference_set_fingerprint
            ).hex(),
            "result_checksum": result.output_checksum.hex(),
            "ruleset_version": R7_TECHNICAL_QA_RULESET_VERSION,
            "run_number": command.run_number,
            "tool_version": R7_QA_TOOL_VERSION,
            "width": result.width,
        }
        row = R7TechnicalQaResult(
            job_id=context.job.id,
            external_result_id=result.id,
            generation_packet_id=context.packet.id,
            supersedes_id=command.supersedes_id,
            result_checksum=result.output_checksum,
            packet_checksum=context.packet.packet_checksum,
            instruction_checksum=context.packet.instruction_checksum,
            reference_set_fingerprint=context.packet.reference_set_fingerprint,
            output_constraints_fingerprint=canonical_sha256(constraints),
            byte_size=result.byte_size,
            media_type=result.media_type,
            width=result.width,
            height=result.height,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            run_number=command.run_number,
            ruleset_version=R7_TECHNICAL_QA_RULESET_VERSION,
            tool_version=R7_QA_TOOL_VERSION,
            outcome=outcome,
            evidence_checksum=canonical_sha256(evidence),
            checks_json=list(checks),
            created_by_actor_id=actor.id,
            audit_correlation_id=command.audit_correlation_id,
        )
        session.add(row)
        await session.flush([row])
        return row

    async def record_factual_qa(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        command: R7FactualQaCommand,
    ) -> R7FactualVisualQaResult:
        await self._worker(
            session,
            actor,
            R7OperationKind.FACTUAL_QA_RECORD,
            command.job_id,
            command.external_result_id,
            command.audit_correlation_id,
        )
        context = await validate_r7_packet_eligibility(
            session,
            job_id=command.job_id,
            packet_id=command.generation_packet_id,
            lock=True,
        )
        result = await session.get(
            R7ExternalResultReceipt, command.external_result_id, with_for_update=True
        )
        if (
            result is None
            or result.job_id != context.job.id
            or result.state != "accepted_for_qa"
            or context.subject.id != command.subject_identity_version_id
            or command.run_number < 1
        ):
            raise R7EligibilityError("qa_scope_invalid")
        if command.evidence_mode == "deterministic_test_stub":
            if (
                self.settings.environment != RuntimeEnvironment.TEST
                or command.model_version != R7_TEST_STUB_MODEL_VERSION
                or command.operator_evidence_reference is not None
            ):
                raise R7AuthorityDenied("test_stub_environment_denied")
        elif command.evidence_mode == "protected_operator_evidence":
            _bounded_text(
                command.operator_evidence_reference,
                maximum=300,
                code="operator_evidence_reference_invalid",
            )
        else:
            raise R7Conflict("factual_evidence_mode_invalid")
        await self._validate_qa_predecessor(
            session,
            model=R7FactualVisualQaResult,
            result_id=result.id,
            run_number=command.run_number,
            supersedes_id=command.supersedes_id,
        )
        findings = validate_factual_findings(command.findings)
        outcome = factual_findings_outcome(findings)
        evidence = {
            "evidence_mode": command.evidence_mode,
            "findings": list(findings),
            "instruction_checksum": context.packet.instruction_checksum.hex(),
            "model_version": command.model_version,
            "operator_evidence_reference": command.operator_evidence_reference,
            "outcome": outcome,
            "packet_checksum": context.packet.packet_checksum.hex(),
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "reference_set_fingerprint": cast(
                bytes, context.packet.reference_set_fingerprint
            ).hex(),
            "result_checksum": result.output_checksum.hex(),
            "ruleset_version": R7_FACTUAL_QA_RULESET_VERSION,
            "run_number": command.run_number,
            "subject_fingerprint": context.subject.identity_fingerprint.hex(),
            "tool_version": R7_QA_TOOL_VERSION,
        }
        row = R7FactualVisualQaResult(
            job_id=context.job.id,
            subject_identity_version_id=context.subject.id,
            generation_packet_id=context.packet.id,
            external_result_id=result.id,
            supersedes_id=command.supersedes_id,
            subject_fingerprint=context.subject.identity_fingerprint,
            packet_checksum=context.packet.packet_checksum,
            instruction_checksum=context.packet.instruction_checksum,
            reference_set_fingerprint=context.packet.reference_set_fingerprint,
            result_checksum=result.output_checksum,
            ruleset_version=R7_FACTUAL_QA_RULESET_VERSION,
            model_version=command.model_version,
            tool_version=R7_QA_TOOL_VERSION,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            evidence_mode=command.evidence_mode,
            operator_evidence_reference=command.operator_evidence_reference,
            run_number=command.run_number,
            outcome=outcome,
            evidence_checksum=canonical_sha256(evidence),
            findings_json=list(findings),
            created_by_actor_id=actor.id,
            audit_correlation_id=command.audit_correlation_id,
        )
        session.add(row)
        await session.flush([row])
        return row

    @staticmethod
    async def _validate_qa_predecessor(
        session: AsyncSession,
        *,
        model: type[R7TechnicalQaResult] | type[R7FactualVisualQaResult],
        result_id: UUID,
        run_number: int,
        supersedes_id: UUID | None,
    ) -> None:
        if run_number == 1:
            if supersedes_id is not None:
                raise R7Conflict("qa_predecessor_invalid")
            return
        predecessor: R7TechnicalQaResult | R7FactualVisualQaResult | None
        if supersedes_id is None:
            predecessor = None
        elif model is R7TechnicalQaResult:
            predecessor = await session.get(
                R7TechnicalQaResult, supersedes_id, with_for_update=True
            )
        else:
            predecessor = await session.get(
                R7FactualVisualQaResult, supersedes_id, with_for_update=True
            )
        if (
            predecessor is None
            or predecessor.external_result_id != result_id
            or predecessor.run_number is None
            or predecessor.run_number + 1 != run_number
            or await session.scalar(
                select(func.count()).select_from(model).where(model.supersedes_id == predecessor.id)
            )
        ):
            raise R7Conflict("qa_predecessor_invalid")

    async def complete_attempt(
        self,
        session: AsyncSession,
        *,
        actor: R7OperationActor,
        command: R7CompleteAttemptCommand,
    ) -> R7RenderAttempt:
        attempt = await session.get(R7RenderAttempt, command.attempt_id, with_for_update=True)
        if (
            attempt is None
            or attempt.job_id != command.job_id
            or attempt.state != R7AttemptState.QA_PENDING
            or attempt.lock_version != command.expected_version
            or attempt.ordinal > attempt.attempt_ceiling
        ):
            raise R7Conflict("attempt_completion_stale")
        external_result = await session.get(
            R7ExternalResultReceipt,
            command.external_result_id,
            with_for_update=True,
        )
        if (
            external_result is None
            or external_result.job_id != attempt.job_id
            or external_result.attempt_id != attempt.id
        ):
            raise R7EligibilityError("attempt_result_scope_invalid")
        context = await validate_r7_packet_eligibility(
            session,
            job_id=command.job_id,
            packet_id=attempt.generation_packet_id,
            technical_qa_result_id=command.technical_qa_result_id,
            factual_visual_qa_result_id=command.factual_visual_qa_result_id,
            external_result_id=command.external_result_id,
            lock=True,
        )
        result = await self.repository.transition(
            session,
            actor=actor,
            request=R7OperationRequest(
                operation_kind=R7OperationKind.ATTEMPT_TRANSITION,
                job_id=context.job.id,
                resource_kind=R7ResourceKind.ATTEMPT,
                resource_id=attempt.id,
                expected_state=R7AttemptState.QA_PENDING,
                target_state=R7AttemptState.COMPLETED,
                expected_version=command.expected_version,
                idempotency_key=command.idempotency_key,
                request_fingerprint=canonical_sha256(
                    {
                        "attempt_id": str(attempt.id),
                        "external_result_id": str(command.external_result_id),
                        "factual_qa_result_id": str(command.factual_visual_qa_result_id),
                        "technical_qa_result_id": str(command.technical_qa_result_id),
                    }
                ),
                authorization_reference=context.job.authorization_reference,
                audit_correlation_id=command.audit_correlation_id,
            ),
        )
        return cast(R7RenderAttempt, result.resource)
