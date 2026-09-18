"""Add bounded community abuse controls.

Revision ID: 20261002_0039
Revises: 20261001_0038
Create Date: 2026-10-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261002_0039"
down_revision: str | None = "20261001_0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "community_posting_restrictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("imposed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_discussion_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            "char_length(btrim(reason)) BETWEEN 1 AND 1000",
            name="ck_community_posting_restrictions_reason",
        ),
        sa.CheckConstraint(
            "expires_at > starts_at",
            name="ck_community_posting_restrictions_expiry",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= starts_at",
            name="ck_community_posting_restrictions_revocation",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_community_posting_restrictions_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["imposed_by_user_id"],
            ["users.id"],
            name="fk_community_posting_restrictions_imposed_by",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_discussion_report_id"],
            ["discussion_reports.id"],
            name="fk_community_posting_restrictions_source_report",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_community_posting_restrictions_revoked_by",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_community_posting_restrictions_user_expiry",
        "community_posting_restrictions",
        ["user_id", "expires_at", "id"],
    )
    op.create_index(
        "ix_community_posting_restrictions_source_report",
        "community_posting_restrictions",
        ["source_discussion_report_id"],
    )
    op.create_table(
        "community_abuse_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
            "'discussion_report_created')",
            name="ck_community_abuse_events_type",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_community_abuse_events_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_community_abuse_events_user_type_created",
        "community_abuse_events",
        ["user_id", "event_type", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("community_abuse_events")
    op.drop_table("community_posting_restrictions")
