"""Allow complete reviewed media cohorts at manufacturer scope.

Revision ID: 20261021_0057
Revises: 20261021_0056
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261021_0057"
down_revision: str | None = "20261021_0056"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_catalogue_media_cohort_publications_scope_kind",
        "catalogue_media_cohort_publications",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_media_cohort_publications_scope_kind",
        "catalogue_media_cohort_publications",
        "scope_kind IN ('manufacturer', 'series', 'presentation_group')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_catalogue_media_cohort_publications_scope_kind",
        "catalogue_media_cohort_publications",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_media_cohort_publications_scope_kind",
        "catalogue_media_cohort_publications",
        "scope_kind IN ('series', 'presentation_group')",
    )
