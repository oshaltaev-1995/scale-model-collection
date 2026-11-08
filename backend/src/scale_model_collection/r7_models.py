"""Typed durable state for controlled Catalogue-media recovery.

These mappings are deliberately separate from the historical illustration factory.  They register
provider-neutral orchestration and immutable evidence only; none of their states grants Catalogue
moderation, selection, suitability, or publication authority.
"""

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from scale_model_collection.database import Base


def _sha256(column: str, *, name: str | None = None) -> CheckConstraint:
    return CheckConstraint(
        f"octet_length({column}) = 32",
        name=name or f"ck_{column}_sha256",
    )


def _optional_sha256(column: str, *, name: str | None = None) -> CheckConstraint:
    return CheckConstraint(
        f"{column} IS NULL OR octet_length({column}) = 32",
        name=name or f"ck_{column}_sha256",
    )


class R7EvidenceMixin:
    """Common immutable evidence identity and audit binding."""

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    schema_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    created_by_actor_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_operation_actors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    audit_correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class R7MutableMixin(R7EvidenceMixin):
    """Common optimistic-state and replay evidence for mutable orchestration rows."""

    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    authorization_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    last_transition_actor_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_operation_actors.id", ondelete="RESTRICT")
    )
    last_audit_correlation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    last_transition_idempotency_key: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    last_transition_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    last_transition_from_state: Mapped[str | None] = mapped_column(String(32))
    last_transition_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(80))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        onupdate=lambda: datetime.now().astimezone(),
        nullable=False,
    )


class R7OperationActor(Base):
    """Immutable actor snapshot; non-users are never represented as fake users."""

    __tablename__ = "r7_operation_actors"
    __table_args__ = (
        CheckConstraint("schema_version > 0", name="ck_r7_actor_schema_version"),
        CheckConstraint(
            "actor_kind IN ('user', 'service', 'worker', 'system_recovery')",
            name="ck_r7_actor_kind",
        ),
        CheckConstraint(
            "authority_kind IN ('owner', 'reviewer', 'bounded_service', "
            "'bounded_worker', 'system_recovery')",
            name="ck_r7_actor_authority_kind",
        ),
        CheckConstraint(
            "(actor_kind = 'user' AND user_id IS NOT NULL AND non_user_identity IS NULL "
            "AND authority_kind IN ('owner', 'reviewer')) OR "
            "(actor_kind <> 'user' AND user_id IS NULL AND non_user_identity IS NOT NULL "
            "AND char_length(btrim(non_user_identity)) > 0 AND "
            "((actor_kind = 'service' AND authority_kind = 'bounded_service') OR "
            "(actor_kind = 'worker' AND authority_kind = 'bounded_worker') OR "
            "(actor_kind = 'system_recovery' AND authority_kind = 'system_recovery')))",
            name="ck_r7_actor_identity_shape",
        ),
        CheckConstraint(
            "operation_kind IN ('job_create', 'job_transition', 'subject_record', "
            "'source_reference_record', 'rights_disposition_record', 'packet_record', "
            "'handoff_transition', 'attempt_transition', 'result_transition', "
            "'technical_qa_record', 'factual_qa_record', 'correction_transition', "
            "'candidate_registration_transition', 'reviewer_recommendation_record', "
            "'cleanup_transition', 'rollback_transition')",
            name="ck_r7_actor_operation_kind",
        ),
        CheckConstraint(
            "actor_kind = 'user' OR "
            "(actor_kind = 'service' AND non_user_identity = 'r7-orchestrator' AND "
            "operation_kind IN ('job_transition', 'handoff_transition', "
            "'attempt_transition', 'correction_transition', "
            "'candidate_registration_transition')) OR "
            "(actor_kind = 'worker' AND non_user_identity = 'r7-ingress-worker' AND "
            "operation_kind IN ('result_transition', "
            "'technical_qa_record', 'factual_qa_record', 'cleanup_transition')) OR "
            "(actor_kind = 'system_recovery' AND non_user_identity = 'r7-recovery' AND "
            "operation_kind IN ('cleanup_transition', 'rollback_transition'))",
            name="ck_r7_actor_non_user_allowlist",
        ),
        CheckConstraint(
            "actor_kind <> 'user' OR "
            "(authority_kind = 'owner' AND operation_kind IN "
            "('job_create', 'job_transition', 'subject_record', 'source_reference_record', "
            "'rights_disposition_record', 'packet_record', 'correction_transition', "
            "'cleanup_transition', 'rollback_transition')) OR "
            "(authority_kind = 'reviewer' AND "
            "operation_kind = 'reviewer_recommendation_record')",
            name="ck_r7_actor_user_allowlist",
        ),
        Index("ix_r7_actor_user_created", "user_id", "created_at"),
        Index("ix_r7_actor_non_user_created", "actor_kind", "non_user_identity", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    schema_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    actor_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    authority_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT")
    )
    non_user_identity: Mapped[str | None] = mapped_column(String(120))
    operation_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    audit_correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class R7MediaRecoveryJob(R7MutableMixin, Base):
    __tablename__ = "r7_media_recovery_jobs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_jobs_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_jobs_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_jobs_lock_version"),
        CheckConstraint("attempt_ceiling BETWEEN 1 AND 99", name="ck_r7_jobs_attempt_ceiling"),
        CheckConstraint(
            "state IN ('draft', 'ready', 'running', 'paused', 'cancel_requested', "
            "'cancelled', 'completed', 'failed')",
            name="ck_r7_jobs_state",
        ),
        _sha256("request_fingerprint"),
        _sha256("authorization_fingerprint"),
        _sha256("manifest_fingerprint"),
        _sha256("expected_item_facts_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_jobs_failure_code",
        ),
        Index("ix_r7_jobs_state_updated", "state", "updated_at"),
        Index("ix_r7_jobs_item_created", "catalogue_item_id", "created_at"),
    )

    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_items.id", ondelete="RESTRICT"), nullable=False
    )
    authorized_owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(80), nullable=False)
    manifest_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    authorization_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    expected_item_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    attempt_ceiling: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7SubjectIdentityVersion(R7EvidenceMixin, Base):
    __tablename__ = "r7_subject_identity_versions"
    __table_args__ = (
        UniqueConstraint("job_id", "version_number", name="uq_r7_subject_job_version"),
        UniqueConstraint("supersedes_id", name="uq_r7_subject_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_subject_schema_version"),
        CheckConstraint("version_number > 0", name="ck_r7_subject_version"),
        CheckConstraint(
            "granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_r7_subject_granularity",
        ),
        CheckConstraint("char_length(btrim(normalized_identity)) > 0", name="ck_r7_subject_name"),
        _sha256("facts_fingerprint"),
        _sha256("identity_fingerprint"),
        Index("ix_r7_subject_item_created", "catalogue_item_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_items.id", ondelete="RESTRICT"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT")
    )
    normalized_identity: Mapped[str] = mapped_column(String(500), nullable=False)
    granularity: Mapped[str] = mapped_column(String(24), nullable=False)
    facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    identity_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    identity_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)


