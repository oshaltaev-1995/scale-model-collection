"""Add moderated shared Catalogue media.

Revision ID: 20260905_0020
Revises: 20260904_0019
Create Date: 2026-09-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260905_0020"
down_revision: str | None = "20260904_0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_media",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "original_target_catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("submitter_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("duplicate_of_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("quarantine_storage_key", sa.String(length=500), nullable=False),
        sa.Column("original_storage_key", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("declared_media_type", sa.String(length=100), nullable=False),
        sa.Column("detected_media_type", sa.String(length=100), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("content_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("processing_status", sa.String(length=24), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("media_type", sa.String(length=24), nullable=True),
        sa.Column("caption", sa.String(length=500), nullable=True),
        sa.Column("rights_basis", sa.String(length=32), nullable=True),
        sa.Column("rights_declaration_version", sa.String(length=80), nullable=True),
        sa.Column("rights_declared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rights_confirmed", sa.Boolean(), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("licence_name", sa.String(length=200), nullable=True),
        sa.Column("licence_url", sa.String(length=2048), nullable=True),
        sa.Column("permission_reference", sa.Text(), nullable=True),
        sa.Column("evidence_note", sa.Text(), nullable=True),
        sa.Column("attribution_required", sa.Boolean(), nullable=False),
        sa.Column("public_attribution", sa.String(length=1000), nullable=True),
        sa.Column("review_fingerprint", sa.LargeBinary(length=32), nullable=True),
        sa.Column("review_reason", sa.String(length=1000), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("objects_deleted_at", sa.DateTime(timezone=True), nullable=True),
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
            "processing_status IN ('awaiting_upload', 'quarantined', 'processing', "
            "'pending_review', 'approved', 'rejected', 'withdrawn', 'hidden', "
            "'duplicate', 'failed')",
            name="ck_catalogue_media_status",
        ),
        sa.CheckConstraint(
            "media_type IS NULL OR media_type IN "
            "('general', 'front', 'rear', 'side', 'bottom', 'interior', "
            "'packaging', 'marking', 'other')",
            name="ck_catalogue_media_type",
        ),
        sa.CheckConstraint(
            "rights_basis IS NULL OR rights_basis IN "
            "('own_work', 'licensed', 'rights_holder_permission', 'public_domain')",
            name="ck_catalogue_media_rights_basis",
        ),
        sa.CheckConstraint("sort_order >= 0", name="ck_catalogue_media_sort_order"),
        sa.CheckConstraint(
            "byte_size IS NULL OR byte_size > 0", name="ck_catalogue_media_byte_size"
        ),
        sa.CheckConstraint("width IS NULL OR width > 0", name="ck_catalogue_media_width"),
        sa.CheckConstraint("height IS NULL OR height > 0", name="ck_catalogue_media_height"),
        sa.CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_sha256",
        ),
        sa.CheckConstraint(
            "review_fingerprint IS NULL OR octet_length(review_fingerprint) = 32",
            name="ck_catalogue_media_review_fingerprint",
        ),
        sa.CheckConstraint(
            "rights_declaration_version IS NULL OR "
            "char_length(btrim(rights_declaration_version)) > 0",
            name="ck_catalogue_media_declaration_version",
        ),
        sa.CheckConstraint(
            "public_attribution IS NULL OR char_length(btrim(public_attribution)) > 0",
            name="ck_catalogue_media_public_attribution",
        ),
        sa.CheckConstraint(
            "NOT attribution_required OR public_attribution IS NOT NULL",
            name="ck_catalogue_media_required_attribution",
        ),
        sa.CheckConstraint(
            "duplicate_of_id IS NULL OR duplicate_of_id <> id",
            name="ck_catalogue_media_not_duplicate_of_self",
        ),
        sa.CheckConstraint(
            "NOT is_primary OR processing_status = 'approved'",
            name="ck_catalogue_media_primary_approved",
        ),
        sa.CheckConstraint(
            "processing_status NOT IN ('processing', 'pending_review', 'approved', 'rejected', "
            "'hidden', 'duplicate') OR "
            "(rights_basis IS NOT NULL AND rights_declared_at IS NOT NULL AND "
            "rights_declaration_version IS NOT NULL AND rights_confirmed)",
            name="ck_catalogue_media_rights_complete",
        ),
        sa.CheckConstraint(
            "processing_status NOT IN ('pending_review', 'approved', 'rejected', 'hidden', "
            "'duplicate') OR (original_storage_key IS NOT NULL AND "
            "detected_media_type IS NOT NULL AND byte_size IS NOT NULL AND width IS NOT NULL "
            "AND height IS NOT NULL AND content_sha256 IS NOT NULL AND "
            "review_fingerprint IS NOT NULL)",
            name="ck_catalogue_media_processed_metadata",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_media_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["original_target_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_media_original_target",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["submitter_user_id"],
            ["users.id"],
            name="fk_catalogue_media_submitter",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_catalogue_media_reviewer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["duplicate_of_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_duplicate",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quarantine_storage_key", name="uq_catalogue_media_quarantine_key"),
        sa.UniqueConstraint("original_storage_key", name="uq_catalogue_media_original_key"),
    )
    op.create_index(
        "uq_catalogue_media_one_primary_item",
        "catalogue_media",
        ["catalogue_item_id"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )
    op.create_index(
        "ix_catalogue_media_item_status_order",
        "catalogue_media",
        ["catalogue_item_id", "processing_status", "sort_order", "created_at"],
    )
    op.create_index(
        "ix_catalogue_media_submitter_status_created",
        "catalogue_media",
        ["submitter_user_id", "processing_status", "created_at"],
    )
    op.create_index(
        "ix_catalogue_media_review_queue",
        "catalogue_media",
        ["processing_status", "created_at", "id"],
    )
    op.create_index(
        "ix_catalogue_media_checksum",
        "catalogue_media",
        ["catalogue_item_id", "content_sha256"],
    )
    op.create_index(
        "ix_catalogue_media_upload_expiry",
        "catalogue_media",
        ["processing_status", "upload_expires_at"],
    )
    op.create_index("ix_catalogue_media_duplicate_of", "catalogue_media", ["duplicate_of_id"])

    op.create_table(
        "catalogue_media_derivatives",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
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
            "kind IN ('thumbnail', 'gallery', 'detail')",
            name="ck_catalogue_media_derivative_kind",
        ),
        sa.CheckConstraint("byte_size > 0", name="ck_catalogue_media_derivative_byte_size"),
        sa.CheckConstraint("width > 0", name="ck_catalogue_media_derivative_width"),
        sa.CheckConstraint("height > 0", name="ck_catalogue_media_derivative_height"),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_derivative_media",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "catalogue_media_id", "kind", name="uq_catalogue_media_derivative_kind"
        ),
        sa.UniqueConstraint("storage_key", name="uq_catalogue_media_derivative_key"),
    )


def downgrade() -> None:
    op.drop_table("catalogue_media_derivatives")
    op.drop_index("ix_catalogue_media_duplicate_of", table_name="catalogue_media")
    op.drop_index("ix_catalogue_media_upload_expiry", table_name="catalogue_media")
    op.drop_index("ix_catalogue_media_checksum", table_name="catalogue_media")
    op.drop_index("ix_catalogue_media_review_queue", table_name="catalogue_media")
    op.drop_index("ix_catalogue_media_submitter_status_created", table_name="catalogue_media")
    op.drop_index("ix_catalogue_media_item_status_order", table_name="catalogue_media")
    op.drop_index("uq_catalogue_media_one_primary_item", table_name="catalogue_media")
    op.drop_table("catalogue_media")
