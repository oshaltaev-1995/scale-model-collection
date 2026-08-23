"""phase 3 valuations lifecycle history and controlled deletion

Revision ID: 20260823_0003
Revises: 20260823_0002
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260823_0003"
down_revision: str | None = "20260823_0002"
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
        sa.Column(f"{prefix}_precision", sa.String(length=20), nullable=False),
        sa.Column(f"{prefix}_display_text", sa.String(length=160), nullable=True),
    )


def upgrade() -> None:
    op.add_column(
        "collection_items", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "collection_items", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "collection_items", sa.Column("purge_after", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        "ck_collection_items_archive_terminal",
        "collection_items",
        "archived_at IS NULL OR lifecycle_status <> 'owned'",
    )
    op.create_check_constraint(
        "ck_collection_items_deletion_state",
        "collection_items",
        "(deleted_at IS NULL AND purge_after IS NULL) OR "
        "(deleted_at IS NOT NULL AND purge_after IS NOT NULL AND archived_at IS NOT NULL)",
    )
    op.create_index(
        "ix_collection_items_collection_state",
        "collection_items",
        ["collection_id", "lifecycle_status", "archived_at", "deleted_at"],
    )

    op.create_table(
        "valuations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        *_historical_date("valued"),
        sa.Column("amount", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("source", sa.String(length=300), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("supersedes_valuation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("amount >= 0", name="ck_valuations_amount"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_valuations_currency"),
        sa.CheckConstraint(
            "valued_precision IN ('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_valuations_date_precision",
        ),
        sa.CheckConstraint(
            "valued_end IS NULL OR valued_start IS NULL OR valued_end >= valued_start",
            name="ck_valuations_date_bounds",
        ),
        sa.CheckConstraint(
            "(voided_at IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
            name="ck_valuations_void_state",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_valuation_id", "collection_item_id"],
            ["valuations.id", "valuations.collection_item_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "collection_item_id", name="uq_valuations_id_item"),
        sa.UniqueConstraint("supersedes_valuation_id", name="uq_valuations_one_superseder"),
    )
    op.create_index(
        "ix_valuations_item_current",
        "valuations",
        ["collection_item_id", "currency", "valued_end", "valued_start", "created_at"],
    )

    op.create_table(
        "dispositions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        *_historical_date("occurred"),
        sa.Column("amount", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("counterparty", sa.String(length=300), nullable=True),
        sa.Column("channel", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("prior_holding_role", sa.String(length=20), nullable=False),
        sa.Column("correction_of_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_reason", sa.String(length=500), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "kind IN ('sale', 'exchange', 'gift', 'lost')", name="ck_dispositions_kind"
        ),
        sa.CheckConstraint(
            "prior_holding_role IN ('collection', 'duplicate')",
            name="ck_dispositions_prior_holding_role",
        ),
        sa.CheckConstraint(
            "occurred_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_dispositions_date_precision",
        ),
        sa.CheckConstraint(
            "occurred_end IS NULL OR occurred_start IS NULL OR occurred_end >= occurred_start",
            name="ck_dispositions_date_bounds",
        ),
        sa.CheckConstraint("amount IS NULL OR amount >= 0", name="ck_dispositions_amount"),
        sa.CheckConstraint(
            "(amount IS NULL) = (currency IS NULL)", name="ck_dispositions_money_pair"
        ),
        sa.CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_dispositions_currency"
        ),
        sa.CheckConstraint(
            "kind = 'sale' OR amount IS NULL", name="ck_dispositions_sale_money_only"
        ),
        sa.CheckConstraint(
            "(voided_at IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
            name="ck_dispositions_void_state",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["correction_of_id", "collection_item_id"],
            ["dispositions.id", "dispositions.collection_item_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "collection_item_id", name="uq_dispositions_id_item"),
    )
    op.create_index(
        "uq_dispositions_one_active_item",
        "dispositions",
        ["collection_item_id"],
        unique=True,
        postgresql_where=sa.text("voided_at IS NULL"),
    )
    op.create_index(
        "ix_dispositions_item_date",
        "dispositions",
        ["collection_item_id", "occurred_start", "created_at"],
    )

    op.create_table(
        "custom_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        *_historical_date("occurred"),
        sa.Column("title", sa.String(length=240), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "event_type IN "
            "('restoration', 'repair', 'defect', 'replaced_part', 'provenance', 'note', 'other')",
            name="ck_custom_events_type",
        ),
        sa.CheckConstraint(
            "occurred_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_custom_events_date_precision",
        ),
        sa.CheckConstraint(
            "occurred_end IS NULL OR occurred_start IS NULL OR occurred_end >= occurred_start",
            name="ck_custom_events_date_bounds",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_custom_events_item_date",
        "custom_events",
        ["collection_item_id", "occurred_start", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_custom_events_item_date", table_name="custom_events")
    op.drop_table("custom_events")
    op.drop_index("ix_dispositions_item_date", table_name="dispositions")
    op.drop_index("uq_dispositions_one_active_item", table_name="dispositions")
    op.drop_table("dispositions")
    op.drop_index("ix_valuations_item_current", table_name="valuations")
    op.drop_table("valuations")
    op.drop_index("ix_collection_items_collection_state", table_name="collection_items")
    op.drop_constraint("ck_collection_items_deletion_state", "collection_items", type_="check")
    op.drop_constraint("ck_collection_items_archive_terminal", "collection_items", type_="check")
    op.drop_column("collection_items", "purge_after")
    op.drop_column("collection_items", "deleted_at")
    op.drop_column("collection_items", "archived_at")
