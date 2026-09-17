"""Add Activity-scoped Likes.

Revision ID: 20260922_0029
Revises: 20260921_0028
Create Date: 2026-09-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260922_0029"
down_revision: str | None = "20260921_0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "social_activity_likes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("social_activity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_social_activity_likes_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["social_activity_id"],
            ["social_activities.id"],
            name="fk_social_activity_likes_activity",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "social_activity_id",
            name="uq_social_activity_likes_user_activity",
        ),
    )
    op.create_index(
        "ix_social_activity_likes_activity",
        "social_activity_likes",
        ["social_activity_id"],
    )
    op.create_index(
        "ix_social_activity_likes_user",
        "social_activity_likes",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_social_activity_likes_user", table_name="social_activity_likes")
    op.drop_index("ix_social_activity_likes_activity", table_name="social_activity_likes")
    op.drop_table("social_activity_likes")
