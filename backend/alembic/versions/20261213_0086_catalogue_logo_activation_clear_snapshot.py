"""Bind pending logo activation to its exact-slot clear generation.

Revision ID: 20261213_0086
Revises: 20261213_0085
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261213_0086"
down_revision: str | None = "20261213_0085"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing authorizations remain NULL: any clear marker then invalidates
    # their pre-clear authorization instead of silently adopting newer intent.
    op.add_column(
        "catalogue_logo_operations",
        sa.Column("expected_clear_operation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_catalogue_logo_operations_expected_clear",
        "catalogue_logo_operations",
        "catalogue_logo_operations",
        ["expected_clear_operation_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM catalogue_logo_operations "
            "WHERE expected_clear_operation_id IS NOT NULL)"
        )
    ):
        raise RuntimeError(
            "Cannot discard Catalogue logo activation clear snapshots; "
            "preserve authorization history under an explicit recovery plan."
        )
    op.drop_constraint(
        "fk_catalogue_logo_operations_expected_clear",
        "catalogue_logo_operations",
        type_="foreignkey",
    )
    op.drop_column("catalogue_logo_operations", "expected_clear_operation_id")
