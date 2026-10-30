"""Add the optional personal CollectionItem issue number.

Revision ID: 20261030_0068
Revises: 20261029_0067
Create Date: 2026-10-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261030_0068"
down_revision: str | None = "20261029_0067"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("collection_items", sa.Column("issue_number", sa.String(length=64)))


def downgrade() -> None:
    op.drop_column("collection_items", "issue_number")
