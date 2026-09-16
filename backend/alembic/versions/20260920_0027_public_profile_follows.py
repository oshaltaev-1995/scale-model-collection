"""Add one-way PublicProfile follow relationships.

Revision ID: 20260920_0027
Revises: 20260919_0026
Create Date: 2026-09-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260920_0027"
down_revision: str | None = "20260919_0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "public_profile_follows",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("follower_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("followed_public_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["follower_user_id"],
            ["users.id"],
            name="fk_public_profile_follows_follower",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["followed_public_profile_id"],
            ["public_profiles.id"],
            name="fk_public_profile_follows_target",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "follower_user_id",
            "followed_public_profile_id",
            name="uq_public_profile_follows_follower_target",
        ),
    )
    op.create_index(
        "ix_public_profile_follows_follower_created",
        "public_profile_follows",
        ["follower_user_id", "created_at"],
    )
    op.create_index(
        "ix_public_profile_follows_target_created",
        "public_profile_follows",
        ["followed_public_profile_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_public_profile_follows_target_created", table_name="public_profile_follows")
    op.drop_index("ix_public_profile_follows_follower_created", table_name="public_profile_follows")
    op.drop_table("public_profile_follows")
