"""Add owner-controlled CollectionItem exchange offers.

Revision ID: 20261005_0044
Revises: 20261005_0043
Create Date: 2026-10-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261005_0044"
down_revision: str | None = "20261005_0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "collection_item_exchange_offers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_collection_item_exchange_offers_item_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "collection_item_id",
            name="uq_collection_item_exchange_offers_item",
        ),
    )
    op.create_index(
        "ix_collection_item_exchange_offers_owner_created",
        "collection_item_exchange_offers",
        ["owner_user_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_collection_item_exchange_offers_owner_created",
        table_name="collection_item_exchange_offers",
    )
    op.drop_table("collection_item_exchange_offers")
