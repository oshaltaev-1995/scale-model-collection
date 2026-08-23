"""phase 4 private media and derivatives

Revision ID: 20260823_0004
Revises: 20260823_0003
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260823_0004"
down_revision: str | None = "20260823_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> tuple[sa.Column[sa.DateTime], sa.Column[sa.DateTime]]:
    return (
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
    )


def upgrade() -> None:
    op.create_table(
        "media",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quarantine_storage_key", sa.String(length=500), nullable=False),
        sa.Column("original_storage_key", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("declared_media_type", sa.String(length=100), nullable=False),
        sa.Column("detected_media_type", sa.String(length=100), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column(
            "processing_status",
            sa.String(length=24),
            server_default="awaiting_upload",
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("photo_type", sa.String(length=24), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("objects_deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "processing_status IN "
            "('awaiting_upload', 'quarantined', 'processing', 'ready', 'failed')",
            name="ck_media_processing_status",
        ),
        sa.CheckConstraint(
            "photo_type IS NULL OR photo_type IN "
            "('general', 'front', 'rear', 'side', 'bottom', 'interior', "
            "'packaging', 'marking', 'defect', 'other')",
            name="ck_media_photo_type",
        ),
        sa.CheckConstraint("sort_order >= 0", name="ck_media_sort_order"),
        sa.CheckConstraint("byte_size IS NULL OR byte_size >= 0", name="ck_media_byte_size"),
        sa.CheckConstraint("width IS NULL OR width > 0", name="ck_media_width"),
        sa.CheckConstraint("height IS NULL OR height > 0", name="ck_media_height"),
        sa.CheckConstraint(
            "processing_status <> 'ready' OR "
            "(original_storage_key IS NOT NULL AND detected_media_type IS NOT NULL "
            "AND byte_size IS NOT NULL AND width IS NOT NULL AND height IS NOT NULL)",
            name="ck_media_ready_metadata",
        ),
        sa.CheckConstraint(
            "NOT is_primary OR (processing_status = 'ready' AND deleted_at IS NULL)",
            name="ck_media_primary_ready_active",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_media_id_owner"),
        sa.UniqueConstraint("quarantine_storage_key", name="uq_media_quarantine_storage_key"),
        sa.UniqueConstraint("original_storage_key", name="uq_media_original_storage_key"),
    )
    op.create_index(
        "uq_media_one_active_primary_item",
        "media",
        ["collection_item_id"],
        unique=True,
        postgresql_where=sa.text("is_primary AND deleted_at IS NULL"),
    )
    op.create_index(
        "ix_media_item_active_order",
        "media",
        ["collection_item_id", "deleted_at", "sort_order", "created_at"],
    )
    op.create_index("ix_media_stale_upload", "media", ["processing_status", "upload_expires_at"])

    op.create_table(
        "media_derivatives",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "kind IN ('thumbnail', 'gallery', 'detail')", name="ck_media_derivatives_kind"
        ),
        sa.CheckConstraint("byte_size >= 0", name="ck_media_derivatives_byte_size"),
        sa.CheckConstraint("width > 0", name="ck_media_derivatives_width"),
        sa.CheckConstraint("height > 0", name="ck_media_derivatives_height"),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("media_id", "kind", name="uq_media_derivatives_media_kind"),
        sa.UniqueConstraint("storage_key", name="uq_media_derivatives_storage_key"),
    )


def downgrade() -> None:
    op.drop_table("media_derivatives")
    op.drop_index("ix_media_stale_upload", table_name="media")
    op.drop_index("ix_media_item_active_order", table_name="media")
    op.drop_index("uq_media_one_active_primary_item", table_name="media")
    op.drop_table("media")
