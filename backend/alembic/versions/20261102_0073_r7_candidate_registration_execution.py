"""Add exact R7C candidate-registration execution and recovery facts.

Revision ID: 20261102_0073
Revises: 20261101_0072
Create Date: 2026-11-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261102_0073"
down_revision: str | Sequence[str] | None = "20261101_0072"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column(
            "operation_version",
            sa.String(length=40),
            server_default=sa.text("'r7b-foundation-v1'"),
            nullable=False,
        ),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("subject_identity_version_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("generation_packet_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("render_attempt_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("expected_byte_size", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("expected_media_type", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("content_kind", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("prototype_granularity", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("temporary_receipt_fingerprint", sa.LargeBinary(length=32), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("temporary_storage_key", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("intended_quarantine_storage_key", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("intended_catalogue_media_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "r7_candidate_registration_operations",
        sa.Column("intended_processing_job_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_r7_registration_subject",
        "r7_candidate_registration_operations",
        "r7_subject_identity_versions",
        ["subject_identity_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_r7_registration_packet",
        "r7_candidate_registration_operations",
        "r7_generation_packets",
        ["generation_packet_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_r7_registration_attempt",
        "r7_candidate_registration_operations",
        "r7_render_attempts",
        ["render_attempt_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_r7_registration_intended_media",
        "r7_candidate_registration_operations",
        ["intended_catalogue_media_id"],
    )
    op.create_unique_constraint(
        "uq_r7_registration_intended_job",
        "r7_candidate_registration_operations",
        ["intended_processing_job_id"],
    )
    op.create_unique_constraint(
        "uq_r7_registration_temporary_key",
        "r7_candidate_registration_operations",
        ["temporary_storage_key"],
    )
    op.create_unique_constraint(
        "uq_r7_registration_quarantine_key",
        "r7_candidate_registration_operations",
        ["intended_quarantine_storage_key"],
    )
    op.create_check_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        "(operation_version = 'r7b-foundation-v1' AND "
        "subject_identity_version_id IS NULL AND generation_packet_id IS NULL AND "
        "render_attempt_id IS NULL AND expected_byte_size IS NULL AND "
        "expected_media_type IS NULL AND content_kind IS NULL AND "
        "prototype_granularity IS NULL AND temporary_receipt_fingerprint IS NULL AND "
        "temporary_storage_key IS NULL AND intended_quarantine_storage_key IS NULL AND "
        "intended_catalogue_media_id IS NULL AND intended_processing_job_id IS NULL) OR "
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
        "intended_catalogue_media_id IS NOT NULL AND intended_processing_job_id IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_temporary_receipt_fingerprint_sha256",
        "r7_candidate_registration_operations",
        "temporary_receipt_fingerprint IS NULL OR octet_length(temporary_receipt_fingerprint) = 32",
    )
    op.create_index(
        "uq_r7_registration_item_output",
        "r7_candidate_registration_operations",
        ["catalogue_item_id", "expected_output_checksum"],
        unique=True,
        postgresql_where=sa.text("operation_version = 'r7c-registration-v1'"),
    )

    op.create_table(
        "r7_candidate_registration_stage_events",
        sa.Column("candidate_registration_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("event_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("outcome_code", sa.String(length=80), nullable=False),
        sa.Column("catalogue_media_id", sa.UUID(), nullable=True),
        sa.Column("processing_job_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("created_by_actor_id", sa.UUID(), nullable=False),
        sa.Column("audit_correlation_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_r7_registration_stage_schema_version"),
        sa.CheckConstraint(
            "event_type IN ('prepared', 'copy_verified', 'media_committed', 'registered', "
            "'source_deleted', 'cleanup_required')",
            name="ck_r7_registration_stage_type",
        ),
        sa.CheckConstraint(
            "outcome_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_registration_stage_outcome",
        ),
        sa.CheckConstraint(
            "(event_type IN ('media_committed', 'registered', 'source_deleted') AND "
            "catalogue_media_id IS NOT NULL AND processing_job_id IS NOT NULL) OR "
            "(event_type IN ('prepared', 'copy_verified') AND "
            "catalogue_media_id IS NULL AND processing_job_id IS NULL) OR "
            "event_type = 'cleanup_required'",
            name="ck_r7_registration_stage_resource_shape",
        ),
        sa.CheckConstraint(
            "octet_length(event_fingerprint) = 32",
            name="ck_event_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "candidate_registration_id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "job_id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "created_by_actor_id <> '00000000-0000-0000-0000-000000000000'::uuid AND "
            "audit_correlation_id <> '00000000-0000-0000-0000-000000000000'::uuid",
            name="ck_r7_registration_stage_nonzero_identity",
        ),
        sa.ForeignKeyConstraint(
            ["candidate_registration_id"],
            ["r7_candidate_registration_operations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["job_id"], ["r7_media_recovery_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"], ["catalogue_media.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["processing_job_id"], ["background_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["created_by_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "candidate_registration_id",
            "event_type",
            name="uq_r7_registration_stage_event",
        ),
    )
    op.create_index(
        "ix_r7_registration_stage_registration_created",
        "r7_candidate_registration_stage_events",
        ["candidate_registration_id", "created_at"],
        unique=False,
    )
    op.execute(
        """
        CREATE FUNCTION r7_validate_registration_stage_insert() RETURNS trigger AS $$
        DECLARE
            registration record;
            actor record;
        BEGIN
            SELECT * INTO registration
              FROM r7_candidate_registration_operations
             WHERE id = NEW.candidate_registration_id AND job_id = NEW.job_id;
            IF NOT FOUND OR registration.operation_version <> 'r7c-registration-v1' THEN
                RAISE EXCEPTION 'R7 registration stage lineage is invalid'
                    USING ERRCODE = '23514';
            END IF;
            SELECT actor_kind, authority_kind, non_user_identity, operation_kind
              INTO actor FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
            IF NOT FOUND OR actor.actor_kind <> 'service'
               OR actor.authority_kind <> 'bounded_service'
               OR actor.non_user_identity <> 'r7-orchestrator'
               OR actor.operation_kind <> 'candidate_registration_transition' THEN
                RAISE EXCEPTION 'R7 registration stage actor is invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF NEW.catalogue_media_id IS NOT NULL AND (
                NEW.catalogue_media_id IS DISTINCT FROM registration.intended_catalogue_media_id
                OR NOT EXISTS (
                    SELECT 1 FROM catalogue_media m
                     WHERE m.id = NEW.catalogue_media_id
                       AND m.catalogue_item_id = registration.catalogue_item_id
                )
            ) THEN
                RAISE EXCEPTION 'R7 registration media stage is invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF NEW.processing_job_id IS NOT NULL AND (
                NEW.processing_job_id IS DISTINCT FROM registration.intended_processing_job_id
                OR NOT EXISTS (
                    SELECT 1 FROM background_jobs j
                     WHERE j.id = NEW.processing_job_id
                       AND j.kind = 'process_catalogue_media'
                )
            ) THEN
                RAISE EXCEPTION 'R7 registration processing stage is invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF NEW.event_type = 'registered' AND registration.state <> 'registered' THEN
                RAISE EXCEPTION 'R7 registered stage requires registered operation'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_candidate_registration_stage_events_lineage "
        "BEFORE INSERT ON r7_candidate_registration_stage_events "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_registration_stage_insert()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_candidate_registration_stage_events_immutable "
        "BEFORE UPDATE ON r7_candidate_registration_stage_events "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_immutable_mutation()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_candidate_registration_stage_events_durable_delete "
        "BEFORE DELETE ON r7_candidate_registration_stage_events "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_durable_delete()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_candidate_registration_stage_events_durable_delete "
        "ON r7_candidate_registration_stage_events"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_candidate_registration_stage_events_immutable "
        "ON r7_candidate_registration_stage_events"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_candidate_registration_stage_events_lineage "
        "ON r7_candidate_registration_stage_events"
    )
    op.execute("DROP FUNCTION IF EXISTS r7_validate_registration_stage_insert()")
    op.drop_index(
        "ix_r7_registration_stage_registration_created",
        table_name="r7_candidate_registration_stage_events",
    )
    op.drop_table("r7_candidate_registration_stage_events")

    op.drop_index(
        "uq_r7_registration_item_output",
        table_name="r7_candidate_registration_operations",
    )
    op.drop_constraint(
        "ck_temporary_receipt_fingerprint_sha256",
        "r7_candidate_registration_operations",
        type_="check",
    )
    op.drop_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        type_="check",
    )
    for name in (
        "uq_r7_registration_quarantine_key",
        "uq_r7_registration_temporary_key",
        "uq_r7_registration_intended_job",
        "uq_r7_registration_intended_media",
    ):
        op.drop_constraint(name, "r7_candidate_registration_operations", type_="unique")
    for name in (
        "fk_r7_registration_attempt",
        "fk_r7_registration_packet",
        "fk_r7_registration_subject",
    ):
        op.drop_constraint(name, "r7_candidate_registration_operations", type_="foreignkey")
    for column in (
        "intended_processing_job_id",
        "intended_catalogue_media_id",
        "intended_quarantine_storage_key",
        "temporary_storage_key",
        "temporary_receipt_fingerprint",
        "prototype_granularity",
        "content_kind",
        "expected_media_type",
        "expected_byte_size",
        "render_attempt_id",
        "generation_packet_id",
        "subject_identity_version_id",
        "operation_version",
    ):
        op.drop_column("r7_candidate_registration_operations", column)
