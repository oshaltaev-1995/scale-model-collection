"""Add Community Post interactions, discussion, reports, and evidence.

Revision ID: 20261010_0048
Revises: 20261009_0047
Create Date: 2026-10-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261010_0048"
down_revision: str | None = "20261009_0047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "post_reactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("kind = 'appreciation'", name="ck_post_reactions_kind"),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_reactions_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_post_reactions_user", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_post_reactions_post_user"),
    )
    op.create_index("ix_post_reactions_post", "post_reactions", ["post_id", "created_at", "id"])
    op.create_index("ix_post_reactions_user", "post_reactions", ["user_id", "created_at", "id"])

    op.create_table(
        "post_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("parent_comment_id", sa.Uuid(), nullable=True),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("author_public_profile_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("moderation_removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("author_erased_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "((deleted_at IS NULL AND moderation_removed_at IS NULL) AND body IS NOT NULL "
            "AND char_length(btrim(body)) BETWEEN 1 AND 2000) OR "
            "((deleted_at IS NOT NULL OR moderation_removed_at IS NOT NULL) AND body IS NULL)",
            name="ck_post_comments_content_lifecycle",
        ),
        sa.CheckConstraint(
            "(author_user_id IS NOT NULL AND author_public_profile_id IS NOT NULL AND "
            "author_erased_at IS NULL) OR (author_user_id IS NULL AND "
            "author_public_profile_id IS NULL AND author_erased_at IS NOT NULL)",
            name="ck_post_comments_author_lifecycle",
        ),
        sa.CheckConstraint(
            "edited_at IS NULL OR (deleted_at IS NULL AND moderation_removed_at IS NULL)",
            name="ck_post_comments_edited_live",
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_comments_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["author_user_id"],
            ["users.id"],
            name="fk_post_comments_author_user",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_post_comments_author_profile",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "post_id", name="uq_post_comments_id_post"),
    )
    op.create_foreign_key(
        "fk_post_comments_parent_same_post",
        "post_comments",
        "post_comments",
        ["parent_comment_id", "post_id"],
        ["id", "post_id"],
        ondelete="NO ACTION",
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_index(
        "ix_post_comments_post_created", "post_comments", ["post_id", "created_at", "id"]
    )
    op.create_index(
        "ix_post_comments_parent_created",
        "post_comments",
        ["parent_comment_id", "created_at", "id"],
    )
    op.create_index(
        "ix_post_comments_author", "post_comments", ["author_user_id", "created_at", "id"]
    )

    op.create_table(
        "saved_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_saved_posts_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_saved_posts_user", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "post_id", name="uq_saved_posts_user_post"),
    )
    op.create_index("ix_saved_posts_user_created", "saved_posts", ["user_id", "created_at", "id"])
    op.create_index("ix_saved_posts_post", "saved_posts", ["post_id"])

    op.create_table(
        "community_content_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reporter_user_id", sa.Uuid(), nullable=True),
        sa.Column("target_kind", sa.String(length=16), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=True),
        sa.Column("comment_id", sa.Uuid(), nullable=True),
        sa.Column("reported_author_public_profile_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("evidence_body", sa.Text(), nullable=True),
        sa.Column("evidence_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("evidence_purge_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("evidence_purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_hold_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_hold_reason", sa.Text(), nullable=True),
        sa.Column("retention_hold_released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.String(length=24), nullable=True),
        sa.Column("moderator_user_id", sa.Uuid(), nullable=True),
        sa.Column("moderator_note", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("target_kind IN ('post', 'comment')", name="ck_community_reports_kind"),
        sa.CheckConstraint(
            "(target_kind = 'post' AND post_id IS NOT NULL AND comment_id IS NULL) OR "
            "(target_kind = 'comment' AND post_id IS NULL AND comment_id IS NOT NULL) OR "
            "(post_id IS NULL AND comment_id IS NULL)",
            name="ck_community_reports_target_shape",
        ),
        sa.CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', 'privacy_or_personal_information', 'other')",
            name="ck_community_reports_reason",
        ),
        sa.CheckConstraint(
            "details IS NULL OR char_length(details) BETWEEN 1 AND 1000",
            name="ck_community_reports_details",
        ),
        sa.CheckConstraint(
            "reason <> 'other' OR details IS NOT NULL", name="ck_community_reports_other"
        ),
        sa.CheckConstraint(
            "evidence_body IS NULL OR char_length(evidence_body) BETWEEN 1 AND 5000",
            name="ck_community_reports_evidence_body",
        ),
        sa.CheckConstraint(
            "outcome IS NULL OR outcome IN ('no_action', 'content_removed')",
            name="ck_community_reports_outcome",
        ),
        sa.CheckConstraint(
            "(resolved_at IS NULL AND outcome IS NULL AND moderator_user_id IS NULL) OR (resolved_at IS NOT NULL AND outcome IS NOT NULL)",
            name="ck_community_reports_resolution_shape",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_user_id"],
            ["users.id"],
            name="fk_community_reports_reporter",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_community_reports_post", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["comment_id"],
            ["post_comments.id"],
            name="fk_community_reports_comment",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reported_author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_community_reports_author_profile",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["moderator_user_id"],
            ["users.id"],
            name="fk_community_reports_moderator",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_community_reports_reporter_post",
        "community_content_reports",
        ["reporter_user_id", "post_id"],
        unique=True,
        postgresql_where=sa.text("reporter_user_id IS NOT NULL AND post_id IS NOT NULL"),
    )
    op.create_index(
        "uq_community_reports_reporter_comment",
        "community_content_reports",
        ["reporter_user_id", "comment_id"],
        unique=True,
        postgresql_where=sa.text("reporter_user_id IS NOT NULL AND comment_id IS NOT NULL"),
    )
    op.create_index(
        "ix_community_reports_queue",
        "community_content_reports",
        ["resolved_at", "created_at", "id"],
    )
    op.create_index("ix_community_reports_post", "community_content_reports", ["post_id"])
    op.create_index("ix_community_reports_comment", "community_content_reports", ["comment_id"])
    op.create_index(
        "ix_community_reports_purge",
        "community_content_reports",
        ["evidence_purged_at", "evidence_purge_after"],
    )

    op.create_table(
        "community_report_media_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["community_content_reports.id"],
            name="fk_community_report_media_evidence_report",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key", name="uq_community_report_media_evidence_key"),
    )
    op.create_index(
        "ix_community_report_media_evidence_report",
        "community_report_media_evidence",
        ["report_id", "position"],
    )

    op.alter_column("notifications", "collection_item_id", existing_type=sa.Uuid(), nullable=True)
    op.alter_column("notifications", "source_comment_id", existing_type=sa.Uuid(), nullable=True)
    op.add_column("notifications", sa.Column("community_post_id", sa.Uuid(), nullable=True))
    op.add_column("notifications", sa.Column("community_comment_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_notifications_community_post",
        "notifications",
        "posts",
        ["community_post_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_notifications_community_comment",
        "notifications",
        "post_comments",
        ["community_comment_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_notifications_community_post", "notifications", ["community_post_id"])
    op.create_index("ix_notifications_community_comment", "notifications", ["community_comment_id"])
    op.drop_constraint("ck_notifications_type", "notifications", type_="check")
    op.drop_constraint("ck_notifications_mention_shape", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_type",
        "notifications",
        "notification_type IN ('item_comment_created', 'comment_reply_created', 'mention_created', 'community_post_comment_created', 'community_comment_reply_created')",
    )
    op.create_check_constraint(
        "ck_notifications_mention_shape",
        "notifications",
        "(notification_type = 'mention_created' AND comment_mention_id IS NOT NULL) OR (notification_type <> 'mention_created' AND comment_mention_id IS NULL)",
    )
    op.create_check_constraint(
        "ck_notifications_target_shape",
        "notifications",
        "(notification_type IN ('item_comment_created', 'comment_reply_created', 'mention_created') AND collection_item_id IS NOT NULL AND source_comment_id IS NOT NULL AND community_post_id IS NULL AND community_comment_id IS NULL) OR (notification_type IN ('community_post_comment_created', 'community_comment_reply_created') AND collection_item_id IS NULL AND source_comment_id IS NULL AND comment_mention_id IS NULL AND community_post_id IS NOT NULL AND community_comment_id IS NOT NULL)",
    )

    op.drop_constraint("ck_community_abuse_events_type", "community_abuse_events", type_="check")
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', 'discussion_report_created', 'direct_message_sent', 'new_direct_conversation', 'direct_message_report_created', 'community_post_created', 'community_post_edited', 'community_reaction_changed', 'community_comment_created', 'community_comment_edited', 'community_save_changed', 'community_content_report_created')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_community_abuse_events_type", "community_abuse_events", type_="check")
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', 'discussion_report_created', 'direct_message_sent', 'new_direct_conversation', 'direct_message_report_created', 'community_post_created', 'community_post_edited')",
    )
    op.execute("DELETE FROM notifications WHERE community_post_id IS NOT NULL")
    op.drop_constraint("ck_notifications_target_shape", "notifications", type_="check")
    op.drop_constraint("ck_notifications_mention_shape", "notifications", type_="check")
    op.drop_constraint("ck_notifications_type", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_type",
        "notifications",
        "notification_type IN ('item_comment_created', 'comment_reply_created', 'mention_created')",
    )
    op.create_check_constraint(
        "ck_notifications_mention_shape",
        "notifications",
        "(notification_type = 'mention_created' AND comment_mention_id IS NOT NULL) OR (notification_type <> 'mention_created' AND comment_mention_id IS NULL)",
    )
    op.drop_index("ix_notifications_community_comment", table_name="notifications")
    op.drop_index("ix_notifications_community_post", table_name="notifications")
    op.drop_constraint("fk_notifications_community_comment", "notifications", type_="foreignkey")
    op.drop_constraint("fk_notifications_community_post", "notifications", type_="foreignkey")
    op.drop_column("notifications", "community_comment_id")
    op.drop_column("notifications", "community_post_id")
    op.alter_column("notifications", "source_comment_id", existing_type=sa.Uuid(), nullable=False)
    op.alter_column("notifications", "collection_item_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_table("community_report_media_evidence")
    op.drop_table("community_content_reports")
    op.drop_table("saved_posts")
    op.drop_constraint("fk_post_comments_parent_same_post", "post_comments", type_="foreignkey")
    op.drop_table("post_comments")
    op.drop_table("post_reactions")