class R7SourceReferenceVersion(R7EvidenceMixin, Base):
    __tablename__ = "r7_source_reference_versions"
    __table_args__ = (
        UniqueConstraint("job_id", "reference_key", "version_number", name="uq_r7_ref_version"),
        UniqueConstraint("supersedes_id", name="uq_r7_ref_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_ref_schema_version"),
        CheckConstraint("version_number > 0", name="ck_r7_ref_version_number"),
        CheckConstraint(
            "source_type IN ('url', 'local_identifier', 'manufacturer_record', "
            "'catalogue_evidence')",
            name="ck_r7_ref_source_type",
        ),
        CheckConstraint(
            "source_role IN ('generation_input', 'visual_verification_only')",
            name="ck_r7_ref_source_role",
        ),
        CheckConstraint("char_length(btrim(reference_key)) > 0", name="ck_r7_ref_key"),
        CheckConstraint("char_length(btrim(source_identifier)) > 0", name="ck_r7_ref_identifier"),
        CheckConstraint(
            "(retained_asset_checksum IS NULL AND NOT retained_asset_allowed "
            "AND retention_permission_reference IS NULL) OR "
            "(retained_asset_checksum IS NOT NULL AND retained_asset_allowed "
            "AND retention_permission_reference IS NOT NULL "
            "AND char_length(btrim(retention_permission_reference)) > 0)",
            name="ck_r7_ref_retained_asset_shape",
        ),
        CheckConstraint(
            "canonical_source_identifier IS NULL OR "
            "char_length(btrim(canonical_source_identifier)) > 0",
            name="ck_r7_ref_canonical_identifier",
        ),
        CheckConstraint(
            "policy_version IS NULL OR char_length(btrim(policy_version)) > 0",
            name="ck_r7_ref_policy_version",
        ),
        _sha256("reference_record_checksum"),
        _optional_sha256("retained_asset_checksum"),
        Index("ix_r7_ref_job_created", "job_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_identity_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reference_key: Mapped[str] = mapped_column(String(120), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_source_reference_versions.id", ondelete="RESTRICT")
    )
    source_identifier: Mapped[str] = mapped_column(String(2048), nullable=False)
    canonical_source_identifier: Mapped[str | None] = mapped_column(String(2048))
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_role: Mapped[str] = mapped_column(String(32), nullable=False)
    author_publisher: Mapped[str | None] = mapped_column(String(500))
    accessed_on: Mapped[date] = mapped_column(Date, nullable=False)
    rights_metadata_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    restrictions_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    reference_record_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    retained_asset_checksum: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    retained_asset_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retention_permission_reference: Mapped[str | None] = mapped_column(String(300))
    policy_version: Mapped[str | None] = mapped_column(String(80))


class R7RightsDisposition(R7EvidenceMixin, Base):
    __tablename__ = "r7_rights_dispositions"
    __table_args__ = (
        UniqueConstraint(
            "source_reference_version_id", "version_number", name="uq_r7_rights_version"
        ),
        UniqueConstraint("supersedes_id", name="uq_r7_rights_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_rights_schema_version"),
        CheckConstraint("version_number > 0", name="ck_r7_rights_version_number"),
        CheckConstraint(
            "disposition IN ('unknown', 'unverified', 'allowed', 'restricted', "
            "'forbidden', 'legal_review_required')",
            name="ck_r7_rights_disposition",
        ),
        CheckConstraint(
            "decision_authority IN ('owner', 'qualified_legal_review', 'operator_record')",
            name="ck_r7_rights_authority",
        ),
        CheckConstraint(
            "decision_authority = 'owner' AND decision_authority_user_id IS NOT NULL",
            name="ck_r7_rights_authority_shape",
        ),
        CheckConstraint(
            "char_length(btrim(decision_reference)) > 0", name="ck_r7_rights_decision_ref"
        ),
        CheckConstraint(
            "policy_version IS NULL OR char_length(btrim(policy_version)) > 0",
            name="ck_r7_rights_policy_version",
        ),
        CheckConstraint(
            "licence_policy_identifier IS NULL OR "
            "char_length(btrim(licence_policy_identifier)) > 0",
            name="ck_r7_rights_licence_policy",
        ),
        CheckConstraint(
            "transformation_use IS NULL OR transformation_use IN "
            "('generation_and_transformation', 'verification_only', "
            "'not_permitted', 'unknown')",
            name="ck_r7_rights_transformation_use",
        ),
        CheckConstraint(
            "decision_capability IS NULL OR char_length(btrim(decision_capability)) > 0",
            name="ck_r7_rights_decision_capability",
        ),
        CheckConstraint(
            "attribution_text IS NULL OR char_length(btrim(attribution_text)) > 0",
            name="ck_r7_rights_attribution_text",
        ),
        _optional_sha256("source_reference_checksum"),
        _sha256("disposition_fingerprint"),
        Index("ix_r7_rights_reference_created", "source_reference_version_id", "created_at"),
    )

    source_reference_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_source_reference_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_rights_dispositions.id", ondelete="RESTRICT")
    )
    disposition: Mapped[str] = mapped_column(String(32), nullable=False)
    restrictions_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    source_reference_checksum: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    policy_version: Mapped[str | None] = mapped_column(String(80))
    licence_policy_identifier: Mapped[str | None] = mapped_column(String(120))
    attribution_required: Mapped[bool | None] = mapped_column(Boolean)
    attribution_text: Mapped[str | None] = mapped_column(String(1000))
    transformation_use: Mapped[str | None] = mapped_column(String(32))
    decision_capability: Mapped[str | None] = mapped_column(String(80))
    decision_authority: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_authority_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT")
    )
    decision_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    disposition_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)


class R7LegalReviewCase(R7EvidenceMixin, Base):
    """Durable unresolved legal-review blocker; R7E intentionally has no resolver."""

    __tablename__ = "r7_legal_review_cases"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_legal_review_idempotency"),
        UniqueConstraint(
            "rights_disposition_id",
            "request_fingerprint",
            name="uq_r7_legal_review_rights_request",
        ),
        CheckConstraint("schema_version > 0", name="ck_r7_legal_review_schema_version"),
        CheckConstraint("state = 'open'", name="ck_r7_legal_review_open_only"),
        CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_r7_legal_review_policy_version",
        ),
        CheckConstraint(
            "jsonb_typeof(issue_codes_json) = 'array' "
            "AND jsonb_array_length(issue_codes_json) BETWEEN 1 AND 20",
            name="ck_r7_legal_review_issue_codes",
        ),
        CheckConstraint(
            "qualified_assignee_capability IS NULL AND resolved_by_actor_id IS NULL "
            "AND resolution_reference IS NULL AND superseding_rights_disposition_id IS NULL",
            name="ck_r7_legal_review_resolution_disabled",
        ),
        _sha256("reference_fingerprint"),
        _sha256("rights_fingerprint"),
        _sha256("request_fingerprint"),
        Index("ix_r7_legal_review_job_state", "job_id", "state", "created_at"),
        Index(
            "ix_r7_legal_review_rights_state",
            "rights_disposition_id",
            "state",
            "created_at",
        ),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_identity_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_reference_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_source_reference_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rights_disposition_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_rights_dispositions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reference_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    rights_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    issue_codes_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    qualified_assignee_capability: Mapped[str | None] = mapped_column(String(120))
    resolved_by_actor_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_operation_actors.id", ondelete="RESTRICT")
    )
    resolution_reference: Mapped[str | None] = mapped_column(String(300))
    superseding_rights_disposition_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_rights_dispositions.id", ondelete="RESTRICT")
    )


