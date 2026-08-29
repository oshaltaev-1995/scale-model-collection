"""P2.9 private user Tags

Revision ID: 20260829_0012
Revises: 20260828_0011
Create Date: 2026-08-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260829_0012"
down_revision: str | None = "20260828_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("normalized_name", sa.String(length=400), nullable=False),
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
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_tags_name_nonblank"),
        sa.CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_tags_normalized_name_nonblank"
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "owner_user_id", name="uq_tags_id_owner"),
        sa.UniqueConstraint(
            "owner_user_id", "normalized_name", name="uq_tags_owner_normalized_name"
        ),
    )
    op.create_table(
        "collection_item_tags",
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tag_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_collection_item_tags_item_owner",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id", "owner_user_id"],
            ["tags.id", "tags.owner_user_id"],
            name="fk_collection_item_tags_tag_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("collection_item_id", "tag_id"),
    )
    op.create_index(
        "ix_collection_item_tags_owner_tag_item",
        "collection_item_tags",
        ["owner_user_id", "tag_id", "collection_item_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_collection_item_tags_owner_tag_item", table_name="collection_item_tags")
    op.drop_table("collection_item_tags")
    op.drop_table("tags")
