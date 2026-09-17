"""Add private durable discussion reports.

Revision ID: 20260929_0036
Revises: 20260928_0035
Create Date: 2026-09-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260929_0036"
down_revision: str | None = "20260928_0035"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "discussion_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reporter_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reported_comment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "reported_author_public_profile_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("reported_body_snapshot", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', "
            "'privacy_or_personal_information', 'other')",
            name="ck_discussion_reports_reason",
        ),
        sa.CheckConstraint(
            "details IS NULL OR char_length(details) BETWEEN 1 AND 1000",
            name="ck_discussion_reports_details",
        ),
        sa.CheckConstraint(
            "char_length(reported_body_snapshot) BETWEEN 1 AND 2000",
            name="ck_discussion_reports_body_snapshot",
        ),
        sa.CheckConstraint(
            "reason <> 'other' OR details IS NOT NULL",
            name="ck_discussion_reports_other_details",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_user_id"],
            ["users.id"],
            name="fk_discussion_reports_reporter",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reported_comment_id"],
            ["public_item_comments.id"],
            name="fk_discussion_reports_comment",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reported_author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_discussion_reports_author_profile",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_discussion_reports_item",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_discussion_reports_reporter", "discussion_reports", ["reporter_user_id"])
    op.create_index("ix_discussion_reports_comment", "discussion_reports", ["reported_comment_id"])
    op.create_index(
        "ix_discussion_reports_author",
        "discussion_reports",
        ["reported_author_public_profile_id"],
    )
    op.create_index("ix_discussion_reports_item", "discussion_reports", ["collection_item_id"])
    op.create_index(
        "ix_discussion_reports_created",
        "discussion_reports",
        ["created_at", "id"],
    )
    op.create_index(
        "uq_discussion_reports_reporter_comment",
        "discussion_reports",
        ["reporter_user_id", "reported_comment_id"],
        unique=True,
        postgresql_where=sa.text(
            "reporter_user_id IS NOT NULL AND reported_comment_id IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_table("discussion_reports")