class R7GenerationPacket(R7EvidenceMixin, Base):
    __tablename__ = "r7_generation_packets"
    __table_args__ = (
        UniqueConstraint("job_id", "packet_version", name="uq_r7_packet_version"),
        UniqueConstraint("supersedes_id", name="uq_r7_packet_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_packet_schema_version"),
        CheckConstraint("packet_version > 0", name="ck_r7_packet_version_number"),
        CheckConstraint("sanitized_for_provider", name="ck_r7_packet_sanitized"),
        CheckConstraint(
            "assembly_state IN ('assembling', 'sealed')",
            name="ck_r7_packet_assembly_state",
        ),
        CheckConstraint(
            "(assembly_state = 'assembling' AND reference_set_fingerprint IS NULL "
            "AND sealed_at IS NULL AND sealed_by_actor_id IS NULL "
            "AND seal_audit_correlation_id IS NULL) OR "
            "(assembly_state = 'sealed' AND reference_set_fingerprint IS NOT NULL "
            "AND sealed_at IS NOT NULL AND sealed_by_actor_id IS NOT NULL "
            "AND seal_audit_correlation_id IS NOT NULL)",
            name="ck_r7_packet_seal_shape",
        ),
        CheckConstraint(
            "char_length(btrim(transformation_description)) > 0",
            name="ck_r7_packet_transformation",
        ),
        CheckConstraint(
            "evidence_mode IN ('licensed_visual_conditioning', "
            "'owner_guided_visual_reconstruction', 'research_grounded_text_only')",
            name="ck_r7_packet_evidence_mode",
        ),
        CheckConstraint("evidence_mode_version = 1", name="ck_r7_packet_evidence_mode_version"),
        CheckConstraint(
            "(evidence_mode = 'licensed_visual_conditioning' "
            "AND platform_reference_pixels_supplied "
            "AND NOT owner_external_reference_use_declared "
            "AND factual_dossier_schema_version IS NULL "
            "AND factual_dossier_fingerprint IS NULL AND factual_dossier_json IS NULL "
            "AND owner_reference_attestation_version IS NULL "
            "AND owner_reference_attestation_fingerprint IS NULL "
            "AND owner_reference_attestation_json IS NULL) OR "
            "(evidence_mode = 'research_grounded_text_only' "
            "AND NOT platform_reference_pixels_supplied "
            "AND NOT owner_external_reference_use_declared "
            "AND factual_dossier_schema_version = 1 "
            "AND factual_dossier_fingerprint IS NOT NULL AND factual_dossier_json IS NOT NULL "
            "AND owner_reference_attestation_version IS NULL "
            "AND owner_reference_attestation_fingerprint IS NULL "
            "AND owner_reference_attestation_json IS NULL) OR "
            "(evidence_mode = 'owner_guided_visual_reconstruction' "
            "AND NOT platform_reference_pixels_supplied "
            "AND owner_external_reference_use_declared "
            "AND factual_dossier_schema_version = 1 "
            "AND factual_dossier_fingerprint IS NOT NULL AND factual_dossier_json IS NOT NULL "
            "AND owner_reference_attestation_version = 1 "
            "AND owner_reference_attestation_fingerprint IS NOT NULL "
            "AND owner_reference_attestation_json IS NOT NULL)",
            name="ck_r7_packet_evidence_shape",
        ),
        _sha256("packet_checksum"),
        _sha256("instruction_checksum"),
        _optional_sha256("reference_set_fingerprint"),
        _optional_sha256("factual_dossier_fingerprint"),
        _optional_sha256("owner_reference_attestation_fingerprint"),
        Index("ix_r7_packet_job_created", "job_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_identity_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    packet_version: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_generation_packets.id", ondelete="RESTRICT")
    )
    packet_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    instruction_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    reference_set_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    evidence_mode: Mapped[str] = mapped_column(
        String(48), nullable=False, default="licensed_visual_conditioning"
    )
    evidence_mode_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    platform_reference_pixels_supplied: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    owner_external_reference_use_declared: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    factual_dossier_schema_version: Mapped[int | None] = mapped_column(SmallInteger)
    factual_dossier_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    factual_dossier_json: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    owner_reference_attestation_version: Mapped[int | None] = mapped_column(SmallInteger)
    owner_reference_attestation_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    owner_reference_attestation_json: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    assembly_state: Mapped[str] = mapped_column(String(16), nullable=False, default="assembling")
    sealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sealed_by_actor_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_operation_actors.id", ondelete="RESTRICT")
    )
    seal_audit_correlation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    transformation_description: Mapped[str] = mapped_column(Text, nullable=False)
    sanitized_for_provider: Mapped[bool] = mapped_column(Boolean, nullable=False)
    packet_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)


