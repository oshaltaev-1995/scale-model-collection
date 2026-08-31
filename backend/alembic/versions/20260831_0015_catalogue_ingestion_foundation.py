"""Add the P3.2a Catalogue ingestion and staging foundation.

Revision ID: 20260831_0015
Revises: 20260831_0014
Create Date: 2026-08-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260831_0015"
down_revision: str | None = "20260831_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> tuple[sa.Column[object], sa.Column[object]]:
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
        "catalogue_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_key", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("adapter_key", sa.String(length=120), nullable=False),
        sa.Column("base_url", sa.String(length=1000), nullable=True),
        sa.Column("catalogue_manufacturer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("locale", sa.String(length=35), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "source_key ~ '^[a-z0-9][a-z0-9._-]{0,119}$'",
            name="ck_catalogue_sources_source_key",
        ),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_sources_name"),
        sa.CheckConstraint(
            "source_type IN ('publication_list', 'manufacturer_catalogue', 'structured_file')",
            name="ck_catalogue_sources_type",
        ),
        sa.CheckConstraint(
            "char_length(btrim(adapter_key)) > 0", name="ck_catalogue_sources_adapter_key"
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_manufacturer_id"],
            ["catalogue_manufacturers.id"],
            name="fk_catalogue_sources_manufacturer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_key", name="uq_catalogue_sources_source_key"),
    )
    op.create_index(
        "ix_catalogue_sources_manufacturer",
        "catalogue_sources",
        ["catalogue_manufacturer_id"],
    )

    op.create_table(
        "catalogue_ingestion_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_key", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="queued", nullable=False),
        sa.Column("parser_version", sa.String(length=100), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("snapshot_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("record_set_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("snapshot_storage_key", sa.String(length=500), nullable=True),
        sa.Column("snapshot_media_type", sa.String(length=100), nullable=True),
        sa.Column("snapshot_byte_size", sa.BigInteger(), nullable=True),
        sa.Column("snapshot_complete", sa.Boolean(), nullable=True),
        sa.Column("duplicate_of_batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("discovered_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("invalid_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("unchanged_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("review_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("approved_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("applied_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rejected_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ignored_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "warning_summary_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'review_ready', 'closed', 'failed')",
            name="ck_catalogue_batches_status",
        ),
        sa.CheckConstraint(
            "snapshot_byte_size IS NULL OR snapshot_byte_size >= 0",
            name="ck_catalogue_batches_snapshot_size",
        ),
        sa.CheckConstraint(
            "snapshot_sha256 IS NULL OR octet_length(snapshot_sha256) = 32",
            name="ck_catalogue_batches_snapshot_hash",
        ),
        sa.CheckConstraint(
            "record_set_sha256 IS NULL OR octet_length(record_set_sha256) = 32",
            name="ck_catalogue_batches_record_set_hash",
        ),
        sa.CheckConstraint(
            "discovered_count >= 0 AND invalid_count >= 0 AND unchanged_count >= 0 "
            "AND review_count >= 0 AND approved_count >= 0 AND applied_count >= 0 "
            "AND rejected_count >= 0 AND ignored_count >= 0 AND failed_count >= 0",
            name="ck_catalogue_batches_counts",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["catalogue_sources.id"],
            name="fk_catalogue_batches_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["duplicate_of_batch_id"],
            ["catalogue_ingestion_batches.id"],
            name="fk_catalogue_batches_duplicate",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "source_id", name="uq_catalogue_batches_id_source"),
        sa.UniqueConstraint("request_key", name="uq_catalogue_batches_request_key"),
    )
    op.create_index(
        "uq_catalogue_batches_one_active_source",
        "catalogue_ingestion_batches",
        ["source_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'processing')"),
    )
    op.create_index(
        "ix_catalogue_batches_source_created",
        "catalogue_ingestion_batches",
        ["source_id", "created_at", "id"],
    )
    op.create_index(
        "ix_catalogue_batches_snapshot_parser",
        "catalogue_ingestion_batches",
        ["source_id", "snapshot_sha256", "parser_version"],
    )

    op.create_table(
        "catalogue_source_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_record_key", sa.String(length=500), nullable=False),
        sa.Column("identity_kind", sa.String(length=32), nullable=False),
        sa.Column("identity_stability", sa.String(length=20), nullable=False),
        sa.Column("external_key", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("raw_payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw_record_sha256", sa.LargeBinary(length=32), nullable=False),
        sa.Column("candidate_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("candidate_sha256", sa.LargeBinary(length=32), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("proposed_action", sa.String(length=20), nullable=False),
        sa.Column("target_catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "issues_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("reviewed_candidate_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "review_metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "applied_change_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "identity_kind IN ('series_issue', 'article', 'source_url', 'opaque')",
            name="ck_catalogue_source_records_identity_kind",
        ),
        sa.CheckConstraint(
            "identity_stability IN ('stable', 'snapshot_only')",
            name="ck_catalogue_source_records_identity_stability",
        ),
        sa.CheckConstraint(
            "status IN ('invalid', 'unchanged', 'needs_review', 'approved', 'applied', "
            "'rejected', 'ignored', 'superseded')",
            name="ck_catalogue_source_records_status",
        ),
        sa.CheckConstraint(
            "proposed_action IN ('none', 'create', 'link', 'update', 'conflict')",
            name="ck_catalogue_source_records_action",
        ),
        sa.CheckConstraint(
            "octet_length(raw_record_sha256) = 32",
            name="ck_catalogue_source_records_raw_hash",
        ),
        sa.CheckConstraint(
            "octet_length(candidate_sha256) = 32",
            name="ck_catalogue_source_records_candidate_hash",
        ),
        sa.CheckConstraint(
            "reviewed_candidate_sha256 IS NULL OR octet_length(reviewed_candidate_sha256) = 32",
            name="ck_catalogue_source_records_reviewed_hash",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id", "source_id"],
            ["catalogue_ingestion_batches.id", "catalogue_ingestion_batches.source_id"],
            name="fk_catalogue_source_records_batch_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["target_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_source_records_target_item",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "batch_id", "source_record_key", name="uq_catalogue_source_records_batch_key"
        ),
        sa.UniqueConstraint(
            "id",
            "source_id",
            "source_record_key",
            name="uq_catalogue_source_records_id_source_key",
        ),
    )
    op.create_index(
        "ix_catalogue_source_records_source_key_created",
        "catalogue_source_records",
        ["source_id", "source_record_key", "created_at", "id"],
    )
    op.create_index(
        "ix_catalogue_source_records_batch_status",
        "catalogue_source_records",
        ["batch_id", "status"],
    )
    op.create_index(
        "ix_catalogue_source_records_target",
        "catalogue_source_records",
        ["target_catalogue_item_id"],
    )

    op.create_table(
        "catalogue_item_source_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_record_key", sa.String(length=500), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("first_seen_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("latest_seen_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("last_applied_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["catalogue_sources.id"],
            name="fk_catalogue_item_source_links_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_item_source_links_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["first_seen_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_first_record",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["latest_seen_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_latest_record",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["last_applied_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_applied_record",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id", "source_record_key", name="uq_catalogue_item_source_links_source_key"
        ),
    )
    op.create_index(
        "ix_catalogue_item_source_links_item",
        "catalogue_item_source_links",
        ["catalogue_item_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_catalogue_item_source_links_item", table_name="catalogue_item_source_links")
    op.drop_table("catalogue_item_source_links")
    op.drop_index("ix_catalogue_source_records_target", table_name="catalogue_source_records")
    op.drop_index("ix_catalogue_source_records_batch_status", table_name="catalogue_source_records")
    op.drop_index(
        "ix_catalogue_source_records_source_key_created", table_name="catalogue_source_records"
    )
    op.drop_table("catalogue_source_records")
    op.drop_index("ix_catalogue_batches_snapshot_parser", table_name="catalogue_ingestion_batches")
    op.drop_index("ix_catalogue_batches_source_created", table_name="catalogue_ingestion_batches")
    op.drop_index(
        "uq_catalogue_batches_one_active_source", table_name="catalogue_ingestion_batches"
    )
    op.drop_table("catalogue_ingestion_batches")
    op.drop_index("ix_catalogue_sources_manufacturer", table_name="catalogue_sources")
    op.drop_table("catalogue_sources")
