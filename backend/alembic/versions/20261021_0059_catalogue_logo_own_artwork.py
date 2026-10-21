"""Allow honest provenance for original Catalogue navigation artwork.

Revision ID: 20261021_0059
Revises: 20261021_0058
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261021_0059"
down_revision: str | None = "20261021_0058"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_catalogue_logos_rights_basis", "catalogue_logos", type_="check")
    op.create_check_constraint(
        "ck_catalogue_logos_rights_basis",
        "catalogue_logos",
        "rights_basis IN ('own_work', 'generated', 'licensed', "
        "'rights_holder_permission', 'public_domain', 'statutory_exception')",
    )
    op.alter_column(
        "catalogue_logos",
        "source_url",
        existing_type=sa.String(length=2048),
        nullable=True,
    )


def downgrade() -> None:
    connection = op.get_bind()
    incompatible = connection.execute(
        sa.text(
            "SELECT count(*) FROM catalogue_logos "
            "WHERE rights_basis = 'generated' OR source_url IS NULL"
        )
    ).scalar_one()
    if incompatible:
        raise RuntimeError(
            "Cannot downgrade while generated or source-less Catalogue artwork exists"
        )
    op.alter_column(
        "catalogue_logos",
        "source_url",
        existing_type=sa.String(length=2048),
        nullable=False,
    )
    op.drop_constraint("ck_catalogue_logos_rights_basis", "catalogue_logos", type_="check")
    op.create_check_constraint(
        "ck_catalogue_logos_rights_basis",
        "catalogue_logos",
        "rights_basis IN ('own_work', 'licensed', 'rights_holder_permission', "
        "'public_domain', 'statutory_exception')",
    )
