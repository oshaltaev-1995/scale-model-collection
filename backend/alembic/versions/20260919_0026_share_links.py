"""Add revocable Collection and Item bearer share links.

Revision ID: 20260919_0026
Revises: 20260918_0025
Create Date: 2026-09-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260919_0026"
down_revision: str | None = "20260918_0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "share_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("token_hint", sa.String(length=8), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "(collection_id IS NOT NULL AND collection_item_id IS NULL) OR "
            "(collection_id IS NULL AND collection_item_id IS NOT NULL)",
            name="ck_share_links_one_target",
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32",
            name="ck_share_links_token_hash",
        ),
        sa.CheckConstraint(
            "char_length(token_hint) = 8",
            name="ck_share_links_token_hint",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name="fk_share_links_owner",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_share_links_collection_owner",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_share_links_item_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_share_links_token_hash"),
    )
    op.create_index(
        "uq_share_links_active_collection",
        "share_links",
        ["collection_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL AND collection_id IS NOT NULL"),
    )
    op.create_index(
        "uq_share_links_active_item",
        "share_links",
        ["collection_item_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL AND collection_item_id IS NOT NULL"),
    )
    op.create_index(
        "ix_share_links_owner_created",
        "share_links",
        ["owner_user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_share_links_owner_created", table_name="share_links")
    op.drop_index("uq_share_links_active_item", table_name="share_links")
    op.drop_index("uq_share_links_active_collection", table_name="share_links")
    op.drop_table("share_links")
