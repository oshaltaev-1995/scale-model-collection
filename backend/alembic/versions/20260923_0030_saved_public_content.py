"""Add private bookmarks for canonical public content.

Revision ID: 20260923_0030
Revises: 20260922_0029
Create Date: 2026-09-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260923_0030"
down_revision: str | None = "20260922_0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "saved_public_content",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(collection_id IS NOT NULL AND collection_item_id IS NULL) OR "
            "(collection_id IS NULL AND collection_item_id IS NOT NULL)",
            name="ck_saved_public_content_one_target",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_saved_public_content_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id"],
            ["collections.id"],
            name="fk_saved_public_content_collection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_saved_public_content_item",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "collection_id",
            name="uq_saved_public_content_user_collection",
        ),
        sa.UniqueConstraint(
            "user_id",
            "collection_item_id",
            name="uq_saved_public_content_user_item",
        ),
    )
    op.create_index(
        "ix_saved_public_content_user_created",
        "saved_public_content",
        ["user_id", "created_at", "id"],
    )
    op.create_index(
        "ix_saved_public_content_collection",
        "saved_public_content",
        ["collection_id"],
    )
    op.create_index(
        "ix_saved_public_content_item",
        "saved_public_content",
        ["collection_item_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_saved_public_content_item", table_name="saved_public_content")
    op.drop_index("ix_saved_public_content_collection", table_name="saved_public_content")
    op.drop_index("ix_saved_public_content_user_created", table_name="saved_public_content")
    op.drop_table("saved_public_content")
