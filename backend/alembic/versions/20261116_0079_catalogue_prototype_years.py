"""Store reference prototype years separately from collection and magazine dates.

Revision ID: 20261116_0079
Revises: 20261111_0078
Create Date: 2026-11-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261116_0079"
down_revision: str | None = "20261111_0078"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("catalogue_items", sa.Column("prototype_production_years", sa.String(80)))
    op.add_column("catalogue_items", sa.Column("prototype_production_years_source", sa.String(500)))
    op.create_check_constraint(
        "ck_catalogue_items_prototype_years_source",
        "catalogue_items",
        "prototype_production_years_source IS NULL OR prototype_production_years IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_catalogue_items_prototype_years_source", "catalogue_items", type_="check"
    )
    op.drop_column("catalogue_items", "prototype_production_years_source")
    op.drop_column("catalogue_items", "prototype_production_years")
