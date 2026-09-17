"""Add shallow reply and edit structure to public Item comments.

Revision ID: 20260925_0032
Revises: 20260924_0031
Create Date: 2026-09-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260925_0032"
down_revision: str | None = "20260924_0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "public_item_comments",
        sa.Column("parent_comment_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "public_item_comments",
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(
        "fk_public_item_comments_author_profile",
        "public_item_comments",
        type_="foreignkey",
    )
    op.alter_column("public_item_comments", "author_public_profile_id", nullable=True)
    op.create_foreign_key(
        "fk_public_item_comments_author_profile",
        "public_item_comments",
        "public_profiles",
        ["author_public_profile_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_public_item_comments_id_item",
        "public_item_comments",
        ["id", "collection_item_id"],
    )
    op.create_foreign_key(
        "fk_public_item_comments_parent_same_item",
        "public_item_comments",
        "public_item_comments",
        ["parent_comment_id", "collection_item_id"],
        ["id", "collection_item_id"],
        ondelete="NO ACTION",
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_index(
        "ix_public_item_comments_parent_created",
        "public_item_comments",
        ["parent_comment_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_public_item_comments_parent_created",
        table_name="public_item_comments",
    )
    op.drop_constraint(
        "fk_public_item_comments_parent_same_item",
        "public_item_comments",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_public_item_comments_id_item",
        "public_item_comments",
        type_="unique",
    )
    op.drop_constraint(
        "fk_public_item_comments_author_profile",
        "public_item_comments",
        type_="foreignkey",
    )
    op.execute("DELETE FROM public_item_comments WHERE author_public_profile_id IS NULL")
    op.alter_column("public_item_comments", "author_public_profile_id", nullable=False)
    op.create_foreign_key(
        "fk_public_item_comments_author_profile",
        "public_item_comments",
        "public_profiles",
        ["author_public_profile_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_column("public_item_comments", "edited_at")
    op.drop_column("public_item_comments", "parent_comment_id")
