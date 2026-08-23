"""phase 2 multiple collections and personal items

Revision ID: 20260823_0002
Revises: 20260822_0001
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260823_0002"
down_revision: str | None = "20260822_0001"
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


def _historical_date(prefix: str) -> tuple[sa.Column[object], ...]:
    return (
        sa.Column(f"{prefix}_start", sa.Date(), nullable=True),
        sa.Column(f"{prefix}_end", sa.Date(), nullable=True),
        sa.Column(f"{prefix}_precision", sa.String(length=20), nullable=True),
        sa.Column(f"{prefix}_display_text", sa.String(length=160), nullable=True),
    )


def upgrade() -> None:
    op.add_column("collections", sa.Column("description", sa.Text(), nullable=True))
    op.create_unique_constraint("uq_collections_id_owner", "collections", ["id", "owner_user_id"])
    op.add_column(
        "users", sa.Column("default_collection_id", postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.execute(
        "UPDATE users SET default_collection_id = collections.id "
        "FROM collections WHERE collections.owner_user_id = users.id "
        "AND collections.is_default"
    )
    op.alter_column("users", "default_collection_id", nullable=False)
    op.create_foreign_key(
        "fk_users_default_collection_owner",
        "users",
        "collections",
        ["default_collection_id", "id"],
        ["id", "owner_user_id"],
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "collection_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("sort_order >= 0", name="ck_collection_categories_sort_order"),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "collection_id", name="uq_collection_categories_id_collection"),
        sa.UniqueConstraint("collection_id", "name", name="uq_collection_categories_name"),
    )
    op.create_table(
        "characteristic_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("value_type", sa.String(length=20), nullable=False),
        sa.Column("options_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "value_type IN ('text', 'number', 'boolean', 'date', 'select', 'multi_select')",
            name="ck_characteristic_definitions_type",
        ),
        sa.CheckConstraint("sort_order >= 0", name="ck_characteristic_definitions_sort_order"),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "collection_id", name="uq_characteristic_definitions_id_collection"
        ),
        sa.UniqueConstraint("collection_id", "name", name="uq_characteristic_definitions_name"),
    )
    op.create_table(
        "collection_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=240), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=20), nullable=False),
        sa.Column("holding_role", sa.String(length=20), nullable=False),
        sa.Column("vehicle_type", sa.String(length=100), nullable=True),
        sa.Column("prototype_brand", sa.String(length=160), nullable=True),
        sa.Column("prototype_model", sa.String(length=200), nullable=True),
        sa.Column("model_manufacturer", sa.String(length=160), nullable=True),
        sa.Column("model_number", sa.String(length=100), nullable=True),
        sa.Column("article_number", sa.String(length=100), nullable=True),
        sa.Column("series", sa.String(length=160), nullable=True),
        sa.Column("scale", sa.String(length=32), nullable=True),
        sa.Column("colour", sa.String(length=100), nullable=True),
        *_historical_date("production"),
        sa.Column("condition", sa.String(length=20), nullable=True),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("private_notes", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "lifecycle_status IN ('owned', 'sold', 'exchanged', 'gifted', 'lost')",
            name="ck_collection_items_lifecycle",
        ),
        sa.CheckConstraint(
            "holding_role IN ('collection', 'duplicate')",
            name="ck_collection_items_holding_role",
        ),
        sa.CheckConstraint(
            "condition IS NULL OR condition IN "
            "('mint', 'excellent', 'good', 'fair', 'poor', 'damaged', 'unknown', 'other')",
            name="ck_collection_items_condition",
        ),
        sa.CheckConstraint(
            "production_precision IS NULL OR production_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_collection_items_production_precision",
        ),
        sa.CheckConstraint(
            "production_end IS NULL OR production_start IS NULL "
            "OR production_end >= production_start",
            name="ck_collection_items_production_bounds",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["category_id", "collection_id"],
            ["collection_categories.id", "collection_categories.collection_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "collection_id", name="uq_collection_items_id_collection"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_collection_items_id_owner"),
    )
    op.create_index(
        "ix_collection_items_owner_collection",
        "collection_items",
        ["owner_user_id", "collection_id"],
    )
    op.create_index(
        "ix_collection_items_collection_role",
        "collection_items",
        ["collection_id", "holding_role"],
    )

    op.create_table(
        "acquisitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acquisition_type", sa.String(length=20), nullable=False),
        *_historical_date("date"),
        sa.Column("seller_name", sa.String(length=200), nullable=True),
        sa.Column("source", sa.String(length=300), nullable=True),
        sa.Column("price", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "acquisition_type IN ('purchase', 'gift', 'exchange', 'inheritance', 'other')",
            name="ck_acquisitions_type",
        ),
        sa.CheckConstraint(
            "date_precision IS NULL OR date_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_acquisitions_date_precision",
        ),
        sa.CheckConstraint(
            "date_end IS NULL OR date_start IS NULL OR date_end >= date_start",
            name="ck_acquisitions_date_bounds",
        ),
        sa.CheckConstraint("price IS NULL OR price >= 0", name="ck_acquisitions_price"),
        sa.CheckConstraint(
            "(price IS NULL) = (currency IS NULL)", name="ck_acquisitions_money_pair"
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_item_id"),
    )
    op.create_table(
        "packaging_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_historical_date("acquired"),
        sa.Column("seller_name", sa.String(length=200), nullable=True),
        sa.Column("source", sa.String(length=300), nullable=True),
        sa.Column("acquisition_price", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("status IN ('present', 'none', 'unknown')", name="ck_packaging_status"),
        sa.CheckConstraint(
            "acquired_precision IS NULL OR acquired_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_packaging_date_precision",
        ),
        sa.CheckConstraint(
            "acquired_end IS NULL OR acquired_start IS NULL OR acquired_end >= acquired_start",
            name="ck_packaging_date_bounds",
        ),
        sa.CheckConstraint(
            "acquisition_price IS NULL OR acquisition_price >= 0",
            name="ck_packaging_price",
        ),
        sa.CheckConstraint(
            "(acquisition_price IS NULL) = (currency IS NULL)",
            name="ck_packaging_money_pair",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_item_id"),
    )
    op.create_table(
        "item_characteristic_values",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("definition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "collection_id"],
            ["collection_items.id", "collection_items.collection_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["definition_id", "collection_id"],
            ["characteristic_definitions.id", "characteristic_definitions.collection_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "collection_item_id", "definition_id", name="uq_item_characteristic_value"
        ),
    )


def downgrade() -> None:
    op.drop_table("item_characteristic_values")
    op.drop_table("packaging_records")
    op.drop_table("acquisitions")
    op.drop_index("ix_collection_items_collection_role", table_name="collection_items")
    op.drop_index("ix_collection_items_owner_collection", table_name="collection_items")
    op.drop_table("collection_items")
    op.drop_table("characteristic_definitions")
    op.drop_table("collection_categories")
    op.drop_constraint("fk_users_default_collection_owner", "users", type_="foreignkey")
    op.drop_column("users", "default_collection_id")
    op.drop_constraint("uq_collections_id_owner", "collections", type_="unique")
    op.drop_column("collections", "description")
