"""Index bounded per-item Catalogue media audit ordering.

Revision ID: 20261029_0067
Revises: 20261029_0066
Create Date: 2026-10-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261029_0067"
down_revision: str | None = "20261029_0066"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_catalogue_media_item_created_id",
        "catalogue_media",
        ["catalogue_item_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_catalogue_media_item_created_id", table_name="catalogue_media")
