"""Add durable exact Catalogue-logo operation commands.

Revision ID: 20261028_0065
Revises: 20261028_0064
Create Date: 2026-10-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261028_0065"
down_revision: str | None = "20261028_0064"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_logo_operations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_kind", sa.String(16), nullable=False),
        sa.Column("request_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("target_kind", sa.String(32), nullable=False),
        sa.Column("target_key", sa.String(200), nullable=False),
        sa.Column("logo_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expected_active_logo_id", postgresql.UUID(as_uuid=True)),
        sa.Column("expected_content_sha256", sa.LargeBinary(32)),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("result_code", sa.String(100)),
        sa.Column("failure_code", sa.String(100)),
        sa.Column("retryable", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "reconciliation_required", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("original_storage_key", sa.String(500)),
        sa.Column("display_storage_key", sa.String(500)),
        sa.Column("execution_token", postgresql.UUID(as_uuid=True)),
        sa.Column("processing_lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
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
            "operation_kind IN ('activate', 'disable')",
            name="ck_catalogue_logo_operations_kind",
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_upload', 'processing', 'activated', 'succeeded', "
            "'succeeded_preview_unavailable', 'failed', 'stale')",
            name="ck_catalogue_logo_operations_status",
        ),
        sa.CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_catalogue_logo_operations_request_fp",
        ),
        sa.CheckConstraint(
            "expected_content_sha256 IS NULL OR octet_length(expected_content_sha256) = 32",
            name="ck_catalogue_logo_operations_expected_checksum",
        ),
        sa.CheckConstraint(
            "(operation_kind = 'activate' AND expected_content_sha256 IS NOT NULL) OR "
            "(operation_kind = 'disable' AND expected_content_sha256 IS NULL)",
            name="ck_catalogue_logo_operations_command_shape",
        ),
        sa.CheckConstraint(
            "status NOT IN ('succeeded', 'succeeded_preview_unavailable') OR "
            "completed_at IS NOT NULL",
            name="ck_catalogue_logo_operations_completion",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name="fk_catalogue_logo_operations_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["logo_id"],
            ["catalogue_logos.id"],
            name="fk_catalogue_logo_operations_logo",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expected_active_logo_id"],
            ["catalogue_logos.id"],
            name="fk_catalogue_logo_operations_expected_active",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_user_id",
            "idempotency_key",
            name="uq_catalogue_logo_operations_owner_key",
        ),
    )
    op.create_index(
        "ix_catalogue_logo_operations_target_created",
        "catalogue_logo_operations",
        ["target_kind", "target_key", "created_at"],
    )
    op.create_index(
        "ix_catalogue_logo_operations_status_updated",
        "catalogue_logo_operations",
        ["status", "updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_logo_operations_status_updated", table_name="catalogue_logo_operations"
    )
    op.drop_index(
        "ix_catalogue_logo_operations_target_created", table_name="catalogue_logo_operations"
    )
    op.drop_table("catalogue_logo_operations")
