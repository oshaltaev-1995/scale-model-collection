"""Add the production Catalogue prototype-illustration factory.

Revision ID: 20260913_0021
Revises: 20260905_0020
Create Date: 2026-09-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260913_0021"
down_revision: str | None = "20260905_0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "catalogue_media",
        sa.Column(
            "content_kind", sa.String(length=32), server_default="photograph", nullable=False
        ),
    )
    op.add_column(
        "catalogue_media",
        sa.Column("prototype_granularity", sa.String(length=24), nullable=True),
    )
    op.drop_constraint("ck_catalogue_media_rights_basis", "catalogue_media", type_="check")
    op.create_check_constraint(
        "ck_catalogue_media_rights_basis",
        "catalogue_media",
        "rights_basis IS NULL OR rights_basis IN "
        "('own_work', 'licensed', 'rights_holder_permission', 'public_domain', 'generated')",
    )
    op.create_check_constraint(
        "ck_catalogue_media_content_kind",
        "catalogue_media",
        "content_kind IN ('photograph', 'prototype_illustration')",
    )
    op.create_check_constraint(
        "ck_catalogue_media_prototype_granularity",
        "catalogue_media",
        "prototype_granularity IS NULL OR prototype_granularity IN "
        "('exact_modification', 'base_vehicle', 'vehicle_family')",
    )
    op.create_check_constraint(
        "ck_catalogue_media_content_shape",
        "catalogue_media",
        "(content_kind = 'photograph' AND prototype_granularity IS NULL) OR "
        "(content_kind = 'prototype_illustration' AND prototype_granularity IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_catalogue_media_generated_shape",
        "catalogue_media",
        "(content_kind = 'prototype_illustration' AND rights_basis = 'generated') OR "
        "(content_kind = 'photograph' AND rights_basis IS DISTINCT FROM 'generated')",
    )
    op.alter_column("catalogue_media", "content_kind", server_default=None)

    op.create_table(
        "catalogue_illustration_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prototype_key", sa.String(length=160), nullable=False),
        sa.Column("canonical_name", sa.String(length=300), nullable=False),
        sa.Column("normalized_identity", sa.String(length=300), nullable=False),
        sa.Column("identity_confidence", sa.String(length=24), nullable=False),
        sa.Column("target_granularity", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("manifest_version", sa.String(length=100), nullable=False),
        sa.Column("planner_version", sa.String(length=100), nullable=False),
        sa.Column("search_plan_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "discovery_diagnostics_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("generation_packet_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("batch_qa_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("selected_attempt_number", sa.Integer(), nullable=True),
        sa.Column("unresolved_reason", sa.String(length=1000), nullable=True),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_reason", sa.String(length=1000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "char_length(btrim(prototype_key)) > 0",
            name="ck_catalogue_illustration_jobs_key_nonblank",
        ),
        sa.CheckConstraint(
            "char_length(btrim(canonical_name)) > 0",
            name="ck_catalogue_illustration_jobs_name_nonblank",
        ),
        sa.CheckConstraint(
            "identity_confidence IN ('exact', 'high', 'review_required')",
            name="ck_catalogue_illustration_jobs_confidence",
        ),
        sa.CheckConstraint(
            "target_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_jobs_granularity",
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'identity_review_required', 'reference_searching', "
            "'no_lawful_reference', 'reference_review_required', 'generation_ready', "
            "'queued', 'generating', 'generated', 'qa_failed', 'retry_queued', "
            "'needs_human_review', 'published', 'rejected', 'superseded')",
            name="ck_catalogue_illustration_jobs_status",
        ),
        sa.CheckConstraint(
            "selected_attempt_number IS NULL OR selected_attempt_number > 0",
            name="ck_catalogue_illustration_jobs_selected_attempt",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_catalogue_illustration_jobs_reviewer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("prototype_key", name="uq_catalogue_illustration_jobs_key"),
    )
    op.create_index(
        "ix_catalogue_illustration_jobs_status",
        "catalogue_illustration_jobs",
        ["status", "prototype_key"],
    )

    op.create_table(
        "catalogue_illustration_item_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("original_catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("illustration_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("planning_status", sa.String(length=32), nullable=False),
        sa.Column("coverage_granularity", sa.String(length=24), nullable=True),
        sa.Column("source_key", sa.String(length=160), nullable=True),
        sa.Column("source_record_key", sa.String(length=300), nullable=True),
        sa.Column("planner_version", sa.String(length=100), nullable=False),
        sa.Column("unresolved_reason", sa.String(length=1000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "planning_status IN ('targeted', 'identity_review_required', 'covered', 'superseded')",
            name="ck_catalogue_illustration_item_plans_status",
        ),
        sa.CheckConstraint(
            "coverage_granularity IS NULL OR coverage_granularity IN "
            "('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_item_plans_granularity",
        ),
        sa.CheckConstraint(
            "(planning_status = 'identity_review_required' AND illustration_job_id IS NULL) OR "
            "(planning_status <> 'identity_review_required' AND illustration_job_id IS NOT NULL)",
            name="ck_catalogue_illustration_item_plans_target_shape",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_illustration_item_plans_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_illustration_item_plans_original_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["illustration_job_id"],
            ["catalogue_illustration_jobs.id"],
            name="fk_catalogue_illustration_item_plans_job",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("catalogue_item_id", name="uq_catalogue_illustration_item_plans_item"),
    )
    op.create_index(
        "ix_catalogue_illustration_item_plans_job",
        "catalogue_illustration_item_plans",
        ["illustration_job_id"],
    )
    op.create_index(
        "ix_catalogue_illustration_item_plans_status",
        "catalogue_illustration_item_plans",
        ["planning_status"],
    )

    op.create_table(
        "catalogue_illustration_references",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("illustration_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("selected", sa.Boolean(), nullable=False),
        sa.Column("source_system", sa.String(length=80), nullable=False),
        sa.Column("source_page_url", sa.String(length=2048), nullable=False),
        sa.Column("original_file_url", sa.String(length=2048), nullable=False),
        sa.Column("retrieval_url", sa.String(length=2048), nullable=True),
        sa.Column("creator", sa.String(length=500), nullable=False),
        sa.Column("licence_identifier", sa.String(length=40), nullable=False),
        sa.Column("licence_name", sa.String(length=200), nullable=False),
        sa.Column("licence_url", sa.String(length=2048), nullable=False),
        sa.Column("attribution_text", sa.String(length=1000), nullable=True),
        sa.Column("attribution_required", sa.Boolean(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_checksum", sa.LargeBinary(length=32), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("reference_granularity", sa.String(length=24), nullable=False),
        sa.Column("primary_verified", sa.Boolean(), nullable=False),
        sa.Column("visual_qa_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("selection_reason", sa.String(length=1000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("ordinal > 0", name="ck_catalogue_illustration_references_ordinal"),
        sa.CheckConstraint(
            "licence_identifier IN ('public-domain', 'cc0', 'cc-by')",
            name="ck_catalogue_illustration_references_licence",
        ),
        sa.CheckConstraint(
            "reference_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_references_granularity",
        ),
        sa.CheckConstraint(
            "octet_length(reference_checksum) = 32",
            name="ck_catalogue_illustration_references_checksum",
        ),
        sa.CheckConstraint("width > 0", name="ck_catalogue_illustration_references_width"),
        sa.CheckConstraint("height > 0", name="ck_catalogue_illustration_references_height"),
        sa.ForeignKeyConstraint(
            ["illustration_job_id"],
            ["catalogue_illustration_jobs.id"],
            name="fk_catalogue_illustration_references_job",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "illustration_job_id",
            "reference_checksum",
            name="uq_catalogue_illustration_references_job_checksum",
        ),
    )
    op.create_index(
        "ix_catalogue_illustration_references_job_selected",
        "catalogue_illustration_references",
        ["illustration_job_id", "selected", "ordinal"],
    )

    op.create_table(
        "catalogue_illustration_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("illustration_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("model", sa.String(length=160), nullable=False),
        sa.Column("template_version", sa.String(length=100), nullable=False),
        sa.Column("candidate_storage_key", sa.String(length=500), nullable=False),
        sa.Column("candidate_checksum", sa.LargeBinary(length=32), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column(
            "correction_instructions_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("candidate_qa_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("qa_recommendation", sa.String(length=16), nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "attempt_number BETWEEN 1 AND 3",
            name="ck_catalogue_illustration_attempts_bounded",
        ),
        sa.CheckConstraint(
            "octet_length(candidate_checksum) = 32",
            name="ck_catalogue_illustration_attempts_checksum",
        ),
        sa.CheckConstraint("byte_size > 0", name="ck_catalogue_illustration_attempts_byte_size"),
        sa.CheckConstraint("width > 0", name="ck_catalogue_illustration_attempts_width"),
        sa.CheckConstraint("height > 0", name="ck_catalogue_illustration_attempts_height"),
        sa.CheckConstraint(
            "qa_recommendation IN ('pass', 'review', 'fail')",
            name="ck_catalogue_illustration_attempts_qa",
        ),
        sa.ForeignKeyConstraint(
            ["illustration_job_id"],
            ["catalogue_illustration_jobs.id"],
            name="fk_catalogue_illustration_attempts_job",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_illustration_attempts_media",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "illustration_job_id",
            "attempt_number",
            name="uq_catalogue_illustration_attempts_number",
        ),
        sa.UniqueConstraint(
            "catalogue_media_id", name="uq_catalogue_illustration_attempts_media"
        ),
        sa.UniqueConstraint(
            "candidate_storage_key", name="uq_catalogue_illustration_attempts_key"
        ),
    )
    op.create_index(
        "ix_catalogue_illustration_attempts_job",
        "catalogue_illustration_attempts",
        ["illustration_job_id", "attempt_number"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_illustration_attempts_job", table_name="catalogue_illustration_attempts"
    )
    op.drop_table("catalogue_illustration_attempts")
    op.drop_index(
        "ix_catalogue_illustration_references_job_selected",
        table_name="catalogue_illustration_references",
    )
    op.drop_table("catalogue_illustration_references")
    op.drop_index(
        "ix_catalogue_illustration_item_plans_status",
        table_name="catalogue_illustration_item_plans",
    )
    op.drop_index(
        "ix_catalogue_illustration_item_plans_job",
        table_name="catalogue_illustration_item_plans",
    )
    op.drop_table("catalogue_illustration_item_plans")
    op.drop_index("ix_catalogue_illustration_jobs_status", table_name="catalogue_illustration_jobs")
    op.drop_table("catalogue_illustration_jobs")

    op.drop_constraint("ck_catalogue_media_generated_shape", "catalogue_media", type_="check")
    op.drop_constraint("ck_catalogue_media_content_shape", "catalogue_media", type_="check")
    op.drop_constraint(
        "ck_catalogue_media_prototype_granularity", "catalogue_media", type_="check"
    )
    op.drop_constraint("ck_catalogue_media_content_kind", "catalogue_media", type_="check")
    op.drop_constraint("ck_catalogue_media_rights_basis", "catalogue_media", type_="check")
    # P3.6 cannot represent internally generated illustration submissions. A package
    # downgrade therefore removes only P3.6B-owned media before restoring its narrower
    # rights constraint; ordinary P3.6 Catalogue media remains intact.
    op.execute("DELETE FROM catalogue_media WHERE rights_basis = 'generated'")
    op.create_check_constraint(
        "ck_catalogue_media_rights_basis",
        "catalogue_media",
        "rights_basis IS NULL OR rights_basis IN "
        "('own_work', 'licensed', 'rights_holder_permission', 'public_domain')",
    )
    op.drop_column("catalogue_media", "prototype_granularity")
    op.drop_column("catalogue_media", "content_kind")
