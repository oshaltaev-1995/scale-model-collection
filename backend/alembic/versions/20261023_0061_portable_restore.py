"""Add tenant-owned Portable ZIP restore jobs.

Revision ID: 20261023_0061
Revises: 20261022_0060
Create Date: 2026-10-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261023_0061"
down_revision: str | None = "20261022_0060"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "portable_restore_jobs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("source_storage_key", sa.String(length=500), nullable=False),
        sa.Column("source_sha256", sa.LargeBinary(length=32), nullable=True),
        sa.Column("source_byte_size", sa.BigInteger(), nullable=True),
        sa.Column(
            "preview_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "result_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("requested_collection_name", sa.String(length=200), nullable=True),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("source_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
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
            "status IN ('awaiting_upload', 'uploaded', 'inspecting', 'ready_to_apply', "
            "'applying', 'completed', 'failed', 'expired')",
            name="ck_portable_restore_jobs_status",
        ),
        sa.CheckConstraint(
            "source_byte_size IS NULL OR source_byte_size > 0",
            name="ck_portable_restore_jobs_size",
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_portable_restore_jobs_id_owner"),
        sa.UniqueConstraint("source_storage_key", name="uq_portable_restore_jobs_source_key"),
    )
    op.create_index(
        "ix_portable_restore_jobs_owner_created",
        "portable_restore_jobs",
        ["owner_user_id", "created_at"],
    )
    op.create_index(
        "ix_portable_restore_jobs_expiry",
        "portable_restore_jobs",
        ["source_expires_at", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_portable_restore_jobs_expiry", table_name="portable_restore_jobs")
    op.drop_index("ix_portable_restore_jobs_owner_created", table_name="portable_restore_jobs")
    op.drop_table("portable_restore_jobs")
