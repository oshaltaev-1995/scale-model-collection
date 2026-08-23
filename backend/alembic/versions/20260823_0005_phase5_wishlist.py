"""phase 5 wishlist and conversion provenance

Revision ID: 20260823_0005
Revises: 20260823_0004
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260823_0005"
down_revision: str | None = "20260823_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "wishlist_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=240), nullable=False),
        sa.Column("manufacturer", sa.String(length=160), nullable=True),
        sa.Column("model_number", sa.String(length=100), nullable=True),
        sa.Column("article_number", sa.String(length=100), nullable=True),
        sa.Column("scale", sa.String(length=32), nullable=True),
        sa.Column("desired_variant", sa.String(length=500), nullable=True),
        sa.Column("desired_condition", sa.String(length=100), nullable=True),
        sa.Column("maximum_price", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("priority", sa.String(length=16), server_default="normal", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("target_collection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fulfilled_collection_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("priority IN ('low', 'normal', 'high')", name="ck_wishlist_priority"),
        sa.CheckConstraint("maximum_price IS NULL OR maximum_price >= 0", name="ck_wishlist_price"),
        sa.CheckConstraint(
            "(maximum_price IS NULL) = (currency IS NULL)", name="ck_wishlist_money_pair"
        ),
        sa.CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_wishlist_currency"
        ),
        sa.CheckConstraint(
            "(fulfilled_at IS NULL) = (fulfilled_collection_item_id IS NULL)",
            name="ck_wishlist_fulfilled_link",
        ),
        sa.CheckConstraint(
            "fulfilled_at IS NULL OR dismissed_at IS NULL",
            name="ck_wishlist_single_terminal_state",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_collection_id"], ["collections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["fulfilled_collection_item_id", "user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "fulfilled_collection_item_id", name="uq_wishlist_fulfilled_collection_item"
        ),
    )
    op.create_index(
        "ix_wishlist_owner_state",
        "wishlist_items",
        ["user_id", "fulfilled_at", "dismissed_at", "deleted_at"],
    )
    op.create_index(
        "ix_wishlist_owner_priority",
        "wishlist_items",
        ["user_id", "priority", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_wishlist_owner_priority", table_name="wishlist_items")
    op.drop_index("ix_wishlist_owner_state", table_name="wishlist_items")
    op.drop_table("wishlist_items")