class R7GenerationPacketReference(Base):
    __tablename__ = "r7_generation_packet_references"
    __table_args__ = (
        UniqueConstraint("packet_id", "ordinal", name="uq_r7_packet_ref_ordinal"),
        CheckConstraint("ordinal BETWEEN 1 AND 500", name="ck_r7_packet_ref_ordinal"),
    )

    packet_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_generation_packets.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    source_reference_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_source_reference_versions.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    rights_disposition_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_rights_dispositions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by_actor_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_operation_actors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    audit_correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class R7RenderAttempt(R7MutableMixin, Base):
    __tablename__ = "r7_render_attempts"
    __table_args__ = (
        UniqueConstraint("job_id", "ordinal", name="uq_r7_attempt_ordinal"),
        UniqueConstraint("idempotency_key", name="uq_r7_attempt_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_attempt_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_attempt_lock_version"),
        CheckConstraint("ordinal BETWEEN 1 AND 99", name="ck_r7_attempt_ordinal"),
        CheckConstraint("attempt_ceiling BETWEEN 1 AND 99", name="ck_r7_attempt_ceiling"),
        CheckConstraint("ordinal <= attempt_ceiling", name="ck_r7_attempt_within_ceiling"),
        CheckConstraint(
            "state IN ('prepared', 'handoff_pending', 'rendering', 'result_received', "
            "'qa_pending', 'correction_required', 'completed', 'rejected', "
            "'cancelled', 'failed')",
            name="ck_r7_attempt_state",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_attempt_failure_code",
        ),
        _sha256("request_fingerprint"),
        _sha256("packet_checksum"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_attempt_job_state", "job_id", "state", "ordinal"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    generation_packet_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_generation_packets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    correction_request_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "r7_correction_requests.id",
            name="fk_r7_attempt_correction",
            ondelete="RESTRICT",
            use_alter=True,
        ),
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt_ceiling: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    packet_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7RenderHandoff(R7MutableMixin, Base):
    __tablename__ = "r7_render_handoffs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_handoff_idempotency"),
        UniqueConstraint("attempt_id", name="uq_r7_handoff_attempt"),
        CheckConstraint("schema_version > 0", name="ck_r7_handoff_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_handoff_lock_version"),
        CheckConstraint("handoff_mode IN ('external', 'interactive')", name="ck_r7_handoff_mode"),
        CheckConstraint(
            "state IN ('prepared', 'dispatched', 'acknowledged', 'result_received', "
            "'cancelled', 'timed_out', 'failed')",
            name="ck_r7_handoff_state",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_handoff_failure_code",
        ),
        CheckConstraint("char_length(btrim(provider)) > 0", name="ck_r7_handoff_provider"),
        CheckConstraint("char_length(btrim(model)) > 0", name="ck_r7_handoff_model"),
        CheckConstraint(
            "char_length(btrim(model_version)) > 0", name="ck_r7_handoff_model_version"
        ),
        _sha256("request_fingerprint"),
        _sha256("expected_packet_checksum"),
        _optional_sha256("provider_receipt_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_handoff_job_state", "job_id", "state", "updated_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_render_attempts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    generation_packet_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_generation_packets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(160), nullable=False)
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    handoff_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    expected_packet_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    provider_receipt_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7ExternalResultReceipt(R7MutableMixin, Base):
    __tablename__ = "r7_external_result_receipts"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_result_idempotency"),
        UniqueConstraint("attempt_id", "output_checksum", name="uq_r7_result_attempt_checksum"),
        CheckConstraint("schema_version > 0", name="ck_r7_result_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_result_lock_version"),
        CheckConstraint(
            "state IN ('received', 'quarantined', 'accepted_for_qa', 'rejected', 'failed')",
            name="ck_r7_result_state",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_result_failure_code",
        ),
        CheckConstraint("byte_size > 0", name="ck_r7_result_byte_size"),
        CheckConstraint("width > 0 AND height > 0", name="ck_r7_result_dimensions"),
        CheckConstraint(
            "char_length(btrim(provider_result_reference)) > 0", name="ck_r7_result_reference"
        ),
        _sha256("request_fingerprint"),
        _sha256("output_checksum"),
        _optional_sha256("quarantine_locator_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_result_job_state", "job_id", "state", "updated_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_render_attempts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    handoff_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_render_handoffs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    provider_result_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    output_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    quarantine_locator_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7TechnicalQaResult(R7EvidenceMixin, Base):
    __tablename__ = "r7_technical_qa_results"
    __table_args__ = (
        UniqueConstraint(
            "external_result_id",
            "ruleset_version",
            "run_number",
            name="uq_r7_technical_qa_run",
        ),
        UniqueConstraint("supersedes_id", name="uq_r7_technical_qa_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_technical_qa_schema_version"),
        CheckConstraint(
            "outcome IN ('pass', 'fail', 'needs_review')", name="ck_r7_technical_qa_outcome"
        ),
        _sha256("result_checksum"),
        _sha256("evidence_checksum"),
        _optional_sha256("packet_checksum"),
        _optional_sha256("instruction_checksum"),
        _optional_sha256("reference_set_fingerprint"),
        _optional_sha256("output_constraints_fingerprint"),
        CheckConstraint(
            "run_number IS NULL OR run_number > 0",
            name="ck_r7_technical_qa_run_number",
        ),
        Index("ix_r7_technical_qa_result_created", "external_result_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    external_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_external_result_receipts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    generation_packet_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_generation_packets.id", ondelete="RESTRICT")
    )
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_technical_qa_results.id", ondelete="RESTRICT")
    )
    result_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    packet_checksum: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    instruction_checksum: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    reference_set_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    output_constraints_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    byte_size: Mapped[int | None] = mapped_column(BigInteger)
    media_type: Mapped[str | None] = mapped_column(String(100))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    policy_version: Mapped[str | None] = mapped_column(String(80))
    run_number: Mapped[int | None] = mapped_column(Integer)
    ruleset_version: Mapped[str] = mapped_column(String(100), nullable=False)
    tool_version: Mapped[str] = mapped_column(String(100), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    checks_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)


class R7FactualVisualQaResult(R7EvidenceMixin, Base):
    __tablename__ = "r7_factual_visual_qa_results"
    __table_args__ = (
        UniqueConstraint(
            "external_result_id",
            "ruleset_version",
            "model_version",
            "run_number",
            name="uq_r7_factual_qa_run",
        ),
        UniqueConstraint("supersedes_id", name="uq_r7_factual_qa_supersedes"),
        CheckConstraint("schema_version > 0", name="ck_r7_factual_qa_schema_version"),
        CheckConstraint(
            "outcome IN ('pass', 'fail', 'needs_review')", name="ck_r7_factual_qa_outcome"
        ),
        _sha256("subject_fingerprint"),
        _sha256("packet_checksum"),
        _sha256("result_checksum"),
        _sha256("evidence_checksum"),
        _optional_sha256("instruction_checksum"),
        _optional_sha256("reference_set_fingerprint"),
        CheckConstraint(
            "run_number IS NULL OR run_number > 0",
            name="ck_r7_factual_qa_run_number",
        ),
        CheckConstraint(
            "evidence_mode IS NULL OR evidence_mode IN "
            "('deterministic_test_stub', 'protected_operator_evidence')",
            name="ck_r7_factual_qa_evidence_mode",
        ),
        Index("ix_r7_factual_qa_result_created", "external_result_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_identity_version_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    generation_packet_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_generation_packets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    external_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_external_result_receipts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_factual_visual_qa_results.id", ondelete="RESTRICT")
    )
    subject_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    packet_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    instruction_checksum: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    reference_set_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    result_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    ruleset_version: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    tool_version: Mapped[str | None] = mapped_column(String(100))
    policy_version: Mapped[str | None] = mapped_column(String(80))
    evidence_mode: Mapped[str | None] = mapped_column(String(40))
    operator_evidence_reference: Mapped[str | None] = mapped_column(String(300))
    run_number: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    findings_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)


