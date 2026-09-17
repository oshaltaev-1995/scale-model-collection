"""Add the community moderation queue workflow.

Revision ID: 20261001_0038
Revises: 20260930_0037
Create Date: 2026-10-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261001_0038"
down_revision: str | None = "20260930_0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "discussion_report_resolutions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("discussion_report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("moderator_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('no_action', 'content_removed')",
            name="ck_discussion_report_resolutions_outcome",
        ),
        sa.CheckConstraint(
            "note IS NULL OR char_length(note) BETWEEN 1 AND 1000",
            name="ck_discussion_report_resolutions_note",
        ),
        sa.ForeignKeyConstraint(
            ["discussion_report_id"],
            ["discussion_reports.id"],
            name="fk_discussion_report_resolutions_report",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["moderator_user_id"],
            ["users.id"],
            name="fk_discussion_report_resolutions_moderator",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "discussion_report_id",
            name="uq_discussion_report_resolutions_report",
        ),
    )
    op.create_index(
        "ix_discussion_report_resolutions_created",
        "discussion_report_resolutions",
        ["created_at", "id"],
    )
    op.create_index(
        "ix_discussion_report_resolutions_moderator",
        "discussion_report_resolutions",
        ["moderator_user_id"],
    )
    op.add_column(
        "public_item_comments",
        sa.Column("moderation_removed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "public_item_comments",
        sa.Column("moderation_resolution_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_unique_constraint(
        "uq_public_item_comments_moderation_resolution",
        "public_item_comments",
        ["moderation_resolution_id"],
    )
    op.create_foreign_key(
        "fk_public_item_comments_moderation_resolution",
        "public_item_comments",
        "discussion_report_resolutions",
        ["moderation_resolution_id"],
        ["id"],
        ondelete="SET NULL",
        use_alter=True,
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_public_item_comments_moderation_resolution",
        "public_item_comments",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_public_item_comments_moderation_resolution",
        "public_item_comments",
        type_="unique",
    )
    op.drop_column("public_item_comments", "moderation_resolution_id")
    op.drop_column("public_item_comments", "moderation_removed_at")
    op.drop_table("discussion_report_resolutions")
