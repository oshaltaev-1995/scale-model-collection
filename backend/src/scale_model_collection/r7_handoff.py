"""Bounded provider-neutral R7 packet export and exact external-result ingress.

The module deliberately exposes no participant HTTP API and never calls an image generator.  Its
two adapters receive canonical provider bytes only.  PostgreSQL and private object storage remain
inside the application service/worker boundary.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Final, Protocol, cast
from uuid import UUID, uuid5

from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    JobStatus,
    User,
    UserStatus,
)
from scale_model_collection.r7_candidate_registration import (
    r7_temporary_receipt_fingerprint,
    r7_temporary_result_key,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityKind,
    R7ExternalResultQuarantineOutcome,
    R7ExternalResultState,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_json_bytes,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7ExternalResultReceipt,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_rights_qa import (
    R7EligibilityError,
    inspect_raster_bytes,
    packet_output_constraints,
    validate_packet_output_facts,
    validate_r7_packet_eligibility,
)
from scale_model_collection.security import decrypt_job_payload, encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

R7D_PROTOCOL_VERSION: Final = "r7d-handoff-v1"
R7D_EVIDENCE_PROTOCOL_VERSION: Final = "r7d-handoff-evidence-v1"
R7D_RESULT_JOB_KIND: Final = "r7_result_ingress"
R7D_INTERACTIVE_PROVIDER: Final = "interactive_file_v1"
R7D_STUB_PROVIDER: Final = "deterministic_stub_v1"
R7D_ALLOWED_PROVIDERS: Final = frozenset({R7D_INTERACTIVE_PROVIDER, R7D_STUB_PROVIDER})
R7D_ALLOWED_MEDIA_TYPES: Final = frozenset({"image/jpeg", "image/png", "image/webp"})
R7D_MAX_RESULT_BYTES: Final = 20_000_000
R7D_MAX_DIMENSION: Final = 8192
R7D_MIN_DIMENSION: Final = 16
R7D_MAX_BUNDLE_BYTES: Final = 65_536
R7D_MAX_INSTRUCTION_CHARS: Final = 20_000
R7D_MAX_NEGATIVE_CONSTRAINTS: Final = 50
R7_RECEIPT_KEY_VERSION: Final = "r7-receipt-hmac-v1"

_R7D_NAMESPACE: Final = UUID("34550f7d-cd90-526f-8654-475f04ec44e1")
_SUBJECT_FIELDS: Final = frozenset(
    {
        "canonical_name",
        "manufacturer",
        "series",
        "model_number",
        "scale",
        "colour",
        "modification",
        "production_year",
        "vehicle_type",
    }
)
_INSTRUCTION_FIELDS: Final = frozenset(
    {"instruction", "negative_constraints", "view", "background"}
)
_OUTPUT_FIELDS: Final = frozenset({"allowed_media_types", "max_bytes", "max_width", "max_height"})
_PACKET_FIELDS: Final = frozenset(
    {
        "content_kind",
        "prototype_granularity",
        "rendering_instructions",
        "output_constraints",
    }
)
_INGRESS_PAYLOAD_FIELDS: Final = frozenset(
    {
        "attempt_id",
        "byte_size",
        "external_result_id",
        "handoff_id",
        "height",
        "job_id",
        "media_type",
        "output_checksum",
        "provider_result_fingerprint",
        "request_idempotency_key",
        "width",
    }
)


class R7HandoffError(RuntimeError):
    """Sanitized fail-closed result for an internal R7D operation."""

    def __init__(self, code: str) -> None:
        if not code.replace("_", "").isalnum() or not code.islower() or len(code) > 80:
            raise ValueError("R7D error code is not sanitized")
        self.code = code
        super().__init__(code)


class R7TransientHandoffError(R7HandoffError):
    """Retryable storage/availability outcome; never includes provider detail."""


class R7LeaseLostError(R7HandoffError):
    """The shared background-job lease no longer owns the domain commit."""


@dataclass(frozen=True)
class R7ProviderExportInput:
    handoff_id: UUID
    attempt_id: UUID
    request_idempotency_key: UUID
    subject_facts: Mapping[str, object]
    content_kind: object
    prototype_granularity: object
    rendering_instructions: Mapping[str, object]
    packet_checksum: bytes
    reference_set_fingerprint: bytes | None
    instruction_checksum: bytes
    provider: str
    model: str
    model_version: str
    output_constraints: Mapping[str, object]
    deadline_at: datetime
    evidence_mode: str = R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING
    evidence_mode_version: int = 1
    factual_dossier_fingerprint: bytes | None = None
    owner_reference_attestation_fingerprint: bytes | None = None
    owner_reference_attestation: Mapping[str, object] | None = None


@dataclass(frozen=True)
class R7ProviderBundle:
    body: bytes
    checksum: bytes


@dataclass(frozen=True)
class R7AdapterDispatchReceipt:
    code: str
    fingerprint: bytes


@dataclass(frozen=True)
class R7AdapterAcknowledgement:
    fingerprint: bytes


@dataclass(frozen=True)
class R7ProviderResultEnvelope:
    body: bytes
    claimed_media_type: str
    provider_result_reference: str


@dataclass(frozen=True)
class R7AdapterParsedResult:
    raster: R7ValidatedRaster
    provider_reference_fingerprint: bytes


@dataclass(frozen=True)
class R7AdapterStatus:
    state: str
    reason_code: str | None


@dataclass(frozen=True)
class R7ValidatedRaster:
    checksum: bytes
    byte_size: int
    media_type: str
    width: int
    height: int


@dataclass(frozen=True)
class R7IngressIdentity:
    external_result_id: UUID
    background_job_id: UUID
    storage_key: str


@dataclass(frozen=True)
class R7HandoffCommand:
    job_id: UUID
    attempt_id: UUID
    handoff_id: UUID


@dataclass(frozen=True)
class R7ResultIngressCommand:
    job_id: UUID
    attempt_id: UUID
    handoff_id: UUID
    idempotency_key: UUID
    body: bytes
    claimed_media_type: str
    provider_result_reference: str


@dataclass(frozen=True)
class R7ResultFileIngressCommand:
    job_id: UUID
    attempt_id: UUID
    handoff_id: UUID
    idempotency_key: UUID
    input_path: Path
    claimed_media_type: str
    provider_result_reference: str


@dataclass(frozen=True)
class R7ActionResult:
    state: str
    replayed: bool


@dataclass(frozen=True)
class R7DispatchResult:
    bundle: R7ProviderBundle
    receipt: R7AdapterDispatchReceipt
    state: str
    replayed: bool


@dataclass(frozen=True)
class R7IngressQueued:
    external_result_id: UUID
    background_job_id: UUID
    storage_key: str
    checksum: bytes
    byte_size: int
    media_type: str
    width: int
    height: int


@dataclass(frozen=True)
class R7OperatorStatus:
    operation_id: UUID
    handoff_id: UUID
    state: str
    reason_code: str | None
    deadline_at: datetime
    attempt_number: int
    attempt_ceiling: int
    packet_checksum: bytes
    request_checksum: bytes
    result_checksum: bytes | None
    cleanup_required: bool


class R7ProviderAdapter(Protocol):
    """Narrow boundary: adapters receive no sessions, settings, storage, or authority."""

    def prepare_export(self, bundle: R7ProviderBundle) -> R7ProviderBundle: ...

    def dispatch(self, bundle: R7ProviderBundle) -> R7AdapterDispatchReceipt: ...

    def acknowledge(
        self, bundle: R7ProviderBundle, receipt: R7AdapterDispatchReceipt
    ) -> R7AdapterAcknowledgement: ...

    def parse_result(self, envelope: R7ProviderResultEnvelope) -> R7AdapterParsedResult: ...

    def status(self, *, state: str, reason_code: str | None) -> R7AdapterStatus: ...


class _ProviderAdapterBase:
    __slots__ = ()

    provider: str
    dispatch_code: str

    def prepare_export(self, bundle: R7ProviderBundle) -> R7ProviderBundle:
        if not bundle.body or len(bundle.body) > R7D_MAX_BUNDLE_BYTES:
            raise R7HandoffError("provider_bundle_limit_exceeded")
        if hashlib.sha256(bundle.body).digest() != bundle.checksum:
            raise R7HandoffError("provider_bundle_checksum_invalid")
        return bundle

    def dispatch(self, bundle: R7ProviderBundle) -> R7AdapterDispatchReceipt:
        prepared = self.prepare_export(bundle)
        return R7AdapterDispatchReceipt(
            code=self.dispatch_code,
            fingerprint=canonical_sha256(
                {
                    "adapter": self.provider,
                    "bundle_checksum": prepared.checksum.hex(),
                    "protocol_version": R7D_PROTOCOL_VERSION,
                }
            ),
        )

    def acknowledge(
        self, bundle: R7ProviderBundle, receipt: R7AdapterDispatchReceipt
    ) -> R7AdapterAcknowledgement:
        expected = self.dispatch(bundle)
        if expected != receipt:
            raise R7HandoffError("handoff_receipt_mismatch")
        return R7AdapterAcknowledgement(
            fingerprint=canonical_sha256(
                {
                    "adapter": self.provider,
                    "bundle_checksum": bundle.checksum.hex(),
                    "dispatch_receipt": receipt.fingerprint.hex(),
                    "event": "acknowledged",
                    "protocol_version": R7D_PROTOCOL_VERSION,
                }
            )
        )

    def parse_result(self, envelope: R7ProviderResultEnvelope) -> R7AdapterParsedResult:
        reference = envelope.provider_result_reference.strip()
        if not reference or len(reference) > 500:
            raise R7HandoffError("result_request_invalid")
        return R7AdapterParsedResult(
            raster=validate_result_bytes(
                envelope.body,
                claimed_media_type=envelope.claimed_media_type,
            ),
            provider_reference_fingerprint=hashlib.sha256(reference.encode("utf-8")).digest(),
        )

    def status(self, *, state: str, reason_code: str | None) -> R7AdapterStatus:
        if (
            not state.replace("_", "").isalnum()
            or not state.islower()
            or len(state) > 80
            or (
                reason_code is not None
                and (
                    not reason_code.replace("_", "").isalnum()
                    or not reason_code.islower()
                    or len(reason_code) > 80
                )
            )
        ):
            raise R7HandoffError("operator_status_invalid")
        return R7AdapterStatus(state=state, reason_code=reason_code)


class InteractiveFileAdapter(_ProviderAdapterBase):
    __slots__ = ()
    provider = R7D_INTERACTIVE_PROVIDER
    dispatch_code = "operator_export_ready"


class DeterministicStubAdapter(_ProviderAdapterBase):
    """Pure deterministic CI adapter. It imports no socket/client/provider SDK."""

    __slots__ = ()
    provider = R7D_STUB_PROVIDER
    dispatch_code = "stub_dispatch_recorded"

    def render(self, bundle: R7ProviderBundle) -> bytes:
        colour = tuple(bundle.checksum[index] for index in range(3))
        image = Image.new("RGB", (120, 80), colour)
        output = BytesIO()
        image.save(output, format="PNG", compress_level=9)
        return output.getvalue()


def _require_nonzero_uuid(value: UUID) -> None:
    if value.int == 0:
        raise R7HandoffError("provider_bundle_schema_invalid")


def _require_digest(value: bytes) -> str:
    if len(value) != 32:
        raise R7HandoffError("provider_bundle_schema_invalid")
    return value.hex()


def _bounded_string(value: object, *, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise R7HandoffError("provider_bundle_schema_invalid")
    return value


def _subject_document(value: Mapping[str, object]) -> dict[str, str | int]:
    if not value or not set(value).issubset(_SUBJECT_FIELDS):
        raise R7HandoffError("provider_bundle_schema_invalid")
    result: dict[str, str | int] = {}
    for key, item in value.items():
        if isinstance(item, bool) or not isinstance(item, (str, int)):
            raise R7HandoffError("provider_bundle_schema_invalid")
        if isinstance(item, str):
            item = _bounded_string(item, maximum=500)
        result[key] = item
    if "canonical_name" not in result:
        raise R7HandoffError("provider_bundle_schema_invalid")
    return result


def _instruction_document(value: Mapping[str, object]) -> dict[str, object]:
    if not value or not set(value).issubset(_INSTRUCTION_FIELDS):
        raise R7HandoffError("provider_bundle_schema_invalid")
    instruction = value.get("instruction")
    if isinstance(instruction, str) and len(instruction) > R7D_MAX_INSTRUCTION_CHARS:
        raise R7HandoffError("provider_bundle_limit_exceeded")
    result: dict[str, object] = {
        "instruction": _bounded_string(instruction, maximum=R7D_MAX_INSTRUCTION_CHARS)
    }
    constraints = value.get("negative_constraints", [])
    if (
        not isinstance(constraints, list)
        or len(constraints) > R7D_MAX_NEGATIVE_CONSTRAINTS
        or any(
            not isinstance(item, str) or not item.strip() or len(item) > 500 for item in constraints
        )
    ):
        raise R7HandoffError("provider_bundle_schema_invalid")
    result["negative_constraints"] = list(constraints)
    for key in ("view", "background"):
        item = value.get(key)
        if item is not None:
            result[key] = _bounded_string(item, maximum=120)
    return result


def _output_document(value: Mapping[str, object]) -> dict[str, object]:
    if set(value) != _OUTPUT_FIELDS:
        raise R7HandoffError("provider_bundle_schema_invalid")
    media_types = value.get("allowed_media_types")
    if (
        not isinstance(media_types, list)
        or not media_types
        or len(media_types) > len(R7D_ALLOWED_MEDIA_TYPES)
        or any(
            not isinstance(item, str) or item not in R7D_ALLOWED_MEDIA_TYPES for item in media_types
        )
        or len(set(media_types)) != len(media_types)
    ):
        raise R7HandoffError("provider_bundle_schema_invalid")
    limits: dict[str, int] = {}
    maximums = {
        "max_bytes": R7D_MAX_RESULT_BYTES,
        "max_width": R7D_MAX_DIMENSION,
        "max_height": R7D_MAX_DIMENSION,
    }
    for key, maximum in maximums.items():
        item = value.get(key)
        if isinstance(item, bool) or not isinstance(item, int) or item < 1 or item > maximum:
            raise R7HandoffError("provider_bundle_schema_invalid")
        limits[key] = item
    return {"allowed_media_types": sorted(media_types), **limits}


def _utc_deadline(value: datetime) -> str:
    if value.tzinfo is None:
        raise R7HandoffError("provider_bundle_schema_invalid")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _owner_attestation_document(value: Mapping[str, object] | None) -> dict[str, object]:
    if value is None:
        raise R7HandoffError("provider_bundle_schema_invalid")
    if set(value) != {
        "catalogue_item_facts_fingerprint",
        "declarations",
        "factual_dossier_fingerprint",
        "owner_user_id",
        "packet_id",
        "reference_count",
        "scarce_evidence_basis",
        "schema_version",
        "subject_identity_version_id",
        "uncertainty_summary",
    }:
        raise R7HandoffError("provider_bundle_schema_invalid")
    declarations = value.get("declarations")
    if not isinstance(declarations, list) or any(
        not isinstance(item, str) for item in declarations
    ):
        raise R7HandoffError("provider_bundle_schema_invalid")
    reference_count = value.get("reference_count")
    schema_version = value.get("schema_version")
    if (
        isinstance(reference_count, bool)
        or not isinstance(reference_count, int)
        or reference_count not in {1, 2}
        or isinstance(schema_version, bool)
        or schema_version != 1
    ):
        raise R7HandoffError("provider_bundle_schema_invalid")
    return {
        "declarations": sorted(_bounded_string(item, maximum=100) for item in declarations),
        "reference_count": reference_count,
        "scarce_evidence_basis": _bounded_string(value.get("scarce_evidence_basis"), maximum=48),
        "schema_version": schema_version,
        "uncertainty_summary": _bounded_string(value.get("uncertainty_summary"), maximum=500),
    }


def _contains_external_reference_material(value: object) -> bool:
    if isinstance(value, Mapping):
        forbidden_keys = {
            "private_media",
            "reference_bytes",
            "retained_asset",
            "source_url",
            "storage_key",
        }
        return any(
            str(key).casefold() in forbidden_keys or _contains_external_reference_material(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_external_reference_material(item) for item in value)
    if isinstance(value, str):
        normalized = value.casefold()
        return any(
            marker in normalized
            for marker in ("data:image/", "file://", "http://", "https://", "s3://")
        )
    return False


def build_provider_bundle(value: R7ProviderExportInput) -> R7ProviderBundle:
    """Build the only provider-visible representation from a recursive positive schema."""

    _require_nonzero_uuid(value.handoff_id)
    _require_nonzero_uuid(value.attempt_id)
    _require_nonzero_uuid(value.request_idempotency_key)
    if value.reference_set_fingerprint is None:
        raise R7HandoffError("provider_bundle_schema_invalid")
    if value.provider not in R7D_ALLOWED_PROVIDERS:
        raise R7HandoffError("provider_not_allowed")
    content_kind = _bounded_string(value.content_kind, maximum=32)
    if content_kind != "prototype_illustration":
        raise R7HandoffError("provider_bundle_schema_invalid")
    granularity = _bounded_string(value.prototype_granularity, maximum=32)
    if granularity not in {"exact_modification", "base_vehicle", "vehicle_family"}:
        raise R7HandoffError("provider_bundle_schema_invalid")
    document: dict[str, object] = {
        "attempt_id": str(value.attempt_id),
        "content_kind": content_kind,
        "deadline": _utc_deadline(value.deadline_at),
        "handoff_id": str(value.handoff_id),
        "instruction_checksum": _require_digest(value.instruction_checksum),
        "model": _bounded_string(value.model, maximum=160),
        "model_version": _bounded_string(value.model_version, maximum=100),
        "output_constraints": _output_document(value.output_constraints),
        "packet_checksum": _require_digest(value.packet_checksum),
        "protocol_version": R7D_PROTOCOL_VERSION,
        "prototype_granularity": granularity,
        "provider": value.provider,
        "reference_set_fingerprint": _require_digest(value.reference_set_fingerprint),
        "rendering_instructions": _instruction_document(value.rendering_instructions),
        "request_idempotency_token": str(value.request_idempotency_key),
        "subject_facts": _subject_document(value.subject_facts),
    }
    if value.evidence_mode != R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
        if value.evidence_mode_version != 1 or value.factual_dossier_fingerprint is None:
            raise R7HandoffError("provider_bundle_schema_invalid")
        document["evidence_mode"] = value.evidence_mode
        document["evidence_mode_version"] = value.evidence_mode_version
        document["factual_dossier_fingerprint"] = _require_digest(value.factual_dossier_fingerprint)
        document["protocol_version"] = R7D_EVIDENCE_PROTOCOL_VERSION
        if value.evidence_mode == R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION:
            if (
                value.provider != R7D_INTERACTIVE_PROVIDER
                or value.owner_reference_attestation_fingerprint is None
            ):
                raise R7HandoffError("owner_guided_interactive_required")
            document["owner_reference_attestation"] = _owner_attestation_document(
                value.owner_reference_attestation
            )
            document["owner_reference_attestation_fingerprint"] = _require_digest(
                value.owner_reference_attestation_fingerprint
            )
        elif value.evidence_mode != R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY:
            raise R7HandoffError("provider_bundle_schema_invalid")
        if _contains_external_reference_material(document):
            raise R7HandoffError("provider_bundle_reference_material_denied")
    body = canonical_json_bytes(document)
    if len(body) > R7D_MAX_BUNDLE_BYTES:
        raise R7HandoffError("provider_bundle_limit_exceeded")
    return R7ProviderBundle(body=body, checksum=hashlib.sha256(body).digest())


def validate_result_bytes(body: bytes, *, claimed_media_type: str) -> R7ValidatedRaster:
    """Decode untrusted bytes and compute every authoritative result fact server-side."""

    try:
        facts = inspect_raster_bytes(body, claimed_media_type=claimed_media_type)
    except R7EligibilityError as exc:
        raise R7HandoffError(exc.code) from exc
    if facts.width < R7D_MIN_DIMENSION or facts.height < R7D_MIN_DIMENSION:
        raise R7HandoffError("result_dimensions_invalid")
    return R7ValidatedRaster(
        checksum=facts.checksum,
        byte_size=facts.byte_size,
        media_type=facts.media_type,
        width=facts.width,
        height=facts.height,
    )


def derive_ingress_identity(
    handoff_id: UUID, idempotency_key: UUID, *, job_id: UUID | None = None
) -> R7IngressIdentity:
    _require_nonzero_uuid(handoff_id)
    _require_nonzero_uuid(idempotency_key)
    external_result_id = uuid5(_R7D_NAMESPACE, f"result:{handoff_id}:{idempotency_key}")
    background_job_id = uuid5(_R7D_NAMESPACE, f"background-job:{handoff_id}:{idempotency_key}")
    # R7C owns this exact server-derived key contract. No provider or caller supplies it.
    return R7IngressIdentity(
        external_result_id=external_result_id,
        background_job_id=background_job_id,
        storage_key=r7_temporary_result_key(job_id or handoff_id, external_result_id),
    )


def operator_status_payload(status: R7OperatorStatus) -> dict[str, object]:
    return {
        "attempt_ceiling": status.attempt_ceiling,
        "attempt_number": status.attempt_number,
        "cleanup_required": status.cleanup_required,
        "deadline": _utc_deadline(status.deadline_at),
        "handoff_id": str(status.handoff_id),
        "operation_id": str(status.operation_id),
        "packet_checksum": _require_digest(status.packet_checksum),
        "reason_code": status.reason_code,
        "request_checksum": _require_digest(status.request_checksum),
        "result_checksum": (
            _require_digest(status.result_checksum) if status.result_checksum is not None else None
        ),
        "state": status.state,
    }


def _stable_uuid(value: str) -> UUID:
    return uuid5(_R7D_NAMESPACE, value)


def _service_actor_id(operation: R7OperationKind) -> UUID:
    identity = (
        "r7-ingress-worker" if operation == R7OperationKind.RESULT_TRANSITION else "r7-orchestrator"
    )
    return _stable_uuid(f"actor:{identity}:{operation}")


async def _ensure_actor(session: AsyncSession, operation: R7OperationKind) -> R7OperationActor:
    worker = operation == R7OperationKind.RESULT_TRANSITION
    actor_id = _service_actor_id(operation)
    values = {
        "id": actor_id,
        "schema_version": 1,
        "actor_kind": R7ActorKind.WORKER if worker else R7ActorKind.SERVICE,
        "authority_kind": (
            R7AuthorityKind.BOUNDED_WORKER if worker else R7AuthorityKind.BOUNDED_SERVICE
        ),
        "user_id": None,
        "non_user_identity": "r7-ingress-worker" if worker else "r7-orchestrator",
        "operation_kind": operation,
        "audit_correlation_id": _stable_uuid(f"actor-audit:{actor_id}"),
    }
    await session.execute(
        insert(R7OperationActor).values(**values).on_conflict_do_nothing(index_elements=["id"])
    )
    actor = await session.get(R7OperationActor, actor_id)
    if actor is None or any(getattr(actor, key) != value for key, value in values.items()):
        raise R7HandoffError("service_identity_invalid")
    return actor


@dataclass(frozen=True)
class _Context:
    job: R7MediaRecoveryJob
    item: CatalogueItem
    subject: R7SubjectIdentityVersion
    packet: R7GenerationPacket
    attempt: R7RenderAttempt
    handoff: R7RenderHandoff
    bundle: R7ProviderBundle


async def _context(
    session: AsyncSession,
    command: R7HandoffCommand,
    *,
    lock: bool,
    require_live_deadline: bool,
    require_running_parent: bool = True,
    now: datetime | None = None,
) -> _Context:
    identities = (command.job_id, command.attempt_id, command.handoff_id)
    if any(value.int == 0 for value in identities):
        raise R7HandoffError("resource_scope_denied")
    job_statement = select(R7MediaRecoveryJob).where(R7MediaRecoveryJob.id == command.job_id)
    if lock:
        job_statement = job_statement.with_for_update()
    job = await session.scalar(job_statement.execution_options(populate_existing=True))
    if job is None or (require_running_parent and job.state != R7JobState.RUNNING):
        raise R7HandoffError("parent_job_phase_denied")
    owner = await session.get(User, job.authorized_owner_user_id, with_for_update=lock)
    item = await session.get(CatalogueItem, job.catalogue_item_id, with_for_update=lock)
    if (
        owner is None
        or owner.status != UserStatus.ACTIVE
        or not owner.is_owner_admin
        or item is None
        or item.merged_into_id is not None
        or (require_running_parent and item.editorial_state == "deleted")
        or item_facts_fingerprint(item) != job.expected_item_facts_fingerprint
    ):
        raise R7HandoffError("resource_scope_denied")
    attempt = await session.get(R7RenderAttempt, command.attempt_id, with_for_update=lock)
    handoff = await session.get(R7RenderHandoff, command.handoff_id, with_for_update=lock)
    if (
        attempt is None
        or handoff is None
        or attempt.job_id != job.id
        or handoff.job_id != job.id
        or handoff.attempt_id != attempt.id
        or attempt.ordinal > attempt.attempt_ceiling
        or attempt.attempt_ceiling > job.attempt_ceiling
        or attempt.authorization_reference != job.authorization_reference
        or handoff.authorization_reference != job.authorization_reference
        or handoff.generation_packet_id != attempt.generation_packet_id
        or handoff.expected_packet_checksum != attempt.packet_checksum
    ):
        raise R7HandoffError("resource_scope_denied")
    packet = await session.get(
        R7GenerationPacket, handoff.generation_packet_id, with_for_update=lock
    )
    if packet is None:
        raise R7HandoffError("resource_scope_denied")
    subject = await session.get(
        R7SubjectIdentityVersion, packet.subject_identity_version_id, with_for_update=lock
    )
    if (
        subject is None
        or subject.job_id != job.id
        or subject.catalogue_item_id != item.id
        or subject.facts_fingerprint != job.expected_item_facts_fingerprint
        or packet.job_id != job.id
        or packet.assembly_state != "sealed"
        or not packet.sanitized_for_provider
        or packet.reference_set_fingerprint is None
        or packet.packet_checksum != attempt.packet_checksum
        or packet.packet_checksum != canonical_sha256(packet.packet_json)
        or set(packet.packet_json) != _PACKET_FIELDS
    ):
        raise R7HandoffError("packet_not_eligible")
    instructions = packet.packet_json.get("rendering_instructions")
    if not isinstance(instructions, dict) or packet.instruction_checksum != canonical_sha256(
        instructions
    ):
        raise R7HandoffError("packet_not_eligible")
    # Historical status/replay remains readable after a terminal parent. Every live export,
    # dispatch and ingress path uses the one shared R7E rights/provenance validator.
    if job.state == R7JobState.RUNNING:
        try:
            await validate_r7_packet_eligibility(
                session,
                job_id=job.id,
                packet_id=packet.id,
                lock=lock,
            )
        except R7EligibilityError as exc:
            raise R7HandoffError(exc.code) from exc
    if handoff.provider not in R7D_ALLOWED_PROVIDERS:
        raise R7HandoffError("provider_not_allowed")
    if (
        packet.evidence_mode == R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION
        and handoff.provider != R7D_INTERACTIVE_PROVIDER
    ):
        raise R7HandoffError("owner_guided_interactive_required")
    if (handoff.provider == R7D_INTERACTIVE_PROVIDER and handoff.handoff_mode != "interactive") or (
        handoff.provider == R7D_STUB_PROVIDER and handoff.handoff_mode != "external"
    ):
        raise R7HandoffError("provider_mode_invalid")
    current_time = (now or datetime.now(UTC)).astimezone(UTC)
    if require_live_deadline and handoff.deadline_at.astimezone(UTC) <= current_time:
        raise R7HandoffError("handoff_deadline_exceeded")
    bundle = build_provider_bundle(
        R7ProviderExportInput(
            handoff_id=handoff.id,
            attempt_id=attempt.id,
            request_idempotency_key=handoff.idempotency_key,
            subject_facts=subject.identity_json,
            content_kind=packet.packet_json["content_kind"],
            prototype_granularity=packet.packet_json["prototype_granularity"],
            rendering_instructions=cast(dict[str, object], instructions),
            packet_checksum=packet.packet_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            instruction_checksum=packet.instruction_checksum,
            provider=handoff.provider,
            model=handoff.model,
            model_version=handoff.model_version,
            output_constraints=cast(dict[str, object], packet.packet_json["output_constraints"]),
            deadline_at=handoff.deadline_at,
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
            owner_reference_attestation_fingerprint=(
                packet.owner_reference_attestation_fingerprint
            ),
            owner_reference_attestation=packet.owner_reference_attestation_json,
        )
    )
    if handoff.request_fingerprint != bundle.checksum:
        raise R7HandoffError("handoff_request_mismatch")
    return _Context(job, item, subject, packet, attempt, handoff, bundle)


def _adapter(provider: str) -> R7ProviderAdapter:
    if provider == R7D_INTERACTIVE_PROVIDER:
        return InteractiveFileAdapter()
    if provider == R7D_STUB_PROVIDER:
        return DeterministicStubAdapter()
    raise R7HandoffError("provider_not_allowed")


def _require_new_effect_context(context: _Context, *, now: datetime | None = None) -> None:
    """Reject a new effect while still allowing exact historical replay inspection."""

    if context.job.state != R7JobState.RUNNING:
        raise R7HandoffError("parent_job_phase_denied")
    if context.item.editorial_state == "deleted":
        raise R7HandoffError("resource_scope_denied")
    effective_now = (now or datetime.now(UTC)).astimezone(UTC)
    if context.handoff.deadline_at.astimezone(UTC) <= effective_now:
        raise R7HandoffError("handoff_deadline_exceeded")


def _transition_request(
    *,
    operation: R7OperationKind,
    job_id: UUID,
    resource_kind: R7ResourceKind,
    resource_id: UUID,
    expected_state: str,
    target_state: str,
    expected_version: int,
    authorization_reference: str,
    idempotency_label: str,
    request_value: object,
    failure_code: str | None = None,
    outcome: R7HandoffDispatchOutcome | R7ExternalResultQuarantineOutcome | None = None,
) -> R7OperationRequest:
    return R7OperationRequest(
        operation_kind=operation,
        job_id=job_id,
        resource_kind=resource_kind,
        resource_id=resource_id,
        expected_state=expected_state,
        target_state=target_state,
        expected_version=expected_version,
        idempotency_key=_stable_uuid(idempotency_label),
        request_fingerprint=canonical_sha256(request_value),
        authorization_reference=authorization_reference,
        audit_correlation_id=_stable_uuid(f"audit:{idempotency_label}"),
        failure_code=failure_code,
        outcome=outcome,
    )


class R7HandoffService:
    """Internal application service; it owns DB/storage boundaries, adapters do not."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        storage: ObjectStorage,
        settings: Settings,
    ) -> None:
        self._sessions = sessions
        self._storage = storage
        self._settings = settings
        self._repository = R7FoundationRepository()

    async def prepare_export(self, command: R7HandoffCommand) -> R7ProviderBundle:
        async with self._sessions() as session:
            context = await _context(session, command, lock=False, require_live_deadline=True)
            return _adapter(context.handoff.provider).prepare_export(context.bundle)

    async def dispatch(self, command: R7HandoffCommand) -> R7DispatchResult:
        async with self._sessions.begin() as session:
            context = await _context(
                session,
                command,
                lock=True,
                require_live_deadline=False,
                require_running_parent=False,
            )
            adapter = _adapter(context.handoff.provider)
            bundle = adapter.prepare_export(context.bundle)
            receipt = adapter.dispatch(bundle)
            if context.handoff.state in {
                R7HandoffState.DISPATCHED,
                R7HandoffState.ACKNOWLEDGED,
                R7HandoffState.RESULT_RECEIVED,
            }:
                if (
                    context.handoff.provider_receipt_fingerprint != receipt.fingerprint
                    or context.attempt.state
                    not in {
                        R7AttemptState.RENDERING,
                        R7AttemptState.RESULT_RECEIVED,
                        R7AttemptState.QA_PENDING,
                    }
                ):
                    raise R7HandoffError("idempotency_conflict")
                return R7DispatchResult(bundle, receipt, context.handoff.state, True)
            _require_new_effect_context(context)
            if (
                context.handoff.state != R7HandoffState.PREPARED
                or context.attempt.state != R7AttemptState.PREPARED
                or context.handoff.lock_version != 1
                or context.attempt.lock_version != 1
            ):
                raise R7HandoffError("handoff_state_invalid")
            attempt_actor = await _ensure_actor(session, R7OperationKind.ATTEMPT_TRANSITION)
            handoff_actor = await _ensure_actor(session, R7OperationKind.HANDOFF_TRANSITION)
            await self._repository.transition(
                session,
                actor=attempt_actor,
                request=_transition_request(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.ATTEMPT,
                    resource_id=context.attempt.id,
                    expected_state=R7AttemptState.PREPARED,
                    target_state=R7AttemptState.HANDOFF_PENDING,
                    expected_version=1,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"attempt:{context.attempt.id}:handoff-pending",
                    request_value={"bundle": context.bundle.checksum.hex()},
                ),
            )
            await self._repository.transition(
                session,
                actor=handoff_actor,
                request=_transition_request(
                    operation=R7OperationKind.HANDOFF_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.HANDOFF,
                    resource_id=context.handoff.id,
                    expected_state=R7HandoffState.PREPARED,
                    target_state=R7HandoffState.DISPATCHED,
                    expected_version=1,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"handoff:{context.handoff.id}:dispatched",
                    request_value={
                        "bundle": context.bundle.checksum.hex(),
                        "receipt": receipt.fingerprint.hex(),
                    },
                    outcome=R7HandoffDispatchOutcome(
                        provider_receipt_fingerprint=receipt.fingerprint
                    ),
                ),
            )
            await self._repository.transition(
                session,
                actor=attempt_actor,
                request=_transition_request(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.ATTEMPT,
                    resource_id=context.attempt.id,
                    expected_state=R7AttemptState.HANDOFF_PENDING,
                    target_state=R7AttemptState.RENDERING,
                    expected_version=2,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"attempt:{context.attempt.id}:rendering",
                    request_value={"handoff": str(context.handoff.id)},
                ),
            )
            return R7DispatchResult(bundle, receipt, R7HandoffState.DISPATCHED, False)

    async def acknowledge(self, command: R7HandoffCommand) -> R7ActionResult:
        async with self._sessions.begin() as session:
            context = await _context(
                session,
                command,
                lock=True,
                require_live_deadline=False,
                require_running_parent=False,
            )
            if context.handoff.state in {
                R7HandoffState.ACKNOWLEDGED,
                R7HandoffState.RESULT_RECEIVED,
            }:
                return R7ActionResult(context.handoff.state, True)
            _require_new_effect_context(context)
            if (
                context.handoff.state != R7HandoffState.DISPATCHED
                or context.attempt.state != R7AttemptState.RENDERING
                or context.handoff.lock_version != 2
            ):
                raise R7HandoffError("handoff_state_invalid")
            receipt_fingerprint = context.handoff.provider_receipt_fingerprint
            if receipt_fingerprint is None:
                raise R7HandoffError("handoff_receipt_missing")
            adapter = _adapter(context.handoff.provider)
            dispatch_receipt = adapter.dispatch(context.bundle)
            if dispatch_receipt.fingerprint != receipt_fingerprint:
                raise R7HandoffError("handoff_receipt_mismatch")
            acknowledgement = adapter.acknowledge(context.bundle, dispatch_receipt)
            actor = await _ensure_actor(session, R7OperationKind.HANDOFF_TRANSITION)
            await self._repository.transition(
                session,
                actor=actor,
                request=_transition_request(
                    operation=R7OperationKind.HANDOFF_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.HANDOFF,
                    resource_id=context.handoff.id,
                    expected_state=R7HandoffState.DISPATCHED,
                    target_state=R7HandoffState.ACKNOWLEDGED,
                    expected_version=2,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"handoff:{context.handoff.id}:acknowledged",
                    request_value={
                        "acknowledgement": acknowledgement.fingerprint.hex(),
                        "provider_receipt": receipt_fingerprint.hex(),
                    },
                ),
            )
            return R7ActionResult(R7HandoffState.ACKNOWLEDGED, False)

    async def timeout(
        self, command: R7HandoffCommand, *, now: datetime | None = None
    ) -> R7ActionResult:
        effective_now = (now or datetime.now(UTC)).astimezone(UTC)
        async with self._sessions.begin() as session:
            context = await _context(
                session,
                command,
                lock=True,
                require_live_deadline=False,
                require_running_parent=False,
            )
            if (
                context.handoff.state == R7HandoffState.TIMED_OUT
                and context.attempt.state == R7AttemptState.FAILED
            ):
                return R7ActionResult(R7HandoffState.TIMED_OUT, True)
            if context.job.state != R7JobState.RUNNING:
                raise R7HandoffError("parent_job_phase_denied")
            if context.handoff.deadline_at.astimezone(UTC) > effective_now:
                raise R7HandoffError("handoff_timeout_not_due")
            if (
                context.handoff.state
                not in {R7HandoffState.DISPATCHED, R7HandoffState.ACKNOWLEDGED}
                or context.attempt.state != R7AttemptState.RENDERING
            ):
                raise R7HandoffError("handoff_state_invalid")
            handoff_actor = await _ensure_actor(session, R7OperationKind.HANDOFF_TRANSITION)
            attempt_actor = await _ensure_actor(session, R7OperationKind.ATTEMPT_TRANSITION)
            await self._repository.transition(
                session,
                actor=handoff_actor,
                request=_transition_request(
                    operation=R7OperationKind.HANDOFF_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.HANDOFF,
                    resource_id=context.handoff.id,
                    expected_state=context.handoff.state,
                    target_state=R7HandoffState.TIMED_OUT,
                    expected_version=context.handoff.lock_version,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"handoff:{context.handoff.id}:timed-out",
                    request_value={"deadline": _utc_deadline(context.handoff.deadline_at)},
                    failure_code="handoff_deadline_exceeded",
                ),
            )
            await self._repository.transition(
                session,
                actor=attempt_actor,
                request=_transition_request(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.ATTEMPT,
                    resource_id=context.attempt.id,
                    expected_state=R7AttemptState.RENDERING,
                    target_state=R7AttemptState.FAILED,
                    expected_version=3,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"attempt:{context.attempt.id}:timeout-failed",
                    request_value={"handoff": str(context.handoff.id)},
                    failure_code="handoff_deadline_exceeded",
                ),
            )
            return R7ActionResult(R7HandoffState.TIMED_OUT, False)

    async def status(self, command: R7HandoffCommand) -> R7OperatorStatus:
        async with self._sessions() as session:
            context = await _context(
                session,
                command,
                lock=False,
                require_live_deadline=False,
                require_running_parent=False,
            )
            result = await session.scalar(
                select(R7ExternalResultReceipt)
                .where(
                    R7ExternalResultReceipt.job_id == context.job.id,
                    R7ExternalResultReceipt.attempt_id == context.attempt.id,
                    R7ExternalResultReceipt.handoff_id == context.handoff.id,
                )
                .order_by(
                    R7ExternalResultReceipt.received_at.desc(),
                    R7ExternalResultReceipt.id.desc(),
                )
                .limit(1)
            )
            job_prefix = f"r7-result-ingress:{context.handoff.id}:"
            background = await session.scalar(
                select(BackgroundJob)
                .where(
                    BackgroundJob.kind == R7D_RESULT_JOB_KIND,
                    BackgroundJob.idempotency_key.like(f"{job_prefix}%"),
                )
                .order_by(BackgroundJob.created_at.desc(), BackgroundJob.id.desc())
                .limit(1)
            )
            background_cancelled = (
                background is not None and background.provider_message_id == "r7-ingress-cancelled"
            )
            background_reason = (
                background.last_error_summary
                if background is not None
                and background.last_error_summary is not None
                and background.last_error_summary.replace("_", "").isalnum()
                and background.last_error_summary.islower()
                and len(background.last_error_summary) <= 80
                else None
            )
            if result is not None:
                state = result.state
            elif background_cancelled:
                state = (
                    R7HandoffState.TIMED_OUT
                    if context.handoff.state == R7HandoffState.TIMED_OUT
                    else R7HandoffState.CANCELLED
                )
            elif background is not None:
                state = f"ingress_{background.status}"
            else:
                state = context.handoff.state
            adapter_status = _adapter(context.handoff.provider).status(
                state=state,
                reason_code=background_reason or context.handoff.failure_code,
            )
            return R7OperatorStatus(
                operation_id=(
                    result.id
                    if result is not None
                    else background.id
                    if background is not None
                    else context.handoff.id
                ),
                handoff_id=context.handoff.id,
                state=adapter_status.state,
                reason_code=adapter_status.reason_code,
                deadline_at=context.handoff.deadline_at,
                attempt_number=context.attempt.ordinal,
                attempt_ceiling=context.attempt.attempt_ceiling,
                packet_checksum=context.packet.packet_checksum,
                request_checksum=context.bundle.checksum,
                result_checksum=result.output_checksum if result is not None else None,
                cleanup_required=background_reason == "result_cleanup_required",
            )

    async def enqueue_result(self, command: R7ResultIngressCommand) -> R7IngressQueued:
        if (
            command.idempotency_key.int == 0
            or not command.provider_result_reference.strip()
            or len(command.provider_result_reference) > 500
        ):
            raise R7HandoffError("result_request_invalid")
        identity = derive_ingress_identity(
            command.handoff_id, command.idempotency_key, job_id=command.job_id
        )
        async with self._sessions.begin() as session:
            context = await _context(
                session,
                R7HandoffCommand(command.job_id, command.attempt_id, command.handoff_id),
                lock=True,
                require_live_deadline=False,
                require_running_parent=False,
            )
            parsed = _adapter(context.handoff.provider).parse_result(
                R7ProviderResultEnvelope(
                    body=command.body,
                    claimed_media_type=command.claimed_media_type,
                    provider_result_reference=command.provider_result_reference,
                )
            )
            raster = parsed.raster
            packet_failures = validate_packet_output_facts(
                context.packet.packet_json.get("output_constraints"),
                byte_size=raster.byte_size,
                media_type=raster.media_type,
                width=raster.width,
                height=raster.height,
            )
            if packet_failures:
                raise R7HandoffError(packet_failures[0])
            payload = {
                "attempt_id": str(command.attempt_id),
                "byte_size": raster.byte_size,
                "external_result_id": str(identity.external_result_id),
                "handoff_id": str(command.handoff_id),
                "height": raster.height,
                "job_id": str(command.job_id),
                "media_type": raster.media_type,
                "output_checksum": raster.checksum.hex(),
                "provider_result_fingerprint": parsed.provider_reference_fingerprint.hex(),
                "request_idempotency_key": str(command.idempotency_key),
                "width": raster.width,
            }
            existing_result = await session.get(
                R7ExternalResultReceipt, identity.external_result_id
            )
            if existing_result is not None:
                if not _result_matches(existing_result, payload):
                    raise R7HandoffError("idempotency_conflict")
                return _queued(identity, raster)
            _require_new_effect_context(context)
            if (
                context.handoff.state
                not in {R7HandoffState.DISPATCHED, R7HandoffState.ACKNOWLEDGED}
                or context.attempt.state != R7AttemptState.RENDERING
            ):
                raise R7HandoffError("handoff_state_invalid")
            job_key = f"r7-result-ingress:{command.handoff_id}:{command.idempotency_key}"
            job_prefix = f"r7-result-ingress:{command.handoff_id}:"
            existing_jobs = list(
                await session.scalars(
                    select(BackgroundJob)
                    .where(
                        BackgroundJob.kind == R7D_RESULT_JOB_KIND,
                        BackgroundJob.idempotency_key.like(f"{job_prefix}%"),
                    )
                    .order_by(BackgroundJob.created_at, BackgroundJob.id)
                    .with_for_update()
                )
            )
            if any(row.idempotency_key != job_key for row in existing_jobs):
                raise R7HandoffError("result_ingress_already_queued")
            existing_job = next(
                (row for row in existing_jobs if row.idempotency_key == job_key), None
            )
            if existing_job is None:
                session.add(
                    BackgroundJob(
                        id=identity.background_job_id,
                        kind=R7D_RESULT_JOB_KIND,
                        payload_encrypted=encrypt_job_payload(
                            payload,
                            job_id=str(identity.background_job_id),
                            settings=self._settings,
                        ),
                        idempotency_key=job_key,
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=self._settings.worker_max_attempts,
                        run_after=utcnow(),
                    )
                )
            elif existing_job.id != identity.background_job_id:
                raise R7HandoffError("idempotency_conflict")
            elif existing_job.payload_encrypted is None:
                raise R7HandoffError("ingress_intent_terminal")
            else:
                try:
                    existing_payload = decrypt_job_payload(
                        existing_job.payload_encrypted,
                        job_id=str(existing_job.id),
                        settings=self._settings,
                    )
                except ValueError as exc:
                    raise R7HandoffError("ingress_intent_invalid") from exc
                if existing_payload != payload:
                    raise R7HandoffError("idempotency_conflict")
        try:
            existing_body = await self._storage.get(key=identity.storage_key)
        except StorageNotFound:
            try:
                await self._storage.put(
                    key=identity.storage_key,
                    body=command.body,
                    content_type=raster.media_type,
                )
            except StorageError as exc:
                raise R7TransientHandoffError("result_storage_unavailable") from exc
        except StorageError as exc:
            raise R7TransientHandoffError("result_storage_unavailable") from exc
        else:
            if existing_body != command.body:
                raise R7HandoffError("idempotency_conflict")

        try:
            async with self._sessions() as session:
                await _context(
                    session,
                    R7HandoffCommand(command.job_id, command.attempt_id, command.handoff_id),
                    lock=False,
                    require_live_deadline=True,
                )
        except R7HandoffError:
            try:
                await self._storage.delete(key=identity.storage_key)
            except StorageError as exc:
                raise R7HandoffError("result_cleanup_required") from exc
            raise
        return _queued(identity, raster)

    async def enqueue_result_file(self, command: R7ResultFileIngressCommand) -> R7IngressQueued:
        """Stat and bounded-read an interactive file before entering the byte API."""

        async with self._sessions() as session:
            context = await _context(
                session,
                R7HandoffCommand(command.job_id, command.attempt_id, command.handoff_id),
                lock=False,
                require_live_deadline=True,
            )
            constraints = packet_output_constraints(
                context.packet.packet_json.get("output_constraints")
            )
        try:
            size = await asyncio.to_thread(lambda: command.input_path.stat().st_size)
        except OSError as exc:
            raise R7HandoffError("operator_io_failed") from exc
        maximum = cast(int, constraints["max_bytes"])
        if size < 1 or size > maximum:
            raise R7HandoffError("packet_max_bytes_exceeded")

        def bounded_read() -> bytes:
            with command.input_path.open("rb") as handle:
                return handle.read(maximum + 1)

        try:
            body = await asyncio.to_thread(bounded_read)
        except OSError as exc:
            raise R7HandoffError("operator_io_failed") from exc
        if len(body) != size or len(body) > maximum:
            raise R7HandoffError("packet_max_bytes_exceeded")
        return await self.enqueue_result(
            R7ResultIngressCommand(
                job_id=command.job_id,
                attempt_id=command.attempt_id,
                handoff_id=command.handoff_id,
                idempotency_key=command.idempotency_key,
                body=body,
                claimed_media_type=command.claimed_media_type,
                provider_result_reference=command.provider_result_reference,
            )
        )


