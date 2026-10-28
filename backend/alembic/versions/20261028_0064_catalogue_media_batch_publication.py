"""Add durable bounded Catalogue media batch publication commands.

Revision ID: 20261028_0064
Revises: 20261028_0063
Create Date: 2026-10-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261028_0064"
down_revision: str | None = "20261028_0063"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_media_batch_publications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("success_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("skipped_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("stale_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("blocked_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failure_code", sa.String(100)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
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
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="ck_catalogue_media_batch_publication_status",
        ),
        sa.CheckConstraint(
            "item_count BETWEEN 1 AND 20",
            name="ck_catalogue_media_batch_publication_item_count",
        ),
        sa.CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_catalogue_media_batch_publication_request_fp",
        ),
        sa.CheckConstraint(
            "success_count >= 0 AND skipped_count >= 0 AND stale_count >= 0 AND "
            "blocked_count >= 0 AND failed_count >= 0 AND "
            "success_count + skipped_count + stale_count + blocked_count + failed_count "
            "<= item_count",
            name="ck_catalogue_media_batch_publication_counts",
        ),
        sa.CheckConstraint(
            "status <> 'completed' OR (completed_at IS NOT NULL AND "
            "success_count + skipped_count + stale_count + blocked_count + failed_count = "
            "item_count)",
            name="ck_catalogue_media_batch_publication_completed",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name="fk_catalogue_media_batch_publication_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_user_id",
            "idempotency_key",
            name="uq_catalogue_media_batch_publication_owner_key",
        ),
    )
    op.create_index(
        "ix_catalogue_media_batch_publication_owner_created",
        "catalogue_media_batch_publications",
        ["owner_user_id", "created_at"],
    )
    op.create_index(
        "ix_catalogue_media_batch_publication_status_created",
        "catalogue_media_batch_publications",
        ["status", "created_at"],
    )

    op.create_table(
        "catalogue_media_batch_publication_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("expected_publication_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("execution_state", sa.String(16), nullable=False),
        sa.Column("intended_result", sa.String(16)),
        sa.Column("result", sa.String(16)),
        sa.Column("outcome_code", sa.String(100)),
        sa.Column(
            "blockers_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True)),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True)),
        sa.Column("public_derivative_id", postgresql.UUID(as_uuid=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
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
            "ordinal BETWEEN 1 AND 20",
            name="ck_catalogue_media_batch_publication_item_ordinal",
        ),
        sa.CheckConstraint(
            "execution_state IN ('queued', 'running', 'verifying', 'completed')",
            name="ck_catalogue_media_batch_publication_item_state",
        ),
        sa.CheckConstraint(
            "result IS NULL OR result IN ('success', 'skipped', 'stale', 'blocked', 'failed')",
            name="ck_catalogue_media_batch_publication_item_result",
        ),
        sa.CheckConstraint(
            "intended_result IS NULL OR intended_result IN ('success', 'skipped')",
            name="ck_catalogue_media_batch_publication_item_intended",
        ),
        sa.CheckConstraint(
            "octet_length(expected_publication_fingerprint) = 32",
            name="ck_catalogue_media_batch_publication_item_expected_fp",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="ck_catalogue_media_batch_publication_item_attempts",
        ),
        sa.CheckConstraint(
            "(execution_state = 'completed' AND result IS NOT NULL AND completed_at IS NOT NULL) "
            "OR (execution_state <> 'completed' AND result IS NULL AND completed_at IS NULL)",
            name="ck_catalogue_media_batch_publication_item_terminal",
        ),
        sa.CheckConstraint(
            "result <> 'success' OR (publication_id IS NOT NULL AND "
            "public_derivative_id IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_catalogue_media_batch_publication_item_success",
        ),
        sa.CheckConstraint(
            "result <> 'skipped' OR (public_derivative_id IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_catalogue_media_batch_publication_item_skipped",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["catalogue_media_batch_publications.id"],
            name="fk_catalogue_media_batch_publication_items_batch",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_media_batch_publication_items_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_batch_publication_items_media",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["catalogue_media_item_publications.id"],
            name="fk_catalogue_media_batch_publication_items_publication",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["public_derivative_id"],
            ["catalogue_media_derivatives.id"],
            name="fk_catalogue_media_batch_publication_items_derivative",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "batch_id",
            "catalogue_item_id",
            name="uq_catalogue_media_batch_publication_item",
        ),
        sa.UniqueConstraint(
            "batch_id",
            "ordinal",
            name="uq_catalogue_media_batch_publication_ordinal",
        ),
    )
    op.create_index(
        "ix_catalogue_media_batch_publication_items_batch_ordinal",
        "catalogue_media_batch_publication_items",
        ["batch_id", "ordinal"],
    )
    op.create_index(
        "ix_catalogue_media_batch_publication_items_state",
        "catalogue_media_batch_publication_items",
        ["execution_state", "updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_media_batch_publication_items_state",
        table_name="catalogue_media_batch_publication_items",
    )
    op.drop_index(
        "ix_catalogue_media_batch_publication_items_batch_ordinal",
        table_name="catalogue_media_batch_publication_items",
    )
    op.drop_table("catalogue_media_batch_publication_items")
    op.drop_index(
        "ix_catalogue_media_batch_publication_status_created",
        table_name="catalogue_media_batch_publications",
    )
    op.drop_index(
        "ix_catalogue_media_batch_publication_owner_created",
        table_name="catalogue_media_batch_publications",
    )
    op.drop_table("catalogue_media_batch_publications")
