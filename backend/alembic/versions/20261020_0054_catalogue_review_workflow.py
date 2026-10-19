"""Add item-centric Catalogue illustration review and Russian display names.

Revision ID: 20261020_0054
Revises: 20261017_0053
Create Date: 2026-10-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261020_0054"
down_revision: str | None = "20261017_0053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("catalogue_items", sa.Column("display_name_ru", sa.String(240)))
    op.add_column("catalogue_items", sa.Column("normalized_display_name_ru", sa.String(500)))
    op.create_check_constraint(
        "ck_catalogue_items_ru_display_name_shape",
        "catalogue_items",
        "(display_name_ru IS NULL AND normalized_display_name_ru IS NULL) OR "
        "(display_name_ru IS NOT NULL AND char_length(btrim(display_name_ru)) > 0 AND "
        "normalized_display_name_ru IS NOT NULL AND "
        "char_length(btrim(normalized_display_name_ru)) > 0)",
    )
    op.create_index(
        "ix_catalogue_items_ru_display_name",
        "catalogue_items",
        ["normalized_display_name_ru"],
    )

    op.add_column(
        "catalogue_contributions",
        sa.Column("resulting_catalogue_series_id", postgresql.UUID(as_uuid=True)),
    )
    op.create_foreign_key(
        "fk_catalogue_contributions_series_result",
        "catalogue_contributions",
        "catalogue_series",
        ["resulting_catalogue_series_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("ck_catalogue_contributions_type", "catalogue_contributions", type_="check")
    op.drop_constraint(
        "ck_catalogue_contributions_target_shape", "catalogue_contributions", type_="check"
    )
    op.drop_constraint(
        "ck_catalogue_contributions_review_shape", "catalogue_contributions", type_="check"
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_type",
        "catalogue_contributions",
        "contribution_type IN ('missing_item', 'missing_series', 'correction')",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_target_shape",
        "catalogue_contributions",
        "(contribution_type IN ('missing_item', 'missing_series') AND "
        "target_catalogue_item_id IS NULL AND target_snapshot_json IS NULL) OR "
        "(contribution_type = 'correction' AND target_catalogue_item_id IS NOT NULL "
        "AND target_snapshot_json IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL "
        "AND resulting_catalogue_series_id IS NULL) OR "
        "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL "
        "AND resulting_catalogue_series_id IS NULL) OR "
        "(status = 'approved' AND reviewed_at IS NOT NULL AND "
        "((contribution_type IN ('missing_item', 'correction') AND "
        "resulting_catalogue_item_id IS NOT NULL AND resulting_catalogue_series_id IS NULL) OR "
        "(contribution_type = 'missing_series' AND resulting_catalogue_item_id IS NULL AND "
        "resulting_catalogue_series_id IS NOT NULL))) OR "
        "(status = 'rejected' AND reviewed_at IS NOT NULL AND review_note IS NOT NULL "
        "AND char_length(btrim(review_note)) > 0 AND resulting_catalogue_item_id IS NULL "
        "AND resulting_catalogue_series_id IS NULL)",
    )

    op.create_table(
        "catalogue_item_media_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("illustration_attempt_id", postgresql.UUID(as_uuid=True)),
        sa.Column("content_sha256", sa.LargeBinary(32), nullable=False),
        sa.Column("selection_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("comment", sa.String(2000)),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("decision_source", sa.String(32), nullable=False),
        sa.Column("source_ref", sa.String(200)),
        sa.Column("superseded_at", sa.DateTime(timezone=True)),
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
            "decision IN ('suitable', 'replacement_required')",
            name="ck_catalogue_item_media_decisions_decision",
        ),
        sa.CheckConstraint(
            "decision_source IN ('owner', 'catalogue_reviewer', 'historical_manifest')",
            name="ck_catalogue_item_media_decisions_source",
        ),
        sa.CheckConstraint(
            "octet_length(content_sha256) = 32", name="ck_catalogue_item_media_decisions_checksum"
        ),
        sa.CheckConstraint(
            "octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_item_media_decisions_fingerprint",
        ),
        sa.CheckConstraint(
            "comment IS NULL OR char_length(btrim(comment)) > 0",
            name="ck_catalogue_item_media_decisions_comment",
        ),
        sa.CheckConstraint(
            "decision <> 'replacement_required' OR comment IS NOT NULL",
            name="ck_catalogue_item_media_decisions_replacement_comment",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_item_media_decisions_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_item_media_decisions_media",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["illustration_attempt_id"],
            ["catalogue_illustration_attempts.id"],
            name="fk_catalogue_item_media_decisions_attempt",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_catalogue_item_media_decisions_reviewer",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_catalogue_item_media_decisions_active_item",
        "catalogue_item_media_decisions",
        ["catalogue_item_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.create_index(
        "ix_catalogue_item_media_decisions_media",
        "catalogue_item_media_decisions",
        ["catalogue_media_id", "created_at"],
    )
    op.create_index(
        "ix_catalogue_item_media_decisions_item_history",
        "catalogue_item_media_decisions",
        ["catalogue_item_id", "created_at"],
    )

    op.create_table(
        "catalogue_media_cohort_publications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope_kind", sa.String(32), nullable=False),
        sa.Column("scope_key", sa.String(200), nullable=False),
        sa.Column("policy_version", sa.String(80), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("readiness_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("published_by_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revocation_reason", sa.String(1000)),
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
            "scope_kind IN ('series', 'presentation_group')",
            name="ck_catalogue_media_cohort_publications_scope_kind",
        ),
        sa.CheckConstraint(
            "char_length(btrim(scope_key)) > 0",
            name="ck_catalogue_media_cohort_publications_scope_key",
        ),
        sa.CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_catalogue_media_cohort_publications_policy",
        ),
        sa.CheckConstraint(
            "item_count > 0", name="ck_catalogue_media_cohort_publications_item_count"
        ),
        sa.CheckConstraint(
            "octet_length(readiness_fingerprint) = 32",
            name="ck_catalogue_media_cohort_publications_fingerprint",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL AND revoked_by_user_id IS NULL AND revocation_reason IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_by_user_id IS NOT NULL AND "
            "revocation_reason IS NOT NULL AND char_length(btrim(revocation_reason)) > 0)",
            name="ck_catalogue_media_cohort_publications_revocation_shape",
        ),
        sa.ForeignKeyConstraint(
            ["published_by_user_id"],
            ["users.id"],
            name="fk_catalogue_media_cohort_publications_publisher",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_catalogue_media_cohort_publications_revoker",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_catalogue_media_cohort_publications_active_scope",
        "catalogue_media_cohort_publications",
        ["scope_kind", "scope_key"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_catalogue_media_cohort_publications_scope_history",
        "catalogue_media_cohort_publications",
        ["scope_kind", "scope_key", "published_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_media_cohort_publications_scope_history",
        table_name="catalogue_media_cohort_publications",
    )
    op.drop_index(
        "uq_catalogue_media_cohort_publications_active_scope",
        table_name="catalogue_media_cohort_publications",
    )
    op.drop_table("catalogue_media_cohort_publications")
    op.drop_index(
        "ix_catalogue_item_media_decisions_item_history",
        table_name="catalogue_item_media_decisions",
    )
    op.drop_index(
        "ix_catalogue_item_media_decisions_media", table_name="catalogue_item_media_decisions"
    )
    op.drop_index(
        "uq_catalogue_item_media_decisions_active_item",
        table_name="catalogue_item_media_decisions",
    )
    op.drop_table("catalogue_item_media_decisions")

    op.drop_constraint(
        "ck_catalogue_contributions_review_shape", "catalogue_contributions", type_="check"
    )
    op.drop_constraint(
        "ck_catalogue_contributions_target_shape", "catalogue_contributions", type_="check"
    )
    op.drop_constraint("ck_catalogue_contributions_type", "catalogue_contributions", type_="check")
    op.create_check_constraint(
        "ck_catalogue_contributions_type",
        "catalogue_contributions",
        "contribution_type IN ('missing_item', 'correction')",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_target_shape",
        "catalogue_contributions",
        "(contribution_type = 'missing_item' AND target_catalogue_item_id IS NULL "
        "AND target_snapshot_json IS NULL) OR "
        "(contribution_type = 'correction' AND target_catalogue_item_id IS NOT NULL "
        "AND target_snapshot_json IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'approved' AND reviewed_at IS NOT NULL "
        "AND resulting_catalogue_item_id IS NOT NULL) OR "
        "(status = 'rejected' AND reviewed_at IS NOT NULL AND review_note IS NOT NULL "
        "AND char_length(btrim(review_note)) > 0 AND resulting_catalogue_item_id IS NULL)",
    )
    op.drop_constraint(
        "fk_catalogue_contributions_series_result", "catalogue_contributions", type_="foreignkey"
    )
    op.drop_column("catalogue_contributions", "resulting_catalogue_series_id")
    op.drop_index("ix_catalogue_items_ru_display_name", table_name="catalogue_items")
    op.drop_constraint("ck_catalogue_items_ru_display_name_shape", "catalogue_items", type_="check")
    op.drop_column("catalogue_items", "normalized_display_name_ru")
    op.drop_column("catalogue_items", "display_name_ru")