def _queued(identity: R7IngressIdentity, raster: R7ValidatedRaster) -> R7IngressQueued:
    return R7IngressQueued(
        identity.external_result_id,
        identity.background_job_id,
        identity.storage_key,
        raster.checksum,
        raster.byte_size,
        raster.media_type,
        raster.width,
        raster.height,
    )


def _parse_uuid(payload: Mapping[str, object], key: str) -> UUID:
    try:
        value = UUID(str(payload[key]))
    except (KeyError, TypeError, ValueError) as exc:
        raise R7HandoffError("ingress_intent_invalid") from exc
    if value.int == 0:
        raise R7HandoffError("ingress_intent_invalid")
    return value


def _parse_digest(payload: Mapping[str, object], key: str) -> bytes:
    value = payload.get(key)
    if not isinstance(value, str) or len(value) != 64 or value != value.lower():
        raise R7HandoffError("ingress_intent_invalid")
    try:
        decoded = bytes.fromhex(value)
    except ValueError as exc:
        raise R7HandoffError("ingress_intent_invalid") from exc
    if len(decoded) != 32:
        raise R7HandoffError("ingress_intent_invalid")
    return decoded


def _parse_positive_int(payload: Mapping[str, object], key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise R7HandoffError("ingress_intent_invalid")
    return value


def _result_matches(row: R7ExternalResultReceipt, payload: Mapping[str, object]) -> bool:
    return (
        row.job_id == _parse_uuid(payload, "job_id")
        and row.attempt_id == _parse_uuid(payload, "attempt_id")
        and row.handoff_id == _parse_uuid(payload, "handoff_id")
        and row.idempotency_key == _parse_uuid(payload, "request_idempotency_key")
        and row.output_checksum == _parse_digest(payload, "output_checksum")
        and row.byte_size == _parse_positive_int(payload, "byte_size")
        and row.media_type == payload.get("media_type")
        and row.width == _parse_positive_int(payload, "width")
        and row.height == _parse_positive_int(payload, "height")
        and row.provider_result_reference
        == f"sha256:{_parse_digest(payload, 'provider_result_fingerprint').hex()}"
    )


def _receipt_token(settings: Settings, payload: Mapping[str, object]) -> str:
    return r7d_temporary_receipt_token(
        settings,
        job_id=_parse_uuid(payload, "job_id"),
        handoff_id=_parse_uuid(payload, "handoff_id"),
        external_result_id=_parse_uuid(payload, "external_result_id"),
        output_checksum=_parse_digest(payload, "output_checksum"),
    )


def r7d_temporary_receipt_token(
    settings: Settings,
    *,
    job_id: UUID,
    handoff_id: UUID,
    external_result_id: UUID,
    output_checksum: bytes,
) -> str:
    """Recreate the protected internal token used by the separate explicit R7C command."""

    if any(value.int == 0 for value in (job_id, handoff_id, external_result_id)):
        raise R7HandoffError("receipt_identity_invalid")
    key = derive_r7_receipt_signing_key(settings)
    message = canonical_json_bytes(
        {
            "external_result_id": str(external_result_id),
            "handoff_id": str(handoff_id),
            "job_id": str(job_id),
            "output_checksum": _require_digest(output_checksum),
            "protocol": R7D_PROTOCOL_VERSION,
        }
    )
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def derive_r7_receipt_signing_key(settings: Settings) -> bytes:
    """Derive the versioned R7-only HMAC subkey without exposing either secret."""

    root = settings.email_payload_key.get_secret_value().encode("utf-8")
    if not root:
        raise R7HandoffError("receipt_signing_key_invalid")
    context = f"OMA VERSTAS:R7:receipt-signing:{R7_RECEIPT_KEY_VERSION}".encode()
    return hmac.new(root, context, hashlib.sha256).digest()


async def _lease_fenced_context(
    session: AsyncSession,
    command: R7HandoffCommand,
    *,
    background_job_id: UUID,
    worker_id: str,
    lease_token: UUID,
) -> tuple[_Context, BackgroundJob]:
    """Acquire the shared R7 graph before the queue row, matching ingress lock ordering."""

    context: _Context | None = None
    context_error: R7HandoffError | None = None
    try:
        context = await _context(
            session,
            command,
            lock=True,
            require_live_deadline=False,
            require_running_parent=False,
        )
    except R7HandoffError as exc:
        # The worker still has to prove its live queue lease before an exact-key cleanup effect.
        context_error = exc
    background = await session.scalar(
        select(BackgroundJob)
        .where(
            BackgroundJob.id == background_job_id,
            BackgroundJob.kind == R7D_RESULT_JOB_KIND,
            BackgroundJob.status == JobStatus.RUNNING,
            BackgroundJob.lease_owner == worker_id,
            BackgroundJob.lease_token == lease_token,
            BackgroundJob.lease_expires_at >= func.clock_timestamp(),
        )
        .with_for_update()
    )
    if background is None:
        raise R7LeaseLostError("worker_lease_lost")
    if context_error is not None:
        raise context_error
    if context is None:  # pragma: no cover - type/narrowing guard
        raise R7HandoffError("resource_scope_denied")
    return context, background


async def execute_result_ingress(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    background_job_id: UUID,
    worker_id: str,
    lease_token: UUID,
) -> str:
    """Finalize one exact queued object while holding the shared queue fencing token."""

    async with sessions() as session:
        background = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.id == background_job_id,
                BackgroundJob.kind == R7D_RESULT_JOB_KIND,
                BackgroundJob.status == JobStatus.RUNNING,
                BackgroundJob.lease_owner == worker_id,
                BackgroundJob.lease_token == lease_token,
                BackgroundJob.lease_expires_at >= func.clock_timestamp(),
            )
        )
        if background is None or background.payload_encrypted is None:
            raise R7LeaseLostError("worker_lease_lost")
        try:
            payload = decrypt_job_payload(
                background.payload_encrypted,
                job_id=str(background.id),
                settings=settings,
            )
        except ValueError as exc:
            raise R7HandoffError("ingress_intent_invalid") from exc
    if set(payload) != _INGRESS_PAYLOAD_FIELDS:
        raise R7HandoffError("ingress_intent_invalid")
    handoff_id = _parse_uuid(payload, "handoff_id")
    request_id = _parse_uuid(payload, "request_idempotency_key")
    identity = derive_ingress_identity(
        handoff_id, request_id, job_id=_parse_uuid(payload, "job_id")
    )
    if (
        identity.external_result_id != _parse_uuid(payload, "external_result_id")
        or identity.background_job_id != background_job_id
    ):
        raise R7HandoffError("ingress_intent_invalid")
    command = R7HandoffCommand(
        _parse_uuid(payload, "job_id"),
        _parse_uuid(payload, "attempt_id"),
        handoff_id,
    )
    # Check the exact cancellation/terminal state while the live queue lease is locked and before
    # the first storage read. If cancellation already won, reconcile only this derived key.
    try:
        async with sessions.begin() as session:
            context, _background = await _lease_fenced_context(
                session,
                command,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            existing = await session.get(R7ExternalResultReceipt, identity.external_result_id)
            if existing is not None:
                if not _result_matches(existing, payload):
                    raise R7HandoffError("idempotency_conflict")
                if existing.state != R7ExternalResultState.ACCEPTED_FOR_QA:
                    raise R7HandoffError("result_state_invalid")
                return str(existing.id)
            _require_new_effect_context(context)
            if (
                context.handoff.state
                not in {R7HandoffState.DISPATCHED, R7HandoffState.ACKNOWLEDGED}
                or context.attempt.state != R7AttemptState.RENDERING
            ):
                raise R7HandoffError("handoff_state_invalid")
    except R7LeaseLostError:
        raise
    except R7HandoffError as exc:
        try:
            await storage.delete(key=identity.storage_key)
        except StorageError as cleanup_exc:
            raise R7HandoffError("result_cleanup_required") from cleanup_exc
        if exc.code in {"parent_job_phase_denied", "handoff_state_invalid"}:
            return "r7-ingress-cancelled"
        raise

    constraints = packet_output_constraints(context.packet.packet_json.get("output_constraints"))
    try:
        metadata = await storage.head(key=identity.storage_key)
    except StorageNotFound as exc:
        raise R7TransientHandoffError("result_object_pending") from exc
    except StorageError as exc:
        raise R7TransientHandoffError("result_storage_unavailable") from exc
    expected_size = _parse_positive_int(payload, "byte_size")
    if metadata.byte_size != expected_size:
        raise R7HandoffError("result_object_mismatch")
    if metadata.byte_size > cast(int, constraints["max_bytes"]):
        raise R7HandoffError("packet_max_bytes_exceeded")
    media_type = payload.get("media_type")
    if not isinstance(media_type, str):
        raise R7HandoffError("ingress_intent_invalid")
    if media_type not in cast(list[str], constraints["allowed_media_types"]):
        raise R7HandoffError("packet_media_type_denied")
    try:
        body = await storage.get(key=identity.storage_key)
    except StorageNotFound as exc:
        raise R7TransientHandoffError("result_object_pending") from exc
    except StorageError as exc:
        raise R7TransientHandoffError("result_storage_unavailable") from exc
    raster = validate_result_bytes(body, claimed_media_type=media_type)
    packet_failures = validate_packet_output_facts(
        constraints,
        byte_size=raster.byte_size,
        media_type=raster.media_type,
        width=raster.width,
        height=raster.height,
    )
    if packet_failures:
        raise R7HandoffError(packet_failures[0])
    if (
        raster.checksum != _parse_digest(payload, "output_checksum")
        or raster.byte_size != _parse_positive_int(payload, "byte_size")
        or raster.width != _parse_positive_int(payload, "width")
        or raster.height != _parse_positive_int(payload, "height")
    ):
        raise R7HandoffError("result_object_mismatch")

    repository = R7FoundationRepository()
    try:
        async with sessions.begin() as session:
            context, _background = await _lease_fenced_context(
                session,
                command,
                background_job_id=background_job_id,
                worker_id=worker_id,
                lease_token=lease_token,
            )
            existing = await session.get(R7ExternalResultReceipt, identity.external_result_id)
            if existing is not None:
                if not _result_matches(existing, payload):
                    raise R7HandoffError("idempotency_conflict")
                if existing.state != R7ExternalResultState.ACCEPTED_FOR_QA:
                    raise R7HandoffError("result_state_invalid")
                return str(existing.id)
            _require_new_effect_context(context)
            if (
                context.handoff.state
                not in {R7HandoffState.DISPATCHED, R7HandoffState.ACKNOWLEDGED}
                or context.attempt.state != R7AttemptState.RENDERING
            ):
                raise R7HandoffError("handoff_state_invalid")
            actor = await _ensure_actor(session, R7OperationKind.RESULT_TRANSITION)
            receipt_token = _receipt_token(settings, payload)
            locator = r7_temporary_receipt_fingerprint(
                job_id=context.job.id,
                external_result_id=identity.external_result_id,
                output_checksum=raster.checksum,
                byte_size=raster.byte_size,
                media_type=raster.media_type,
                receipt_token=receipt_token,
            )
            result = R7ExternalResultReceipt(
                id=identity.external_result_id,
                job_id=context.job.id,
                attempt_id=context.attempt.id,
                handoff_id=context.handoff.id,
                idempotency_key=request_id,
                provider_result_reference=(
                    f"sha256:{_parse_digest(payload, 'provider_result_fingerprint').hex()}"
                ),
                output_checksum=raster.checksum,
                byte_size=raster.byte_size,
                media_type=raster.media_type,
                width=raster.width,
                height=raster.height,
                received_at=datetime.now(UTC),
                state=R7ExternalResultState.RECEIVED,
                request_fingerprint=canonical_sha256(payload),
                authorization_reference=context.job.authorization_reference,
                created_by_actor_id=actor.id,
                audit_correlation_id=_stable_uuid(f"result-audit:{identity.external_result_id}"),
            )
            session.add(result)
            await session.flush([result])
            handoff_actor = await _ensure_actor(session, R7OperationKind.HANDOFF_TRANSITION)
            attempt_actor = await _ensure_actor(session, R7OperationKind.ATTEMPT_TRANSITION)
            await repository.transition(
                session,
                actor=handoff_actor,
                request=_transition_request(
                    operation=R7OperationKind.HANDOFF_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.HANDOFF,
                    resource_id=context.handoff.id,
                    expected_state=context.handoff.state,
                    target_state=R7HandoffState.RESULT_RECEIVED,
                    expected_version=context.handoff.lock_version,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"handoff:{context.handoff.id}:result-received",
                    request_value={"result": str(result.id)},
                ),
            )
            await repository.transition(
                session,
                actor=actor,
                request=_transition_request(
                    operation=R7OperationKind.RESULT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.EXTERNAL_RESULT,
                    resource_id=result.id,
                    expected_state=R7ExternalResultState.RECEIVED,
                    target_state=R7ExternalResultState.QUARANTINED,
                    expected_version=1,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"result:{result.id}:quarantined",
                    request_value={"checksum": raster.checksum.hex()},
                    outcome=R7ExternalResultQuarantineOutcome(
                        quarantine_locator_fingerprint=locator
                    ),
                ),
            )
            await repository.transition(
                session,
                actor=actor,
                request=_transition_request(
                    operation=R7OperationKind.RESULT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.EXTERNAL_RESULT,
                    resource_id=result.id,
                    expected_state=R7ExternalResultState.QUARANTINED,
                    target_state=R7ExternalResultState.ACCEPTED_FOR_QA,
                    expected_version=2,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"result:{result.id}:accepted-for-qa",
                    request_value={"checksum": raster.checksum.hex()},
                ),
            )
            await repository.transition(
                session,
                actor=attempt_actor,
                request=_transition_request(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.ATTEMPT,
                    resource_id=context.attempt.id,
                    expected_state=R7AttemptState.RENDERING,
                    target_state=R7AttemptState.RESULT_RECEIVED,
                    expected_version=3,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"attempt:{context.attempt.id}:result-received",
                    request_value={"result": str(result.id)},
                ),
            )
            await repository.transition(
                session,
                actor=attempt_actor,
                request=_transition_request(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    job_id=context.job.id,
                    resource_kind=R7ResourceKind.ATTEMPT,
                    resource_id=context.attempt.id,
                    expected_state=R7AttemptState.RESULT_RECEIVED,
                    target_state=R7AttemptState.QA_PENDING,
                    expected_version=4,
                    authorization_reference=context.job.authorization_reference,
                    idempotency_label=f"attempt:{context.attempt.id}:qa-pending",
                    request_value={"result": str(result.id)},
                ),
            )
            return str(result.id)
    except R7LeaseLostError:
        # A reclaimed worker may still own this exact object. A stale worker must never clean up
        # state it no longer owns.
        raise
    except R7HandoffError as exc:
        try:
            await storage.delete(key=identity.storage_key)
        except StorageError as cleanup_exc:
            raise R7HandoffError("result_cleanup_required") from cleanup_exc
        if exc.code in {"parent_job_phase_denied", "handoff_state_invalid"}:
            return "r7-ingress-cancelled"
        raise
