"""Add flat public Item comments.

Revision ID: 20260924_0031
Revises: 20260923_0030
Create Date: 2026-09-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260924_0031"
down_revision: str | None = "20260923_0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "public_item_comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_public_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "char_length(btrim(body)) BETWEEN 1 AND 2000",
            name="ck_public_item_comments_body",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_public_item_comments_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_public_item_comments_author_profile",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_public_item_comments_item_created",
        "public_item_comments",
        ["collection_item_id", "created_at", "id"],
    )
    op.create_index(
        "ix_public_item_comments_author",
        "public_item_comments",
        ["author_public_profile_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_public_item_comments_author", table_name="public_item_comments")
    op.drop_index("ix_public_item_comments_item_created", table_name="public_item_comments")
    op.drop_table("public_item_comments")
