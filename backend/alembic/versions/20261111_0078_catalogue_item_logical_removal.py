"""Retain the CatalogueItem identity when an Owner removes it from the Catalogue.

Revision ID: 20261111_0078
Revises: 20261108_0077
Create Date: 2026-11-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261111_0078"
down_revision: str | None = "20261108_0077"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("catalogue_items", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.drop_constraint("ck_catalogue_items_editorial_state", "catalogue_items", type_="check")
    op.create_check_constraint(
        "ck_catalogue_items_editorial_state",
        "catalogue_items",
        "editorial_state IN ('draft', 'published', 'archived', 'deleted')",
    )
    op.create_check_constraint(
        "ck_catalogue_items_deletion_shape",
        "catalogue_items",
        "(editorial_state = 'deleted') = (deleted_at IS NOT NULL)",
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM catalogue_items WHERE editorial_state = 'deleted') THEN
                RAISE EXCEPTION 'cannot downgrade Catalogue logical removal with retained deleted records';
            END IF;
        END
        $$;
        """
    )
    op.drop_constraint("ck_catalogue_items_deletion_shape", "catalogue_items", type_="check")
    op.drop_constraint("ck_catalogue_items_editorial_state", "catalogue_items", type_="check")
    op.create_check_constraint(
        "ck_catalogue_items_editorial_state",
        "catalogue_items",
        "editorial_state IN ('draft', 'published', 'archived')",
    )
    op.drop_column("catalogue_items", "deleted_at")
