"""Add reviewed Catalogue contributions.

Revision ID: 20260903_0018
Revises: 20260902_0017
Create Date: 2026-09-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260903_0018"
down_revision: str | None = "20260902_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_catalogue_reviewer",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_table(
        "catalogue_contributions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contributor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("contribution_type", sa.String(length=24), nullable=False),
        sa.Column("target_catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "proposed_payload_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "target_snapshot_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("evidence_url", sa.String(length=2048), nullable=True),
        sa.Column("evidence_reference", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.String(length=1000), nullable=True),
        sa.Column("resulting_catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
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
            "contribution_type IN ('missing_item', 'correction')",
            name="ck_catalogue_contributions_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'withdrawn')",
            name="ck_catalogue_contributions_status",
        ),
        sa.CheckConstraint(
            "(contribution_type = 'missing_item' AND target_catalogue_item_id IS NULL "
            "AND target_snapshot_json IS NULL) OR "
            "(contribution_type = 'correction' AND target_catalogue_item_id IS NOT NULL "
            "AND target_snapshot_json IS NOT NULL)",
            name="ck_catalogue_contributions_target_shape",
        ),
        sa.CheckConstraint(
            "char_length(btrim(explanation)) > 0",
            name="ck_catalogue_contributions_explanation",
        ),
        sa.CheckConstraint(
            "evidence_url IS NULL OR char_length(btrim(evidence_url)) > 0",
            name="ck_catalogue_contributions_evidence_url",
        ),
        sa.CheckConstraint(
            "evidence_reference IS NULL OR char_length(btrim(evidence_reference)) > 0",
            name="ck_catalogue_contributions_evidence_reference",
        ),
        sa.CheckConstraint(
            "reviewer_user_id IS NULL OR reviewer_user_id <> contributor_user_id",
            name="ck_catalogue_contributions_distinct_reviewer",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
            "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
            "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
            "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
            "(status = 'approved' AND reviewer_user_id IS NOT NULL AND reviewed_at IS NOT NULL "
            "AND resulting_catalogue_item_id IS NOT NULL) OR "
            "(status = 'rejected' AND reviewer_user_id IS NOT NULL AND reviewed_at IS NOT NULL "
            "AND review_note IS NOT NULL AND char_length(btrim(review_note)) > 0 "
            "AND resulting_catalogue_item_id IS NULL)",
            name="ck_catalogue_contributions_review_shape",
        ),
        sa.ForeignKeyConstraint(
            ["contributor_user_id"],
            ["users.id"],
            name="fk_catalogue_contributions_contributor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_catalogue_contributions_reviewer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["target_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_contributions_target",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["resulting_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_contributions_result",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_catalogue_contributions_contributor_created",
        "catalogue_contributions",
        ["contributor_user_id", "created_at"],
    )
    op.create_index(
        "ix_catalogue_contributions_status_created",
        "catalogue_contributions",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_catalogue_contributions_target",
        "catalogue_contributions",
        ["target_catalogue_item_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_catalogue_contributions_target", table_name="catalogue_contributions")
    op.drop_index("ix_catalogue_contributions_status_created", table_name="catalogue_contributions")
    op.drop_index(
        "ix_catalogue_contributions_contributor_created", table_name="catalogue_contributions"
    )
    op.drop_table("catalogue_contributions")
    op.drop_column("users", "is_catalogue_reviewer")
