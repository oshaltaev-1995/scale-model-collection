"""Add bounded Community trust and automated-review provenance.

Revision ID: 20261010_0051
Revises: 20261010_0050
Create Date: 2026-10-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261010_0051"
down_revision: str | None = "20261010_0050"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "community_content_reports",
        sa.Column(
            "source",
            sa.String(length=20),
            server_default="user_report",
            nullable=False,
        ),
    )
    op.add_column(
        "community_content_reports",
        sa.Column("automated_rule", sa.String(length=64), nullable=True),
    )
    op.create_check_constraint(
        "ck_community_reports_source",
        "community_content_reports",
        "source IN ('user_report', 'automated')",
    )
    op.create_check_constraint(
        "ck_community_reports_automated_shape",
        "community_content_reports",
        "(source = 'user_report' AND automated_rule IS NULL) OR "
        "(source = 'automated' AND reporter_user_id IS NULL AND automated_rule IS NOT NULL)",
    )
    op.create_index(
        "uq_community_reports_open_automated_post",
        "community_content_reports",
        ["post_id"],
        unique=True,
        postgresql_where=sa.text(
            "source = 'automated' AND post_id IS NOT NULL AND resolved_at IS NULL"
        ),
    )
    op.create_index(
        "uq_community_reports_open_automated_comment",
        "community_content_reports",
        ["comment_id"],
        unique=True,
        postgresql_where=sa.text(
            "source = 'automated' AND comment_id IS NOT NULL AND resolved_at IS NULL"
        ),
    )
    op.drop_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        type_="check",
    )
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
        "'discussion_report_created', 'direct_message_sent', "
        "'new_direct_conversation', 'direct_message_report_created', "
        "'community_post_created', 'community_post_edited', 'community_post_deleted', "
        "'community_reaction_changed', 'community_comment_created', "
        "'community_comment_edited', 'community_comment_deleted', "
        "'community_save_changed', 'community_content_report_created')",
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM community_abuse_events WHERE event_type IN "
        "('community_post_deleted', 'community_comment_deleted')"
    )
    op.drop_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        type_="check",
    )
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
        "'discussion_report_created', 'direct_message_sent', "
        "'new_direct_conversation', 'direct_message_report_created', "
        "'community_post_created', 'community_post_edited', "
        "'community_reaction_changed', 'community_comment_created', "
        "'community_comment_edited', 'community_save_changed', "
        "'community_content_report_created')",
    )

    op.drop_index(
        "uq_community_reports_open_automated_comment",
        table_name="community_content_reports",
    )
    op.drop_index(
        "uq_community_reports_open_automated_post",
        table_name="community_content_reports",
    )
    op.drop_constraint(
        "ck_community_reports_automated_shape",
        "community_content_reports",
        type_="check",
    )
    op.drop_constraint(
        "ck_community_reports_source",
        "community_content_reports",
        type_="check",
    )
    op.drop_column("community_content_reports", "automated_rule")
    op.drop_column("community_content_reports", "source")
