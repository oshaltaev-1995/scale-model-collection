"""Add explicit opt-in collector-directory preference.

Revision ID: 20261031_0070
Revises: 20261030_0069
Create Date: 2026-10-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261031_0070"
down_revision: str | None = "20261030_0069"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "public_profiles",
        sa.Column(
            "directory_discoverable",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("public_profiles", "directory_discoverable")
