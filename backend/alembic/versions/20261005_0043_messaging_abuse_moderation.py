"""Add messaging blocks, reports, retention, and abuse policy.

Revision ID: 20261005_0043
Revises: 20261005_0042
Create Date: 2026-10-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261005_0043"
down_revision: str | None = "20261005_0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blocker_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blocked_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "blocker_user_id <> blocked_user_id",
            name="ck_user_blocks_distinct_users",
        ),
        sa.ForeignKeyConstraint(
            ["blocker_user_id"],
            ["users.id"],
            name="fk_user_blocks_blocker",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["blocked_user_id"],
            ["users.id"],
            name="fk_user_blocks_blocked",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "blocker_user_id",
            "blocked_user_id",
            name="uq_user_blocks_blocker_blocked",
        ),
    )
    op.create_index(
        "ix_user_blocks_blocked",
        "user_blocks",
        ["blocked_user_id", "blocker_user_id"],
    )

    op.create_table(
        "direct_message_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reporter_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("direct_message_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reporter_slot", sa.SmallInteger(), nullable=False),
        sa.Column("sender_slot", sa.SmallInteger(), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("reporter_details", sa.Text(), nullable=True),
        sa.Column("evidence_message_body", sa.Text(), nullable=True),
        sa.Column("evidence_message_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "evidence_conversation_created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("evidence_sender_handle", sa.String(length=32), nullable=True),
        sa.Column("evidence_sender_display_name", sa.String(length=80), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("evidence_purge_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_hold_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_hold_reason", sa.Text(), nullable=True),
        sa.Column("retention_hold_released_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', "
            "'privacy_or_personal_information', 'other')",
            name="ck_direct_message_reports_reason",
        ),
        sa.CheckConstraint(
            "reporter_slot IN (1, 2) AND sender_slot IN (1, 2) AND reporter_slot <> sender_slot",
            name="ck_direct_message_reports_slots",
        ),
        sa.CheckConstraint(
            "reporter_details IS NULL OR char_length(reporter_details) BETWEEN 1 AND 1000",
            name="ck_direct_message_reports_details",
        ),
        sa.CheckConstraint(
            "reason <> 'other' OR reporter_details IS NOT NULL OR evidence_purged_at IS NOT NULL",
            name="ck_direct_message_reports_other_details",
        ),
        sa.CheckConstraint(
            "((evidence_sender_handle IS NULL AND evidence_sender_display_name IS NULL) OR "
            "(evidence_sender_handle IS NOT NULL AND evidence_sender_display_name IS NOT NULL "
            "AND char_length(evidence_sender_handle) BETWEEN 3 AND 32 "
            "AND char_length(btrim(evidence_sender_display_name)) BETWEEN 1 AND 80))",
            name="ck_direct_message_reports_sender_identity",
        ),
        sa.CheckConstraint(
            "((evidence_purged_at IS NULL AND evidence_message_body IS NOT NULL "
            "AND char_length(evidence_message_body) BETWEEN 1 AND 4000 "
            "AND evidence_message_body ~ '[^[:space:]]') OR "
            "(evidence_purged_at IS NOT NULL AND evidence_message_body IS NULL "
            "AND evidence_sender_handle IS NULL "
            "AND evidence_sender_display_name IS NULL AND reporter_details IS NULL))",
            name="ck_direct_message_reports_evidence_shape",
        ),
        sa.CheckConstraint(
            "evidence_purged_at IS NULL OR evidence_purge_after IS NOT NULL",
            name="ck_direct_message_reports_purge_state",
        ),
        sa.CheckConstraint(
            "evidence_conversation_created_at <= evidence_message_created_at "
            "AND evidence_message_created_at <= created_at",
            name="ck_direct_message_reports_evidence_chronology",
        ),
        sa.CheckConstraint(
            "(evidence_purge_after IS NULL OR evidence_purge_after >= created_at) "
            "AND (evidence_purged_at IS NULL OR evidence_purged_at >= evidence_purge_after)",
            name="ck_direct_message_reports_purge_chronology",
        ),
        sa.CheckConstraint(
            "((retention_hold_at IS NULL AND retention_hold_reason IS NULL "
            "AND retention_hold_released_at IS NULL) OR "
            "(retention_hold_at IS NOT NULL AND retention_hold_reason IS NOT NULL "
            "AND char_length(retention_hold_reason) BETWEEN 1 AND 1000 "
            "AND retention_hold_at >= created_at "
            "AND (retention_hold_released_at IS NULL "
            "OR retention_hold_released_at >= retention_hold_at)))",
            name="ck_direct_message_reports_hold_shape",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_user_id"],
            ["users.id"],
            name="fk_direct_message_reports_reporter",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["direct_message_id"],
            ["direct_messages.id"],
            name="fk_direct_message_reports_message",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_direct_message_reports_reporter_message",
        "direct_message_reports",
        ["reporter_user_id", "direct_message_id"],
        unique=True,
        postgresql_where=sa.text("reporter_user_id IS NOT NULL AND direct_message_id IS NOT NULL"),
    )
    op.create_index(
        "ix_direct_message_reports_reporter",
        "direct_message_reports",
        ["reporter_user_id"],
    )
    op.create_index(
        "ix_direct_message_reports_message",
        "direct_message_reports",
        ["direct_message_id"],
    )
    op.create_index(
        "ix_direct_message_reports_created",
        "direct_message_reports",
        ["created_at", "id"],
    )
    op.create_index(
        "ix_direct_message_reports_purge_due",
        "direct_message_reports",
        ["evidence_purge_after", "id"],
        postgresql_where=sa.text("evidence_purge_after IS NOT NULL AND evidence_purged_at IS NULL"),
    )

    op.create_table(
        "direct_message_report_resolutions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("direct_message_report_id", postgresql.UUID(as_uuid=True), nullable=False),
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
            "outcome IN ('no_action', 'message_removed')",
            name="ck_direct_message_report_resolutions_outcome",
        ),
        sa.CheckConstraint(
            "note IS NULL OR char_length(note) BETWEEN 1 AND 1000",
            name="ck_direct_message_report_resolutions_note",
        ),
        sa.ForeignKeyConstraint(
            ["direct_message_report_id"],
            ["direct_message_reports.id"],
            name="fk_direct_message_report_resolutions_report",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["moderator_user_id"],
            ["users.id"],
            name="fk_direct_message_report_resolutions_moderator",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "direct_message_report_id",
            name="uq_direct_message_report_resolutions_report",
        ),
    )
    op.create_index(
        "ix_direct_message_report_resolutions_created",
        "direct_message_report_resolutions",
        ["created_at", "id"],
    )
    op.create_index(
        "ix_direct_message_report_resolutions_moderator",
        "direct_message_report_resolutions",
        ["moderator_user_id"],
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
        "'new_direct_conversation', 'direct_message_report_created')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        type_="check",
    )
    op.execute(
        "DELETE FROM community_abuse_events WHERE event_type IN "
        "('direct_message_sent', 'new_direct_conversation', 'direct_message_report_created')"
    )
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
        "'discussion_report_created')",
    )
    op.drop_table("direct_message_report_resolutions")
    op.drop_table("direct_message_reports")
    op.drop_table("user_blocks")
