"""phase 6 secure XLSX import and portable export

Revision ID: 20260823_0006
Revises: 20260823_0005
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260823_0006"
down_revision: str | None = "20260823_0005"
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
        "import_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="awaiting_upload", nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("source_storage_key", sa.String(length=500), nullable=False),
        sa.Column("source_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("source_byte_size", sa.Integer(), nullable=True),
        sa.Column(
            "sheet_metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("selected_sheet", sa.String(length=255), nullable=True),
        sa.Column("header_row", sa.Integer(), nullable=True),
        sa.Column("mapping_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("mapping_revision", sa.Integer(), server_default="0", nullable=False),
        sa.Column("approved_snapshot_hash", sa.LargeBinary(length=32), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "result_summary_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("source_expires_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('awaiting_upload', 'uploaded', 'parsing', 'mapping_required', "
            "'previewing', 'ready_to_apply', 'applying', 'completed', 'failed', 'expired')",
            name="ck_import_jobs_status",
        ),
        sa.CheckConstraint(
            "source_byte_size IS NULL OR source_byte_size > 0", name="ck_import_size"
        ),
        sa.CheckConstraint("header_row IS NULL OR header_row > 0", name="ck_import_header_row"),
        sa.CheckConstraint("mapping_revision >= 0", name="ck_import_mapping_revision"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["target_collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_import_jobs_id_owner"),
        sa.UniqueConstraint("source_storage_key", name="uq_import_jobs_source_storage_key"),
    )
    op.create_index("ix_import_jobs_owner_created", "import_jobs", ["owner_user_id", "created_at"])
    op.create_index("ix_import_jobs_expiry", "import_jobs", ["source_expires_at", "status"])

    op.create_table(
        "import_rows",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("mapping_revision", sa.Integer(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("source_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("normalized_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "issues_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        *_timestamps(),
        sa.CheckConstraint("mapping_revision > 0", name="ck_import_rows_mapping_revision"),
        sa.CheckConstraint("source_row_number > 0", name="ck_import_rows_source_row"),
        sa.CheckConstraint(
            "status IN ('ready', 'warning', 'error', 'skipped')",
            name="ck_import_rows_status",
        ),
        sa.ForeignKeyConstraint(
            ["import_job_id", "owner_user_id"],
            ["import_jobs.id", "import_jobs.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "import_job_id",
            "mapping_revision",
            "source_row_number",
            name="uq_import_rows_revision_row",
        ),
    )
    op.create_index(
        "ix_import_rows_job_revision", "import_rows", ["import_job_id", "mapping_revision"]
    )

    op.create_table(
        "export_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("snapshot_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column("byte_size", sa.BigInteger(), nullable=True),
        sa.Column("sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column(
            "manifest_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "warnings_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("downloaded_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("scope IN ('all', 'collection')", name="ck_export_jobs_scope"),
        sa.CheckConstraint(
            "(scope = 'all' AND collection_id IS NULL) OR "
            "(scope = 'collection' AND collection_id IS NOT NULL)",
            name="ck_export_jobs_scope_collection",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'ready', 'failed', 'expired')",
            name="ck_export_jobs_status",
        ),
        sa.CheckConstraint("byte_size IS NULL OR byte_size > 0", name="ck_export_jobs_size"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_export_jobs_id_owner"),
        sa.UniqueConstraint("storage_key", name="uq_export_jobs_storage_key"),
    )
    op.create_index("ix_export_jobs_owner_created", "export_jobs", ["owner_user_id", "created_at"])
    op.create_index("ix_export_jobs_expiry", "export_jobs", ["expires_at", "status"])


def downgrade() -> None:
    op.drop_index("ix_export_jobs_expiry", table_name="export_jobs")
    op.drop_index("ix_export_jobs_owner_created", table_name="export_jobs")
    op.drop_table("export_jobs")
    op.drop_index("ix_import_rows_job_revision", table_name="import_rows")
    op.drop_table("import_rows")
    op.drop_index("ix_import_jobs_expiry", table_name="import_jobs")
    op.drop_index("ix_import_jobs_owner_created", table_name="import_jobs")
    op.drop_table("import_jobs")
