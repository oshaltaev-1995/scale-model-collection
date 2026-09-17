"""Add durable public-discussion mentions.

Revision ID: 20260928_0035
Revises: 20260927_0034
Create Date: 2026-09-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260928_0035"
down_revision: str | None = "20260927_0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "comment_mentions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("comment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("mentioned_public_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["comment_id"],
            ["public_item_comments.id"],
            name="fk_comment_mentions_comment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["mentioned_public_profile_id"],
            ["public_profiles.id"],
            name="fk_comment_mentions_profile",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "comment_id",
            "mentioned_public_profile_id",
            name="uq_comment_mentions_comment_profile",
        ),
        sa.UniqueConstraint("id", "comment_id", name="uq_comment_mentions_id_comment"),
    )
    op.create_index("ix_comment_mentions_comment", "comment_mentions", ["comment_id"])
    op.create_index(
        "ix_comment_mentions_profile", "comment_mentions", ["mentioned_public_profile_id"]
    )

    op.add_column(
        "notifications",
        sa.Column("comment_mention_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_notifications_comment_mention", "notifications", ["comment_mention_id"])
    op.create_foreign_key(
        "fk_notifications_comment_mention_source",
        "notifications",
        "comment_mentions",
        ["comment_mention_id", "source_comment_id"],
        ["id", "comment_id"],
        ondelete="CASCADE",
    )
    op.drop_constraint("ck_notifications_type", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_type",
        "notifications",
        "notification_type IN ('item_comment_created', 'comment_reply_created', 'mention_created')",
    )
    op.create_check_constraint(
        "ck_notifications_mention_shape",
        "notifications",
        "(notification_type = 'mention_created' AND comment_mention_id IS NOT NULL) OR "
        "(notification_type <> 'mention_created' AND comment_mention_id IS NULL)",
    )
    op.drop_constraint(
        "ck_notification_preferences_type", "notification_preferences", type_="check"
    )
    op.create_check_constraint(
        "ck_notification_preferences_type",
        "notification_preferences",
        "notification_type IN ('item_comment_created', 'comment_reply_created', 'mention_created')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM notifications WHERE notification_type = 'mention_created'")
    op.execute("DELETE FROM notification_preferences WHERE notification_type = 'mention_created'")
    op.drop_constraint(
        "ck_notification_preferences_type", "notification_preferences", type_="check"
    )
    op.create_check_constraint(
        "ck_notification_preferences_type",
        "notification_preferences",
        "notification_type IN ('item_comment_created', 'comment_reply_created')",
    )
    op.drop_constraint("ck_notifications_mention_shape", "notifications", type_="check")
    op.drop_constraint("ck_notifications_type", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_type",
        "notifications",
        "notification_type IN ('item_comment_created', 'comment_reply_created')",
    )
    op.drop_constraint(
        "fk_notifications_comment_mention_source", "notifications", type_="foreignkey"
    )
    op.drop_index("ix_notifications_comment_mention", table_name="notifications")
    op.drop_column("notifications", "comment_mention_id")
    op.drop_table("comment_mentions")
