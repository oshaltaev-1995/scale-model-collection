"""phase 7 canonical analytics query indexes

Revision ID: 20260823_0007
Revises: 20260823_0006
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0007"
down_revision: str | None = "20260823_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_collection_items_owner_analytics",
        "collection_items",
        ["owner_user_id", "deleted_at", "lifecycle_status", "holding_role", "archived_at"],
    )
    op.create_index(
        "ix_acquisitions_owner_date",
        "acquisitions",
        ["owner_user_id", "date_precision", "date_start"],
    )
    op.create_index(
        "ix_dispositions_owner_history",
        "dispositions",
        ["owner_user_id", "kind", "occurred_precision", "occurred_start"],
        postgresql_where=sa.text("voided_at IS NULL"),
    )
    op.create_index(
        "ix_valuations_owner_history",
        "valuations",
        ["owner_user_id", "currency", "valued_precision", "valued_start", "created_at"],
        postgresql_where=sa.text("voided_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_valuations_owner_history", table_name="valuations")
    op.drop_index("ix_dispositions_owner_history", table_name="dispositions")
    op.drop_index("ix_acquisitions_owner_date", table_name="acquisitions")
    op.drop_index("ix_collection_items_owner_analytics", table_name="collection_items")
