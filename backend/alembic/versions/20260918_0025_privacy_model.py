"""Add privacy-first resource visibility preferences.

Revision ID: 20260918_0025
Revises: 20260917_0024
Create Date: 2026-09-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260918_0025"
down_revision: str | None = "20260917_0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "wishlist_visibility",
            sa.String(length=16),
            server_default=sa.text("'private'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_users_wishlist_visibility",
        "users",
        "wishlist_visibility IN ('private', 'public')",
    )

    op.add_column(
        "collections",
        sa.Column(
            "visibility",
            sa.String(length=16),
            server_default=sa.text("'private'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_collections_visibility",
        "collections",
        "visibility IN ('private', 'public')",
    )
    op.create_index(
        "ix_collections_owner_visibility_archived",
        "collections",
        ["owner_user_id", "visibility", "archived_at"],
    )

    op.add_column(
        "collection_items",
        sa.Column(
            "visibility",
            sa.String(length=16),
            server_default=sa.text("'private'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_collection_items_visibility",
        "collection_items",
        "visibility IN ('private', 'public')",
    )
    op.create_index(
        "ix_collection_items_owner_visibility_state",
        "collection_items",
        ["owner_user_id", "visibility", "archived_at", "deleted_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_collection_items_owner_visibility_state", table_name="collection_items")
    op.drop_constraint("ck_collection_items_visibility", "collection_items", type_="check")
    op.drop_column("collection_items", "visibility")

    op.drop_index("ix_collections_owner_visibility_archived", table_name="collections")
    op.drop_constraint("ck_collections_visibility", "collections", type_="check")
    op.drop_column("collections", "visibility")

    op.drop_constraint("ck_users_wishlist_visibility", "users", type_="check")
    op.drop_column("users", "wishlist_visibility")