class R7CorrectionRequest(R7MutableMixin, Base):
    __tablename__ = "r7_correction_requests"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_correction_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_correction_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_correction_lock_version"),
        CheckConstraint("next_attempt_ceiling BETWEEN 1 AND 99", name="ck_r7_correction_ceiling"),
        CheckConstraint(
            "state IN ('open', 'accepted', 'rejected', 'consumed', 'cancelled')",
            name="ck_r7_correction_state",
        ),
        CheckConstraint(
            "technical_qa_result_id IS NOT NULL OR factual_visual_qa_result_id IS NOT NULL",
            name="ck_r7_correction_qa_required",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_correction_failure_code",
        ),
        _sha256("request_fingerprint"),
        _sha256("instructions_checksum"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_correction_job_state", "job_id", "state", "updated_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    failed_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_render_attempts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    technical_qa_result_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_technical_qa_results.id", ondelete="RESTRICT")
    )
    factual_visual_qa_result_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_factual_visual_qa_results.id", ondelete="RESTRICT")
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    instructions_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    instructions_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    next_attempt_ceiling: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7CandidateRegistrationOperation(R7MutableMixin, Base):
    __tablename__ = "r7_candidate_registration_operations"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_registration_idempotency"),
        UniqueConstraint("catalogue_media_id", name="uq_r7_registration_media"),
        UniqueConstraint("intended_catalogue_media_id", name="uq_r7_registration_intended_media"),
        UniqueConstraint("intended_processing_job_id", name="uq_r7_registration_intended_job"),
        UniqueConstraint("temporary_storage_key", name="uq_r7_registration_temporary_key"),
        UniqueConstraint(
            "intended_quarantine_storage_key", name="uq_r7_registration_quarantine_key"
        ),
        CheckConstraint("schema_version > 0", name="ck_r7_registration_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_registration_lock_version"),
        CheckConstraint(
            "state IN ('prepared', 'registering', 'registered', 'failed', "
            "'cleanup_required', 'cancelled')",
            name="ck_r7_registration_state",
        ),
        CheckConstraint(
            "(state = 'registered' AND catalogue_media_id IS NOT NULL) OR "
            "(state <> 'registered' AND catalogue_media_id IS NULL)",
            name="ck_r7_registration_registered_shape",
        ),
        CheckConstraint(
            "owner_moderation_audit_event_id IS NULL AND selection_id IS NULL AND "
            "suitability_decision_id IS NULL AND publication_event_id IS NULL",
            name="ck_r7_registration_r7b_no_product_effect",
        ),
        CheckConstraint(
            "(operation_version = 'r7b-foundation-v1' AND "
            "subject_identity_version_id IS NULL AND generation_packet_id IS NULL AND "
            "render_attempt_id IS NULL AND expected_byte_size IS NULL AND "
            "expected_media_type IS NULL AND content_kind IS NULL AND "
            "prototype_granularity IS NULL AND temporary_receipt_fingerprint IS NULL AND "
            "temporary_storage_key IS NULL AND intended_quarantine_storage_key IS NULL AND "
            "intended_catalogue_media_id IS NULL AND intended_processing_job_id IS NULL AND "
            "attribution_projection_version IS NULL AND "
            "attribution_projection_fingerprint IS NULL AND attribution_required IS NULL AND "
            "public_attribution IS NULL) OR "
            "(operation_version = 'r7c-registration-v1' AND "
            "subject_identity_version_id IS NOT NULL AND generation_packet_id IS NOT NULL AND "
            "render_attempt_id IS NOT NULL AND expected_byte_size > 0 AND "
            "expected_media_type IN ('image/jpeg', 'image/png', 'image/webp', "
            "'image/heic', 'image/heif') AND "
            "content_kind IN ('photograph', 'prototype_illustration') AND "
            "((content_kind = 'photograph' AND prototype_granularity IS NULL) OR "
            "(content_kind = 'prototype_illustration' AND prototype_granularity IN "
            "('exact_modification', 'base_vehicle', 'vehicle_family'))) AND "
            "temporary_receipt_fingerprint IS NOT NULL AND temporary_storage_key IS NOT NULL AND "
            "intended_quarantine_storage_key IS NOT NULL AND "
            "intended_catalogue_media_id IS NOT NULL AND intended_processing_job_id IS NOT NULL AND "
            "attribution_projection_version IS NULL AND "
            "attribution_projection_fingerprint IS NULL AND attribution_required IS NULL AND "
            "public_attribution IS NULL) OR "
            "(operation_version = 'r7c-registration-v2' AND "
            "subject_identity_version_id IS NOT NULL AND generation_packet_id IS NOT NULL AND "
            "render_attempt_id IS NOT NULL AND expected_byte_size > 0 AND "
            "expected_media_type IN ('image/jpeg', 'image/png', 'image/webp', "
            "'image/heic', 'image/heif') AND content_kind = 'prototype_illustration' AND "
            "prototype_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family') "
            "AND temporary_receipt_fingerprint IS NOT NULL AND "
            "temporary_storage_key IS NOT NULL AND intended_quarantine_storage_key IS NOT NULL "
            "AND intended_catalogue_media_id IS NOT NULL AND intended_processing_job_id IS NOT NULL "
            "AND attribution_projection_version = 'r7-public-attribution-v1' AND "
            "attribution_projection_fingerprint IS NOT NULL AND attribution_required IS NOT NULL "
            "AND ((attribution_required AND public_attribution IS NOT NULL AND "
            "char_length(btrim(public_attribution)) > 0) OR "
            "(NOT attribution_required AND public_attribution IS NULL)))",
            name="ck_r7_registration_operation_shape",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_registration_failure_code",
        ),
        _sha256("request_fingerprint"),
        _sha256("expected_item_facts_fingerprint"),
        _sha256("expected_output_checksum"),
        _sha256("rights_set_fingerprint"),
        _sha256("qa_set_fingerprint"),
        _optional_sha256("temporary_receipt_fingerprint"),
        _optional_sha256("attribution_projection_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_registration_job_state", "job_id", "state", "updated_at"),
        Index(
            "uq_r7_registration_item_output",
            "catalogue_item_id",
            "expected_output_checksum",
            unique=True,
            postgresql_where=text(
                "operation_version IN ('r7c-registration-v1', 'r7c-registration-v2')"
            ),
        ),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_items.id", ondelete="RESTRICT"), nullable=False
    )
    external_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_external_result_receipts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    technical_qa_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_technical_qa_results.id", ondelete="RESTRICT"),
        nullable=False,
    )
    factual_visual_qa_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_factual_visual_qa_results.id", ondelete="RESTRICT"),
        nullable=False,
    )
    operation_version: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="r7b-foundation-v1",
        server_default=text("'r7b-foundation-v1'"),
    )
    subject_identity_version_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_subject_identity_versions.id", ondelete="RESTRICT"),
    )
    generation_packet_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_generation_packets.id", ondelete="RESTRICT"),
    )
    render_attempt_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_render_attempts.id", ondelete="RESTRICT"),
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    expected_item_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    expected_output_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    rights_set_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    qa_set_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    attribution_projection_version: Mapped[str | None] = mapped_column(String(80))
    attribution_projection_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    attribution_required: Mapped[bool | None] = mapped_column(Boolean)
    public_attribution: Mapped[str | None] = mapped_column(String(1000))
    expected_byte_size: Mapped[int | None] = mapped_column(BigInteger)
    expected_media_type: Mapped[str | None] = mapped_column(String(100))
    content_kind: Mapped[str | None] = mapped_column(String(32))
    prototype_granularity: Mapped[str | None] = mapped_column(String(24))
    temporary_receipt_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    temporary_storage_key: Mapped[str | None] = mapped_column(String(500))
    intended_quarantine_storage_key: Mapped[str | None] = mapped_column(String(500))
    intended_catalogue_media_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    intended_processing_job_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT")
    )
    owner_moderation_audit_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("audit_events.id", ondelete="RESTRICT")
    )
    selection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_item_media_selections.id", ondelete="RESTRICT")
    )
    suitability_decision_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_item_media_decisions.id", ondelete="RESTRICT")
    )
    publication_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_media_item_publications.id", ondelete="RESTRICT"),
    )


