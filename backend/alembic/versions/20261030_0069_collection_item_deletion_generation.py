"""Add exact CollectionItem deletion generations and mistaken-entry state.

Revision ID: 20261030_0069
Revises: 20261030_0068
Create Date: 2026-10-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261030_0069"
down_revision: str | None = "20261030_0068"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "collection_items",
        sa.Column(
            "deletion_generation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.drop_constraint(
        "ck_collection_items_deletion_state",
        "collection_items",
        type_="check",
    )
    op.create_check_constraint(
        "ck_collection_items_deletion_state",
        "collection_items",
        "(deleted_at IS NULL AND purge_after IS NULL) OR "
        "(deleted_at IS NOT NULL AND purge_after IS NOT NULL AND "
        "((lifecycle_status = 'owned' AND archived_at IS NULL) OR "
        "(lifecycle_status <> 'owned' AND archived_at IS NOT NULL)))",
    )


def downgrade() -> None:
    # The former constraint cannot represent an owned mistaken-entry tombstone. Refuse a lossy
    # downgrade instead of silently archiving, disposing or deleting collector data.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM collection_items
                WHERE deleted_at IS NOT NULL
                  AND lifecycle_status = 'owned'
                  AND archived_at IS NULL
            ) THEN
                RAISE EXCEPTION
                    'cannot downgrade while owned mistaken-entry tombstones exist';
            END IF;
        END
        $$
        """
    )
    op.drop_constraint(
        "ck_collection_items_deletion_state",
        "collection_items",
        type_="check",
    )
    op.create_check_constraint(
        "ck_collection_items_deletion_state",
        "collection_items",
        "(deleted_at IS NULL AND purge_after IS NULL) OR "
        "(deleted_at IS NOT NULL AND purge_after IS NOT NULL AND archived_at IS NOT NULL)",
    )
    op.drop_column("collection_items", "deletion_generation_id")
