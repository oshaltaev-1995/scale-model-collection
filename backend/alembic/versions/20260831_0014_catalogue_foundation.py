"""Add the global Catalogue foundation and optional physical-item link.

Revision ID: 20260831_0014
Revises: 20260829_0013
Create Date: 2026-08-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260831_0014"
down_revision: str | None = "20260829_0013"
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
        "catalogue_manufacturers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("normalized_name", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_manufacturers_name"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_name)) > 0",
            name="ck_catalogue_manufacturers_normalized_name",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name", name="uq_catalogue_manufacturers_normalized_name"),
    )
    op.create_table(
        "catalogue_brands",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("normalized_name", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_brands_name"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_name)) > 0",
            name="ck_catalogue_brands_normalized_name",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name", name="uq_catalogue_brands_normalized_name"),
    )
    op.create_table(
        "catalogue_scales",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("denominator", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(length=32), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("denominator > 0", name="ck_catalogue_scales_denominator"),
        sa.CheckConstraint(
            "display_name = '1:' || denominator::text", name="ck_catalogue_scales_display_name"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("denominator", name="uq_catalogue_scales_denominator"),
        sa.UniqueConstraint("display_name", name="uq_catalogue_scales_display_name"),
    )
    op.create_table(
        "catalogue_series",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manufacturer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("normalized_name", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_series_name"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_catalogue_series_normalized_name"
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["catalogue_manufacturers.id"],
            name="fk_catalogue_series_manufacturer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "manufacturer_id", name="uq_catalogue_series_id_manufacturer"),
        sa.UniqueConstraint(
            "manufacturer_id", "normalized_name", name="uq_catalogue_series_manufacturer_name"
        ),
    )
    op.create_index("ix_catalogue_series_manufacturer", "catalogue_series", ["manufacturer_id"])
    op.create_table(
        "catalogue_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manufacturer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("brand_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("series_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("scale_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=240), nullable=False),
        sa.Column("normalized_name", sa.String(length=500), nullable=False),
        sa.Column("article_number", sa.String(length=100), nullable=True),
        sa.Column("issue_number", sa.String(length=64), nullable=True),
        sa.Column("prototype_model", sa.String(length=200), nullable=True),
        sa.Column("colour_name", sa.String(length=100), nullable=True),
        sa.Column("release_date", sa.Date(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_items_name"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_catalogue_items_normalized_name"
        ),
        sa.CheckConstraint(
            "article_number IS NULL OR char_length(btrim(article_number)) > 0",
            name="ck_catalogue_items_article_number",
        ),
        sa.CheckConstraint(
            "issue_number IS NULL OR char_length(btrim(issue_number)) > 0",
            name="ck_catalogue_items_issue_number",
        ),
        sa.ForeignKeyConstraint(
            ["brand_id"],
            ["catalogue_brands.id"],
            name="fk_catalogue_items_brand",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["catalogue_manufacturers.id"],
            name="fk_catalogue_items_manufacturer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["scale_id"],
            ["catalogue_scales.id"],
            name="fk_catalogue_items_scale",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "manufacturer_id"],
            ["catalogue_series.id", "catalogue_series.manufacturer_id"],
            name="fk_catalogue_items_series_manufacturer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_catalogue_items_brand", "catalogue_items", ["brand_id"])
    op.create_index("ix_catalogue_items_manufacturer", "catalogue_items", ["manufacturer_id"])
    op.create_index("ix_catalogue_items_scale", "catalogue_items", ["scale_id"])
    op.create_index("ix_catalogue_items_series", "catalogue_items", ["series_id"])
    op.create_index(
        "uq_catalogue_items_series_issue",
        "catalogue_items",
        ["series_id", "issue_number"],
        unique=True,
        postgresql_where=sa.text("series_id IS NOT NULL AND issue_number IS NOT NULL"),
    )
    op.create_table(
        "catalogue_aliases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("value", sa.String(length=240), nullable=False),
        sa.Column("normalized_value", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("char_length(btrim(value)) > 0", name="ck_catalogue_aliases_value"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_value)) > 0",
            name="ck_catalogue_aliases_normalized_value",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_aliases_item",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "catalogue_item_id", "normalized_value", name="uq_catalogue_aliases_item_value"
        ),
    )
    op.create_index(
        "ix_catalogue_aliases_normalized_value", "catalogue_aliases", ["normalized_value"]
    )
    op.add_column(
        "collection_items",
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_collection_items_catalogue_item",
        "collection_items",
        "catalogue_items",
        ["catalogue_item_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_collection_items_catalogue_item", "collection_items", ["catalogue_item_id"])


def downgrade() -> None:
    op.drop_index("ix_collection_items_catalogue_item", table_name="collection_items")
    op.drop_constraint("fk_collection_items_catalogue_item", "collection_items", type_="foreignkey")
    op.drop_column("collection_items", "catalogue_item_id")
    op.drop_index("ix_catalogue_aliases_normalized_value", table_name="catalogue_aliases")
    op.drop_table("catalogue_aliases")
    op.drop_index("uq_catalogue_items_series_issue", table_name="catalogue_items")
    op.drop_index("ix_catalogue_items_series", table_name="catalogue_items")
    op.drop_index("ix_catalogue_items_scale", table_name="catalogue_items")
    op.drop_index("ix_catalogue_items_manufacturer", table_name="catalogue_items")
    op.drop_index("ix_catalogue_items_brand", table_name="catalogue_items")
    op.drop_table("catalogue_items")
    op.drop_index("ix_catalogue_series_manufacturer", table_name="catalogue_series")
    op.drop_table("catalogue_series")
    op.drop_table("catalogue_scales")
    op.drop_table("catalogue_brands")
    op.drop_table("catalogue_manufacturers")
