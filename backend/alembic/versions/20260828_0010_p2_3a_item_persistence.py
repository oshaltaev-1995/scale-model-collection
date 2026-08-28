"""P2.3a CollectionItem lifecycle and persistence integrity

Revision ID: 20260828_0010
Revises: 20260828_0009
Create Date: 2026-08-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260828_0010"
down_revision: str | None = "20260828_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _historical_date_shape(prefix: str, *, optional: bool) -> str:
    start = f"{prefix}_start"
    end = f"{prefix}_end"
    precision = f"{prefix}_precision"
    display = f"{prefix}_display_text"
    shapes = (
        f"({precision} = 'unknown' AND {start} IS NULL AND {end} IS NULL) OR "
        f"({precision} = 'exact_day' AND {start} IS NOT NULL "
        f"AND ({end} IS NULL OR {end} = {start})) OR "
        f"({precision} = 'month' AND {start} IS NOT NULL "
        f"AND EXTRACT(DAY FROM {start}) = 1 AND {end} IS NOT NULL AND {end} >= {start} "
        f"AND {end} = (date_trunc('month', {end}) + INTERVAL '1 month' "
        f"- INTERVAL '1 day')::date) OR "
        f"({precision} = 'year' AND {start} IS NOT NULL "
        f"AND EXTRACT(MONTH FROM {start}) = 1 AND EXTRACT(DAY FROM {start}) = 1 "
        f"AND {end} = ({start} + INTERVAL '1 year' - INTERVAL '1 day')::date) OR "
        f"({precision} = 'range' AND {start} IS NOT NULL "
        f"AND {end} IS NOT NULL AND {end} >= {start}) OR "
        f"({precision} = 'approximate' AND {start} IS NOT NULL "
        f"AND ({end} IS NULL OR {end} >= {start}) "
        f"AND {display} IS NOT NULL AND btrim({display}) <> '')"
    )
    if not optional:
        return shapes
    return (
        f"({start} IS NULL AND {end} IS NULL AND {precision} IS NULL "
        f"AND {display} IS NULL) OR ({precision} IS NOT NULL AND ({shapes}))"
    )


DATE_SHAPES = (
    (
        "collection_items",
        "ck_collection_items_production_shape",
        _historical_date_shape("production", optional=True),
    ),
    ("acquisitions", "ck_acquisitions_date_shape", _historical_date_shape("date", optional=True)),
    (
        "packaging_records",
        "ck_packaging_acquired_shape",
        _historical_date_shape("acquired", optional=True),
    ),
    ("valuations", "ck_valuations_valued_shape", _historical_date_shape("valued", optional=False)),
    (
        "dispositions",
        "ck_dispositions_occurred_shape",
        _historical_date_shape("occurred", optional=False),
    ),
    (
        "custom_events",
        "ck_custom_events_occurred_shape",
        _historical_date_shape("occurred", optional=False),
    ),
)

CURRENCY_SHAPES = (
    ("acquisitions", "ck_acquisitions_currency", "currency IS NULL OR currency ~ '^[A-Z]{3}$'"),
    (
        "packaging_records",
        "ck_packaging_currency",
        "currency IS NULL OR currency ~ '^[A-Z]{3}$'",
    ),
)


def _preflight(table_name: str, constraint_name: str, valid_condition: str) -> None:
    statement = f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {table_name} WHERE NOT ({valid_condition})) THEN
                RAISE EXCEPTION
                    'P2.3a preflight failed: existing rows violate {constraint_name}'
                    USING ERRCODE = '23514', CONSTRAINT = '{constraint_name}';
            END IF;
        END
        $$
        """  # noqa: S608 -- identifiers and conditions are migration-owned constants
    op.execute(sa.text(statement))


def upgrade() -> None:
    for table_name, constraint_name, valid_condition in (*DATE_SHAPES, *CURRENCY_SHAPES):
        _preflight(table_name, constraint_name, valid_condition)

    op.drop_constraint(
        "wishlist_items_fulfilled_collection_item_id_user_id_fkey",
        "wishlist_items",
        type_="foreignkey",
    )
    op.drop_constraint("ck_wishlist_fulfilled_link", "wishlist_items", type_="check")
    op.create_check_constraint(
        "ck_wishlist_fulfilled_link",
        "wishlist_items",
        "fulfilled_collection_item_id IS NULL OR fulfilled_at IS NOT NULL",
    )
    op.create_foreign_key(
        "fk_wishlist_fulfilled_collection_item_owner",
        "wishlist_items",
        "collection_items",
        ["fulfilled_collection_item_id", "user_id"],
        ["id", "owner_user_id"],
        ondelete="SET NULL (fulfilled_collection_item_id)",
    )

    for table_name, constraint_name, valid_condition in DATE_SHAPES:
        op.create_check_constraint(constraint_name, table_name, valid_condition)
    for table_name, constraint_name, valid_condition in CURRENCY_SHAPES:
        op.create_check_constraint(constraint_name, table_name, valid_condition)


def downgrade() -> None:
    for table_name, constraint_name, _valid_condition in reversed(CURRENCY_SHAPES):
        op.drop_constraint(constraint_name, table_name, type_="check")
    for table_name, constraint_name, _valid_condition in reversed(DATE_SHAPES):
        op.drop_constraint(constraint_name, table_name, type_="check")

    op.drop_constraint(
        "fk_wishlist_fulfilled_collection_item_owner",
        "wishlist_items",
        type_="foreignkey",
    )
    op.drop_constraint("ck_wishlist_fulfilled_link", "wishlist_items", type_="check")
    _preflight(
        "wishlist_items",
        "ck_wishlist_fulfilled_link",
        "(fulfilled_at IS NULL) = (fulfilled_collection_item_id IS NULL)",
    )
    op.create_check_constraint(
        "ck_wishlist_fulfilled_link",
        "wishlist_items",
        "(fulfilled_at IS NULL) = (fulfilled_collection_item_id IS NULL)",
    )
    op.create_foreign_key(
        "wishlist_items_fulfilled_collection_item_id_user_id_fkey",
        "wishlist_items",
        "collection_items",
        ["fulfilled_collection_item_id", "user_id"],
        ["id", "owner_user_id"],
        ondelete="RESTRICT",
    )
