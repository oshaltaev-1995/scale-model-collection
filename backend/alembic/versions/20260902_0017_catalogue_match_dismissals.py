"""Add durable evidence-specific Catalogue match dismissals.

Revision ID: 20260902_0017
Revises: 20260901_0016
Create Date: 2026-09-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260902_0017"
down_revision: str | None = "20260901_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_match_dismissals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_sha256", sa.LargeBinary(length=32), nullable=False),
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
            "octet_length(candidate_sha256) = 32",
            name="ck_catalogue_match_dismissals_candidate_sha256",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_match_dismissals_candidate",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_catalogue_match_dismissals_item_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "collection_item_id",
            "catalogue_item_id",
            name="uq_catalogue_match_dismissals_item_candidate",
        ),
    )
    op.create_index(
        "ix_catalogue_match_dismissals_owner_item",
        "catalogue_match_dismissals",
        ["owner_user_id", "collection_item_id"],
    )
    op.create_index(
        "ix_catalogue_match_dismissals_candidate",
        "catalogue_match_dismissals",
        ["catalogue_item_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_match_dismissals_candidate",
        table_name="catalogue_match_dismissals",
    )
    op.drop_index(
        "ix_catalogue_match_dismissals_owner_item",
        table_name="catalogue_match_dismissals",
    )
    op.drop_table("catalogue_match_dismissals")
