"""Remember the chosen catalogue variation on each physical copy.

Revision ID: 20261221_0087
Revises: 20261213_0086
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261221_0087"
down_revision: str | None = "20261213_0086"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Old descriptions are user text and cannot identify an exact catalogue combination.
    op.add_column(
        "collection_items",
        sa.Column("catalogue_selection", postgresql.JSONB(none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("collection_items", "catalogue_selection")
