"""Link Wishlist entries to Catalogue identities.

Revision ID: 20261021_0056
Revises: 20261021_0055
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261021_0056"
down_revision: str | None = "20261021_0055"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("wishlist_items", sa.Column("series", sa.String(length=160), nullable=True))
    op.add_column(
        "wishlist_items",
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_wishlist_items_catalogue_item",
        "wishlist_items",
        "catalogue_items",
        ["catalogue_item_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_wishlist_items_catalogue_item",
        "wishlist_items",
        ["catalogue_item_id"],
    )
    op.create_index(
        "uq_wishlist_items_active_catalogue_item",
        "wishlist_items",
        ["user_id", "catalogue_item_id"],
        unique=True,
        postgresql_where=sa.text(
            "catalogue_item_id IS NOT NULL AND fulfilled_at IS NULL "
            "AND dismissed_at IS NULL AND deleted_at IS NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_wishlist_items_active_catalogue_item", table_name="wishlist_items")
    op.drop_index("ix_wishlist_items_catalogue_item", table_name="wishlist_items")
    op.drop_constraint("fk_wishlist_items_catalogue_item", "wishlist_items", type_="foreignkey")
    op.drop_column("wishlist_items", "catalogue_item_id")
    op.drop_column("wishlist_items", "series")
