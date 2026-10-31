"""Add recipient policy for new ordinary conversations.

Revision ID: 20261031_0071
Revises: 20261031_0070
Create Date: 2026-10-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261031_0071"
down_revision: str | None = "20261031_0070"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "public_profiles",
        sa.Column(
            "incoming_message_policy",
            sa.String(length=32),
            server_default=sa.text("'people_i_follow'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_public_profiles_incoming_message_policy",
        "public_profiles",
        "incoming_message_policy IN ('people_i_follow', 'any_active_profile', 'nobody')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_public_profiles_incoming_message_policy",
        "public_profiles",
        type_="check",
    )
    op.drop_column("public_profiles", "incoming_message_policy")