class R7CandidateRegistrationStageEvent(R7EvidenceMixin, Base):
    """Append-only cross-system checkpoint for one exact R7C registration."""

    __tablename__ = "r7_candidate_registration_stage_events"
    __table_args__ = (
        UniqueConstraint(
            "candidate_registration_id",
            "event_type",
            name="uq_r7_registration_stage_event",
        ),
        CheckConstraint("schema_version > 0", name="ck_r7_registration_stage_schema_version"),
        CheckConstraint(
            "event_type IN ('prepared', 'copy_verified', 'media_committed', 'registered', "
            "'source_deleted', 'cleanup_required')",
            name="ck_r7_registration_stage_type",
        ),
        CheckConstraint(
            "outcome_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_registration_stage_outcome",
        ),
        CheckConstraint(
            "(event_type IN ('media_committed', 'registered', 'source_deleted') AND "
            "catalogue_media_id IS NOT NULL AND processing_job_id IS NOT NULL) OR "
            "(event_type IN ('prepared', 'copy_verified') AND "
            "catalogue_media_id IS NULL AND processing_job_id IS NULL) OR "
            "event_type = 'cleanup_required'",
            name="ck_r7_registration_stage_resource_shape",
        ),
        CheckConstraint(
            "id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "candidate_registration_id <> "
            "'00000000-0000-0000-0000-000000000000'::uuid AND "
            "job_id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "created_by_actor_id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "audit_correlation_id <> '00000000-0000-0000-0000-000000000000'::uuid",
            name="ck_r7_registration_stage_nonzero_identity",
        ),
        _sha256("event_fingerprint"),
        Index(
            "ix_r7_registration_stage_registration_created",
            "candidate_registration_id",
            "created_at",
        ),
    )

    candidate_registration_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_candidate_registration_operations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    outcome_code: Mapped[str] = mapped_column(String(80), nullable=False)
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT")
    )
    processing_job_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("background_jobs.id", ondelete="RESTRICT")
    )


class R7ReviewerRecommendation(R7EvidenceMixin, Base):
    __tablename__ = "r7_reviewer_recommendations"
    __table_args__ = (
        UniqueConstraint("supersedes_id", name="uq_r7_recommendation_supersedes"),
        UniqueConstraint(
            "candidate_registration_id",
            "created_by_actor_id",
            "review_fingerprint",
            name="uq_r7_recommendation_actor_fingerprint",
        ),
        CheckConstraint("schema_version > 0", name="ck_r7_recommendation_schema_version"),
        CheckConstraint(
            "outcome IN ('recommend_approve', 'recommend_reject', 'needs_owner_review')",
            name="ck_r7_recommendation_outcome",
        ),
        CheckConstraint("char_length(btrim(reason)) > 0", name="ck_r7_recommendation_reason"),
        _sha256("review_fingerprint"),
        Index("ix_r7_recommendation_candidate_created", "candidate_registration_id", "created_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_registration_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_candidate_registration_operations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT"), nullable=False
    )
    supersedes_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_reviewer_recommendations.id", ondelete="RESTRICT")
    )
    review_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)


class R7CleanupEvent(R7MutableMixin, Base):
    __tablename__ = "r7_cleanup_events"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_cleanup_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_cleanup_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_cleanup_lock_version"),
        CheckConstraint(
            "state IN ('planned', 'executing', 'completed', 'partial', 'failed', 'cancelled')",
            name="ck_r7_cleanup_state",
        ),
        CheckConstraint("target_count BETWEEN 1 AND 500", name="ck_r7_cleanup_target_count"),
        CheckConstraint(
            "(resumes_cleanup_event_id IS NULL AND subject_facts_fingerprint IS NULL AND "
            "processor_compatibility_fingerprint IS NULL AND chain_id IS NULL AND "
            "chain_attempt_offset IS NULL AND chain_attempt_limit IS NULL) OR "
            "(subject_facts_fingerprint IS NOT NULL AND "
            "octet_length(subject_facts_fingerprint) = 32 AND "
            "processor_compatibility_fingerprint IS NOT NULL AND "
            "octet_length(processor_compatibility_fingerprint) = 32 AND chain_id IS NOT NULL "
            "AND chain_attempt_offset >= 0 AND chain_attempt_limit IN (3, 4) AND "
            "chain_attempt_offset < chain_attempt_limit)",
            name="ck_r7_cleanup_closeout_shape",
        ),
        CheckConstraint(
            "resumes_cleanup_event_id IS NULL OR resumes_cleanup_event_id <> id",
            name="ck_r7_cleanup_not_self_resume",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_cleanup_failure_code",
        ),
        CheckConstraint("reason_code ~ '^[a-z0-9_]{1,80}$'", name="ck_r7_cleanup_reason_code"),
        CheckConstraint(
            "residual_count IS NULL OR residual_count >= 0", name="ck_r7_cleanup_residual_count"
        ),
        CheckConstraint(
            "(state IN ('planned', 'executing', 'cancelled') AND "
            "result_fingerprint IS NULL AND residual_count IS NULL AND failure_code IS NULL) OR "
            "(state = 'completed' AND result_fingerprint IS NOT NULL AND residual_count = 0 "
            "AND failure_code IS NULL) OR "
            "(state = 'partial' AND result_fingerprint IS NOT NULL AND residual_count > 0 "
            "AND failure_code IS NOT NULL) OR "
            "(state = 'failed' AND result_fingerprint IS NOT NULL AND residual_count >= 0 "
            "AND failure_code IS NOT NULL)",
            name="ck_r7_cleanup_outcome_shape",
        ),
        _sha256("request_fingerprint"),
        _sha256("target_manifest_fingerprint"),
        _optional_sha256("result_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_cleanup_job_state", "job_id", "state", "updated_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_registration_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_candidate_registration_operations.id", ondelete="RESTRICT"),
    )
    resumes_cleanup_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_cleanup_events.id", ondelete="RESTRICT"),
        unique=True,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    target_manifest_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    # Nullable only for immutable pre-R7G history.  Every R7G event is sealed by
    # ck_r7_cleanup_closeout_shape plus authorization/target triggers.
    subject_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=True)
    processor_compatibility_fingerprint: Mapped[bytes] = mapped_column(
        LargeBinary(32), nullable=True
    )
    chain_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    chain_attempt_offset: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    chain_attempt_limit: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    target_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(80), nullable=False)
    result_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    residual_count: Mapped[int | None] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7RollbackEvent(R7MutableMixin, Base):
    __tablename__ = "r7_rollback_events"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_rollback_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_rollback_schema_version"),
        CheckConstraint("lock_version > 0", name="ck_r7_rollback_lock_version"),
        CheckConstraint(
            "state IN ('planned', 'executing', 'completed', 'partial', 'failed', 'cancelled')",
            name="ck_r7_rollback_state",
        ),
        CheckConstraint(
            "committed_boundary IN ('none', 'database', 'storage', 'database_and_storage')",
            name="ck_r7_rollback_boundary",
        ),
        CheckConstraint(
            "resumes_rollback_event_id IS NULL OR resumes_rollback_event_id <> id",
            name="ck_r7_rollback_not_self_resume",
        ),
        CheckConstraint(
            "target_count IS NULL OR target_count BETWEEN 1 AND 500",
            name="ck_r7_rollback_target_count",
        ),
        CheckConstraint(
            "(resumes_rollback_event_id IS NULL AND subject_facts_fingerprint IS NULL AND "
            "processor_compatibility_fingerprint IS NULL AND chain_id IS NULL AND "
            "chain_attempt_offset IS NULL AND chain_attempt_limit IS NULL) OR "
            "(subject_facts_fingerprint IS NOT NULL AND "
            "octet_length(subject_facts_fingerprint) = 32 AND "
            "processor_compatibility_fingerprint IS NOT NULL AND "
            "octet_length(processor_compatibility_fingerprint) = 32 AND chain_id IS NOT NULL "
            "AND chain_attempt_offset >= 0 AND chain_attempt_limit IN (3, 4) AND "
            "chain_attempt_offset < chain_attempt_limit)",
            name="ck_r7_rollback_closeout_shape",
        ),
        CheckConstraint(
            "failure_code IS NULL OR failure_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_rollback_failure_code",
        ),
        CheckConstraint("reason_code ~ '^[a-z0-9_]{1,80}$'", name="ck_r7_rollback_reason_code"),
        CheckConstraint(
            "residual_count IS NULL OR residual_count >= 0", name="ck_r7_rollback_residual_count"
        ),
        CheckConstraint(
            "(state IN ('planned', 'executing', 'cancelled') AND "
            "result_fingerprint IS NULL AND residual_count IS NULL AND failure_code IS NULL) OR "
            "(state = 'completed' AND result_fingerprint IS NOT NULL AND residual_count = 0 "
            "AND failure_code IS NULL) OR "
            "(state = 'partial' AND result_fingerprint IS NOT NULL AND residual_count > 0 "
            "AND failure_code IS NOT NULL) OR "
            "(state = 'failed' AND result_fingerprint IS NOT NULL AND residual_count >= 0 "
            "AND failure_code IS NOT NULL)",
            name="ck_r7_rollback_outcome_shape",
        ),
        _sha256("request_fingerprint"),
        _sha256("compensation_manifest_fingerprint"),
        _optional_sha256("result_fingerprint"),
        _optional_sha256("last_transition_fingerprint"),
        Index("ix_r7_rollback_job_state", "job_id", "state", "updated_at"),
    )

    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_registration_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_candidate_registration_operations.id", ondelete="RESTRICT"),
    )
    cleanup_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_cleanup_events.id", ondelete="RESTRICT")
    )
    resumes_rollback_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_rollback_events.id", ondelete="RESTRICT"),
        unique=True,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    committed_boundary: Mapped[str] = mapped_column(String(32), nullable=False)
    compensation_manifest_fingerprint: Mapped[bytes] = mapped_column(
        LargeBinary(32), nullable=False
    )
    # Nullable only for immutable pre-R7G history; see the closeout-shape constraint.
    subject_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=True)
    processor_compatibility_fingerprint: Mapped[bytes] = mapped_column(
        LargeBinary(32), nullable=True
    )
    chain_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    chain_attempt_offset: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    chain_attempt_limit: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    reason_code: Mapped[str] = mapped_column(String(80), nullable=False)
    target_count: Mapped[int | None] = mapped_column(Integer)
    result_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    residual_count: Mapped[int | None] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(24), nullable=False)


