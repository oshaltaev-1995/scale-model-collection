"""add human-readable export output kind

Revision ID: 20260827_0008
Revises: 20260823_0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260827_0008"
down_revision: str | None = "20260823_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "export_jobs",
        sa.Column(
            "output_kind",
            sa.String(length=24),
            nullable=False,
            server_default="portable_backup",
        ),
    )
    op.add_column(
        "export_jobs",
        sa.Column("locale", sa.String(length=2), nullable=False, server_default="en"),
    )
    op.create_check_constraint(
        "ck_export_jobs_output_kind",
        "export_jobs",
        "output_kind IN ('portable_backup', 'readable_xlsx')",
    )
    op.create_check_constraint(
        "ck_export_jobs_locale",
        "export_jobs",
        "locale IN ('en', 'ru')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_export_jobs_locale", "export_jobs", type_="check")
    op.drop_constraint("ck_export_jobs_output_kind", "export_jobs", type_="check")
    op.drop_column("export_jobs", "locale")
    op.drop_column("export_jobs", "output_kind")
