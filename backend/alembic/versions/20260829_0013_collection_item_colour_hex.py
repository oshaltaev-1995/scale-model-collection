"""Add an optional visual shade to collection items.

Revision ID: 20260829_0013
Revises: 20260829_0012
Create Date: 2026-08-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260829_0013"
down_revision: str | None = "20260829_0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("collection_items", sa.Column("colour_hex", sa.String(length=7), nullable=True))
    op.create_check_constraint(
        "ck_collection_items_colour_hex",
        "collection_items",
        "colour_hex IS NULL OR colour_hex ~ '^#[0-9A-F]{6}$'",
    )


def downgrade() -> None:
    op.drop_constraint("ck_collection_items_colour_hex", "collection_items", type_="check")
    op.drop_column("collection_items", "colour_hex")