class R7OwnerRecoveryGrant(Base):
    """Short-lived authenticated Owner consent for one exact recovery request.

    The raw nonce is never persisted.  A grant can be consumed idempotently with the
    same nonce, but it cannot be broadened to a different manifest, action or prior
    event mapping.
    """

    __tablename__ = "r7_owner_recovery_grants"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_owner_recovery_grant_idempotency"),
        CheckConstraint("schema_version > 0", name="ck_r7_owner_grant_schema_version"),
        CheckConstraint(
            "action IN ('execute', 'cancel', 'resume', 'extended_attempt')",
            name="ck_r7_owner_grant_action",
        ),
        CheckConstraint("state IN ('issued', 'consumed')", name="ck_r7_owner_grant_state"),
        CheckConstraint("subject_count BETWEEN 1 AND 25", name="ck_r7_owner_grant_subjects"),
        CheckConstraint(
            "(subject_count <= 10) OR extended_batch_authorized",
            name="ck_r7_owner_grant_extended_batch",
        ),
        CheckConstraint(
            "char_length(btrim(manifest_version)) > 0",
            name="ck_r7_owner_grant_manifest_version",
        ),
        CheckConstraint(
            "char_length(btrim(authorization_reference)) > 0",
            name="ck_r7_owner_grant_reference",
        ),
        CheckConstraint(
            "(state = 'issued' AND consumed_at IS NULL AND result_fingerprint IS NULL) OR "
            "(state = 'consumed' AND consumed_at IS NOT NULL AND result_fingerprint IS NOT NULL)",
            name="ck_r7_owner_grant_consumption",
        ),
        _sha256("manifest_fingerprint", name="ck_r7_owner_grant_manifest_fingerprint_sha256"),
        _sha256("graph_fingerprint", name="ck_r7_owner_grant_graph_fingerprint_sha256"),
        _sha256("nonce_fingerprint", name="ck_r7_owner_grant_nonce_fingerprint_sha256"),
        _sha256("grant_fingerprint", name="ck_r7_owner_grant_grant_fingerprint_sha256"),
        _sha256("result_reference", name="ck_r7_owner_grant_result_reference_sha256"),
        _optional_sha256("result_fingerprint", name="ck_r7_owner_grant_result_fingerprint_sha256"),
        Index("ix_r7_owner_grant_owner_created", "owner_user_id", "created_at"),
        Index("ix_r7_owner_grant_expiry", "state", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    schema_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    issued_session_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_actor_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_operation_actors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(80), nullable=False)
    manifest_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    graph_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    nonce_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    grant_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    authorization_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    manifest_payload: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    prior_event_map: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    expected_event_map: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    target_manifest_map: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    result_identity_map: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    result_reference: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    subject_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    extended_batch_authorized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audit_correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="issued")
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class R7CompensationAuthorization(R7EvidenceMixin, Base):
    """Append-only current-Owner authorization for one exact compensation event."""

    __tablename__ = "r7_compensation_authorizations"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_compensation_authorization_idempotency"),
        UniqueConstraint("background_job_id", name="uq_r7_comp_authorization_background_job"),
        CheckConstraint("schema_version > 0", name="ck_r7_comp_auth_schema_version"),
        CheckConstraint(
            "(cleanup_event_id IS NOT NULL)::int + (rollback_event_id IS NOT NULL)::int = 1",
            name="ck_r7_comp_auth_exact_event",
        ),
        CheckConstraint(
            "authorization_kind IN ('execute', 'cancel', 'resume', 'extended_attempt')",
            name="ck_r7_comp_auth_kind",
        ),
        CheckConstraint(
            "char_length(btrim(manifest_version)) > 0",
            name="ck_r7_comp_auth_manifest_version",
        ),
        CheckConstraint(
            "char_length(btrim(authorization_reference)) > 0",
            name="ck_r7_comp_auth_reference",
        ),
        _sha256("manifest_fingerprint"),
        _sha256("facts_fingerprint"),
        _sha256("target_manifest_fingerprint"),
        _sha256("processor_compatibility_fingerprint"),
        _sha256("subject_facts_fingerprint"),
        CheckConstraint(
            "(authorization_kind = 'cancel' AND background_job_id IS NULL "
            "AND background_job_kind IS NULL AND background_payload_fingerprint IS NULL) OR "
            "(authorization_kind <> 'cancel' AND background_job_id IS NOT NULL "
            "AND background_job_kind IS NOT NULL AND background_payload_fingerprint IS NOT NULL)",
            name="ck_r7_comp_auth_background_shape",
        ),
        _optional_sha256("background_payload_fingerprint"),
        CheckConstraint("chain_attempt_offset >= 0", name="ck_r7_comp_auth_chain_offset"),
        CheckConstraint(
            "chain_attempt_limit IN (3, 4) AND chain_attempt_offset < chain_attempt_limit",
            name="ck_r7_comp_auth_chain_limit",
        ),
        Index("ix_r7_comp_auth_cleanup_created", "cleanup_event_id", "created_at"),
        Index("ix_r7_comp_auth_rollback_created", "rollback_event_id", "created_at"),
    )

    cleanup_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_cleanup_events.id", ondelete="RESTRICT")
    )
    rollback_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_rollback_events.id", ondelete="RESTRICT")
    )
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    authorization_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    owner_grant_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_owner_recovery_grants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    background_job_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "background_jobs.id",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    background_job_kind: Mapped[str | None] = mapped_column(String(80))
    background_payload_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    prior_event_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(80), nullable=False)
    manifest_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    target_manifest_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    processor_compatibility_fingerprint: Mapped[bytes] = mapped_column(
        LargeBinary(32), nullable=False
    )
    subject_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    chain_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    chain_attempt_offset: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    chain_attempt_limit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    authorization_reference: Mapped[str] = mapped_column(String(200), nullable=False)


