"""Add controlled Catalogue item merges.

Revision ID: 20260904_0019
Revises: 20260903_0018
Create Date: 2026-09-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260904_0019"
down_revision: str | None = "20260903_0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_DEFERRED_COMPOSITE_FOREIGN_KEYS = (
    (
        "catalogue_article_assignments",
        "fk_catalogue_article_assignments_variant_item",
        ["catalogue_variant_id", "catalogue_item_id"],
        "catalogue_variants",
        ["id", "catalogue_item_id"],
    ),
    (
        "catalogue_price_evidence",
        "fk_catalogue_price_evidence_variant_item",
        ["catalogue_variant_id", "catalogue_item_id"],
        "catalogue_variants",
        ["id", "catalogue_item_id"],
    ),
    (
        "catalogue_price_evidence",
        "fk_catalogue_price_evidence_assignment_item",
        ["article_assignment_id", "catalogue_item_id"],
        "catalogue_article_assignments",
        ["id", "catalogue_item_id"],
    ),
    (
        "catalogue_production_assignments",
        "fk_catalogue_production_assignments_variant_item",
        ["catalogue_variant_id", "catalogue_item_id"],
        "catalogue_variants",
        ["id", "catalogue_item_id"],
    ),
)


def _recreate_evidence_foreign_keys(*, deferrable: bool) -> None:
    for (
        table,
        name,
        local_columns,
        remote_table,
        remote_columns,
    ) in _DEFERRED_COMPOSITE_FOREIGN_KEYS:
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(
            name,
            table,
            remote_table,
            local_columns,
            remote_columns,
            ondelete="CASCADE",
            deferrable=deferrable,
            initially="IMMEDIATE" if deferrable else None,
        )


def upgrade() -> None:
    op.add_column(
        "catalogue_items",
        sa.Column("merged_into_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "catalogue_items",
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_catalogue_items_merged_into",
        "catalogue_items",
        "catalogue_items",
        ["merged_into_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_catalogue_items_not_merged_into_self",
        "catalogue_items",
        "merged_into_id IS NULL OR merged_into_id <> id",
    )
    op.create_check_constraint(
        "ck_catalogue_items_merge_shape",
        "catalogue_items",
        "(merged_into_id IS NULL AND merged_at IS NULL) OR "
        "(merged_into_id IS NOT NULL AND merged_at IS NOT NULL)",
    )
    op.create_index(
        "ix_catalogue_items_merged_into",
        "catalogue_items",
        ["merged_into_id"],
    )
    op.create_table(
        "catalogue_merges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("survivor_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("duplicate_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("preview_sha256", sa.LargeBinary(length=32), nullable=False),
        sa.Column("plan_summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "survivor_item_id <> duplicate_item_id",
            name="ck_catalogue_merges_distinct_items",
        ),
        sa.CheckConstraint(
            "char_length(btrim(reason)) > 0",
            name="ck_catalogue_merges_reason",
        ),
        sa.CheckConstraint(
            "octet_length(preview_sha256) = 32",
            name="ck_catalogue_merges_preview_sha256",
        ),
        sa.ForeignKeyConstraint(
            ["duplicate_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_merges_duplicate",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_catalogue_merges_reviewer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["survivor_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_merges_survivor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("duplicate_item_id", name="uq_catalogue_merges_duplicate"),
    )
    op.create_index("ix_catalogue_merges_survivor", "catalogue_merges", ["survivor_item_id"])
    op.create_index(
        "ix_catalogue_merges_reviewer_created",
        "catalogue_merges",
        ["reviewer_user_id", "created_at"],
    )
    _recreate_evidence_foreign_keys(deferrable=True)


def downgrade() -> None:
    _recreate_evidence_foreign_keys(deferrable=False)
    op.drop_index("ix_catalogue_merges_reviewer_created", table_name="catalogue_merges")
    op.drop_index("ix_catalogue_merges_survivor", table_name="catalogue_merges")
    op.drop_table("catalogue_merges")
    op.drop_index("ix_catalogue_items_merged_into", table_name="catalogue_items")
    op.drop_constraint("ck_catalogue_items_merge_shape", "catalogue_items", type_="check")
    op.drop_constraint("ck_catalogue_items_not_merged_into_self", "catalogue_items", type_="check")
    op.drop_constraint("fk_catalogue_items_merged_into", "catalogue_items", type_="foreignkey")
    op.drop_column("catalogue_items", "merged_at")
    op.drop_column("catalogue_items", "merged_into_id")
