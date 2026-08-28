"""P2.3b packaging history and terminal disposition semantics

Revision ID: 20260828_0011
Revises: 20260828_0010
Create Date: 2026-08-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260828_0011"
down_revision: str | None = "20260828_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _preflight(name: str, query: str) -> None:
    statement = f"""
        DO $$
        BEGIN
            IF EXISTS ({query}) THEN
                RAISE EXCEPTION
                    'P2.3b preflight failed: existing rows violate {name}'
                    USING ERRCODE = '23514', CONSTRAINT = '{name}';
            END IF;
        END
        $$
        """  # noqa: S608 -- identifiers and predicates are migration-owned constants
    op.execute(sa.text(statement))


def upgrade() -> None:
    _preflight(
        "ck_packaging_status",
        "SELECT 1 FROM packaging_records WHERE status NOT IN ('present', 'none', 'unknown')",
    )
    _preflight(
        "ck_collection_items_lifecycle",
        "SELECT 1 FROM collection_items "
        "WHERE lifecycle_status NOT IN ('owned', 'sold', 'exchanged', 'gifted', 'lost')",
    )
    _preflight(
        "ck_dispositions_kind",
        "SELECT 1 FROM dispositions WHERE kind NOT IN ('sale', 'exchange', 'gift', 'lost')",
    )

    op.drop_constraint("ck_packaging_status", "packaging_records", type_="check")
    op.drop_constraint(
        "packaging_records_collection_item_id_key", "packaging_records", type_="unique"
    )
    op.alter_column("packaging_records", "status", new_column_name="presence")
    op.add_column("packaging_records", sa.Column("kind", sa.String(length=20), nullable=True))
    op.add_column("packaging_records", sa.Column("condition", sa.String(length=20), nullable=True))
    op.add_column(
        "packaging_records", sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "packaging_records", sa.Column("void_reason", sa.String(length=500), nullable=True)
    )
    op.execute(sa.text("UPDATE packaging_records SET kind = 'unknown', condition = 'unknown'"))
    op.alter_column("packaging_records", "kind", nullable=False)
    op.alter_column("packaging_records", "condition", nullable=False)
    op.create_check_constraint(
        "ck_packaging_presence",
        "packaging_records",
        "presence IN ('present', 'none', 'unknown')",
    )
    op.create_check_constraint(
        "ck_packaging_kind",
        "packaging_records",
        "kind IN ('original', 'replacement', 'unknown')",
    )
    op.create_check_constraint(
        "ck_packaging_condition",
        "packaging_records",
        "condition IN ('normal', 'damaged', 'unknown')",
    )
    op.create_check_constraint(
        "ck_packaging_dimensions",
        "packaging_records",
        "presence = 'present' OR (kind = 'unknown' AND condition = 'unknown')",
    )
    op.create_check_constraint(
        "ck_packaging_void_state",
        "packaging_records",
        "(voided_at IS NULL AND void_reason IS NULL) OR "
        "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
    )
    op.create_index(
        "ix_packaging_item_current",
        "packaging_records",
        ["collection_item_id", "acquired_end", "acquired_start", "created_at"],
        postgresql_where=sa.text("voided_at IS NULL"),
    )
    op.create_index(
        "ix_packaging_owner_item_history",
        "packaging_records",
        ["owner_user_id", "collection_item_id", "created_at"],
    )

    op.drop_constraint("ck_collection_items_lifecycle", "collection_items", type_="check")
    op.create_check_constraint(
        "ck_collection_items_lifecycle",
        "collection_items",
        "lifecycle_status IN ('owned', 'sold', 'exchanged', 'gifted', 'lost', 'disposed')",
    )
    op.drop_constraint("ck_dispositions_kind", "dispositions", type_="check")
    op.create_check_constraint(
        "ck_dispositions_kind",
        "dispositions",
        "kind IN ('sale', 'exchange', 'gift', 'lost', 'disposed', 'other')",
    )


def downgrade() -> None:
    _preflight(
        "p2_3b_packaging_downgrade_cardinality",
        "SELECT 1 FROM packaging_records GROUP BY collection_item_id HAVING count(*) > 1",
    )
    _preflight(
        "p2_3b_packaging_downgrade_semantics",
        "SELECT 1 FROM packaging_records WHERE kind <> 'unknown' OR condition <> 'unknown' "
        "OR voided_at IS NOT NULL OR void_reason IS NOT NULL",
    )
    _preflight(
        "p2_3b_lifecycle_downgrade",
        "SELECT 1 FROM collection_items WHERE lifecycle_status = 'disposed'",
    )
    _preflight(
        "p2_3b_disposition_downgrade",
        "SELECT 1 FROM dispositions WHERE kind IN ('disposed', 'other')",
    )

    op.drop_constraint("ck_dispositions_kind", "dispositions", type_="check")
    op.create_check_constraint(
        "ck_dispositions_kind",
        "dispositions",
        "kind IN ('sale', 'exchange', 'gift', 'lost')",
    )
    op.drop_constraint("ck_collection_items_lifecycle", "collection_items", type_="check")
    op.create_check_constraint(
        "ck_collection_items_lifecycle",
        "collection_items",
        "lifecycle_status IN ('owned', 'sold', 'exchanged', 'gifted', 'lost')",
    )

    op.drop_index("ix_packaging_owner_item_history", table_name="packaging_records")
    op.drop_index("ix_packaging_item_current", table_name="packaging_records")
    op.drop_constraint("ck_packaging_void_state", "packaging_records", type_="check")
    op.drop_constraint("ck_packaging_dimensions", "packaging_records", type_="check")
    op.drop_constraint("ck_packaging_condition", "packaging_records", type_="check")
    op.drop_constraint("ck_packaging_kind", "packaging_records", type_="check")
    op.drop_constraint("ck_packaging_presence", "packaging_records", type_="check")
    op.drop_column("packaging_records", "void_reason")
    op.drop_column("packaging_records", "voided_at")
    op.drop_column("packaging_records", "condition")
    op.drop_column("packaging_records", "kind")
    op.alter_column("packaging_records", "presence", new_column_name="status")
    op.create_check_constraint(
        "ck_packaging_status",
        "packaging_records",
        "status IN ('present', 'none', 'unknown')",
    )
    op.create_unique_constraint(
        "packaging_records_collection_item_id_key",
        "packaging_records",
        ["collection_item_id"],
    )