class R7CompensationTarget(R7EvidenceMixin, Base):
    """Durable exact object target and restart-safe outcome for cleanup or rollback."""

    __tablename__ = "r7_compensation_targets"
    __table_args__ = (
        UniqueConstraint("cleanup_event_id", "ordinal", name="uq_r7_comp_target_cleanup_ordinal"),
        UniqueConstraint("rollback_event_id", "ordinal", name="uq_r7_comp_target_rollback_ordinal"),
        UniqueConstraint("target_fingerprint", name="uq_r7_comp_target_fingerprint"),
        CheckConstraint("schema_version > 0", name="ck_r7_comp_target_schema_version"),
        CheckConstraint(
            "(cleanup_event_id IS NOT NULL)::int + (rollback_event_id IS NOT NULL)::int = 1",
            name="ck_r7_comp_target_exact_event",
        ),
        CheckConstraint("ordinal BETWEEN 1 AND 500", name="ck_r7_comp_target_ordinal"),
        CheckConstraint(
            "target_kind IN ('temporary_result', 'catalogue_quarantine', "
            "'catalogue_original', 'catalogue_derivative')",
            name="ck_r7_comp_target_kind",
        ),
        CheckConstraint("intended_action = 'delete'", name="ck_r7_comp_target_action"),
        CheckConstraint(
            "state IN ('planned', 'deleting', 'deleted', 'already_absent', 'residual', "
            "'blocked_current', 'cancelled')",
            name="ck_r7_comp_target_state",
        ),
        CheckConstraint(
            "outcome_code IS NULL OR outcome_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_comp_target_outcome",
        ),
        CheckConstraint("expected_byte_size > 0", name="ck_r7_comp_target_byte_size"),
        CheckConstraint(
            "expected_media_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="ck_r7_comp_target_media_type",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_r7_comp_target_attempts"),
        CheckConstraint(
            "(state IN ('planned', 'deleting') AND outcome_code IS NULL AND deleted_at IS NULL) "
            "OR (state = 'deleted' AND outcome_code = 'deleted' AND deleted_at IS NOT NULL) "
            "OR (state IN ('already_absent', 'residual', 'blocked_current', 'cancelled') "
            "AND outcome_code IS NOT NULL AND deleted_at IS NULL)",
            name="ck_r7_comp_target_outcome_shape",
        ),
        _sha256("expected_checksum"),
        _sha256("processor_compatibility_fingerprint"),
        _sha256("ownership_fingerprint"),
        _sha256("target_fingerprint"),
        _optional_sha256("observed_fingerprint"),
        Index("ix_r7_comp_target_cleanup_state", "cleanup_event_id", "state", "ordinal"),
        Index("ix_r7_comp_target_rollback_state", "rollback_event_id", "state", "ordinal"),
        Index("ix_r7_comp_target_registration", "candidate_registration_id", "ordinal"),
    )

    cleanup_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_cleanup_events.id", ondelete="RESTRICT")
    )
    rollback_event_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_rollback_events.id", ondelete="RESTRICT")
    )
    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_registration_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_candidate_registration_operations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT")
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    target_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    protected_object_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    expected_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    expected_byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expected_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    processor_compatibility_fingerprint: Mapped[bytes] = mapped_column(
        LargeBinary(32), nullable=False
    )
    ownership_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    intended_action: Mapped[str] = mapped_column(String(16), nullable=False, default="delete")
    target_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="planned")
    outcome_code: Mapped[str | None] = mapped_column(String(80))
    observed_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_transition_actor_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("r7_operation_actors.id", ondelete="RESTRICT")
    )
    last_audit_correlation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    last_transition_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class R7StateTransitionAudit(Base):
    """Immutable, typed audit of one accepted R7 state transition."""

    __tablename__ = "r7_state_transition_audits"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_r7_transition_audit_idempotency"),
        UniqueConstraint(
            "resource_kind",
            "resource_id",
            "to_version",
            name="uq_r7_transition_audit_resource_version",
        ),
        CheckConstraint("schema_version > 0", name="ck_r7_transition_audit_schema_version"),
        CheckConstraint(
            "resource_kind IN ('job', 'handoff', 'attempt', 'external_result', "
            "'correction', 'candidate_registration', 'cleanup', 'rollback')",
            name="ck_r7_transition_audit_resource_kind",
        ),
        CheckConstraint(
            "from_version > 0 AND to_version = from_version + 1",
            name="ck_r7_transition_audit_versions",
        ),
        CheckConstraint("char_length(btrim(from_state)) > 0", name="ck_r7_transition_audit_from"),
        CheckConstraint("char_length(btrim(to_state)) > 0", name="ck_r7_transition_audit_to"),
        CheckConstraint(
            "outcome_code ~ '^[a-z0-9_]{1,80}$'", name="ck_r7_transition_audit_outcome"
        ),
        _sha256("request_fingerprint"),
        Index("ix_r7_transition_audit_resource", "resource_kind", "resource_id", "created_at"),
        Index("ix_r7_transition_audit_job", "job_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    schema_version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_media_recovery_jobs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    resource_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    operation_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("r7_operation_actors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_state: Mapped[str] = mapped_column(String(32), nullable=False)
    to_state: Mapped[str] = mapped_column(String(32), nullable=False)
    from_version: Mapped[int] = mapped_column(Integer, nullable=False)
    to_version: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    authorization_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    audit_correlation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    outcome_code: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
