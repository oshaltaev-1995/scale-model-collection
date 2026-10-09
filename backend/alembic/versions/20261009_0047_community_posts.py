"""Add domain-neutral Community posts and typed object links.

Revision ID: 20261009_0047
Revises: 20261006_0046
Create Date: 2026-10-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261009_0047"
down_revision: str | None = "20261006_0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("author_public_profile_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("audience", sa.String(length=16), nullable=False),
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
        sa.CheckConstraint("audience IN ('public', 'followers')", name="ck_posts_audience"),
        sa.CheckConstraint(
            "((deleted_at IS NULL AND moderation_removed_at IS NULL) "
            "AND body IS NOT NULL AND char_length(btrim(body)) BETWEEN 1 AND 5000) OR "
            "((deleted_at IS NOT NULL OR moderation_removed_at IS NOT NULL) AND body IS NULL)",
            name="ck_posts_content_lifecycle",
        ),
        sa.CheckConstraint(
            "(author_user_id IS NOT NULL AND author_public_profile_id IS NOT NULL "
            "AND author_erased_at IS NULL) OR "
            "(author_user_id IS NULL AND author_public_profile_id IS NULL "
            "AND author_erased_at IS NOT NULL)",
            name="ck_posts_author_lifecycle",
        ),
        sa.CheckConstraint(
            "edited_at IS NULL OR (deleted_at IS NULL AND moderation_removed_at IS NULL)",
            name="ck_posts_edited_live",
        ),
        sa.ForeignKeyConstraint(
            ["author_user_id"], ["users.id"], name="fk_posts_author_user", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_posts_author_public_profile",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_posts_author_created",
        "posts",
        ["author_public_profile_id", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL AND moderation_removed_at IS NULL"),
    )

    op.create_table(
        "post_linked_objects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("link_kind", sa.String(length=32), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("catalogue_item_id", sa.Uuid(), nullable=True),
        sa.Column("collection_item_id", sa.Uuid(), nullable=True),
        sa.Column("collection_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "link_kind IN ('catalogue_item', 'collection_item', 'collection')",
            name="ck_post_linked_objects_kind",
        ),
        sa.CheckConstraint("role IN ('subject', 'reference')", name="ck_post_linked_objects_role"),
        sa.CheckConstraint(
            "position >= 0 AND position < 10", name="ck_post_linked_objects_position"
        ),
        sa.CheckConstraint(
            "(link_kind = 'catalogue_item' AND catalogue_item_id IS NOT NULL "
            "AND collection_item_id IS NULL AND collection_id IS NULL) OR "
            "(link_kind = 'collection_item' AND catalogue_item_id IS NULL "
            "AND collection_item_id IS NOT NULL AND collection_id IS NULL) OR "
            "(link_kind = 'collection' AND catalogue_item_id IS NULL "
            "AND collection_item_id IS NULL AND collection_id IS NOT NULL)",
            name="ck_post_linked_objects_exact_target",
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_linked_objects_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_post_linked_objects_catalogue_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_post_linked_objects_collection_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id"],
            ["collections.id"],
            name="fk_post_linked_objects_collection",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "position", name="uq_post_linked_objects_post_position"),
    )
    op.create_index("ix_post_linked_objects_post", "post_linked_objects", ["post_id", "position"])
    op.create_index(
        "ix_post_linked_objects_catalogue_item", "post_linked_objects", ["catalogue_item_id"]
    )
    op.create_index(
        "ix_post_linked_objects_collection_item", "post_linked_objects", ["collection_item_id"]
    )
    op.create_index("ix_post_linked_objects_collection", "post_linked_objects", ["collection_id"])

    op.create_table(
        "post_media",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("quarantine_storage_key", sa.String(length=500), nullable=False),
        sa.Column("original_storage_key", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("declared_media_type", sa.String(length=100), nullable=False),
        sa.Column("detected_media_type", sa.String(length=100), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("processing_status", sa.String(length=24), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("objects_deleted_at", sa.DateTime(timezone=True), nullable=True),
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
            "processing_status IN ('awaiting_upload', 'quarantined', 'processing', 'ready', 'failed')",
            name="ck_post_media_processing_status",
        ),
        sa.CheckConstraint("sort_order >= 0 AND sort_order < 4", name="ck_post_media_sort_order"),
        sa.CheckConstraint("byte_size IS NULL OR byte_size >= 0", name="ck_post_media_byte_size"),
        sa.CheckConstraint("width IS NULL OR width > 0", name="ck_post_media_width"),
        sa.CheckConstraint("height IS NULL OR height > 0", name="ck_post_media_height"),
        sa.CheckConstraint(
            "processing_status <> 'ready' OR "
            "(original_storage_key IS NOT NULL AND detected_media_type IS NOT NULL "
            "AND byte_size IS NOT NULL AND width IS NOT NULL AND height IS NOT NULL)",
            name="ck_post_media_ready_metadata",
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_media_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name="fk_post_media_owner", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quarantine_storage_key", name="uq_post_media_quarantine_key"),
        sa.UniqueConstraint("original_storage_key", name="uq_post_media_original_key"),
    )
    op.create_index(
        "ix_post_media_post_order", "post_media", ["post_id", "deleted_at", "sort_order"]
    )
    op.create_index(
        "ix_post_media_stale_upload", "post_media", ["processing_status", "upload_expires_at"]
    )

    op.create_table(
        "post_media_derivatives",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_media_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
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
            "kind IN ('thumbnail', 'gallery', 'detail')",
            name="ck_post_media_derivatives_kind",
        ),
        sa.CheckConstraint("byte_size >= 0", name="ck_post_media_derivatives_byte_size"),
        sa.CheckConstraint("width > 0", name="ck_post_media_derivatives_width"),
        sa.CheckConstraint("height > 0", name="ck_post_media_derivatives_height"),
        sa.ForeignKeyConstraint(
            ["post_media_id"],
            ["post_media.id"],
            name="fk_post_media_derivatives_media",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_media_id", "kind", name="uq_post_media_derivatives_kind"),
        sa.UniqueConstraint("storage_key", name="uq_post_media_derivatives_storage_key"),
    )

    op.drop_constraint("ck_community_abuse_events_type", "community_abuse_events", type_="check")
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
        "'discussion_report_created', 'direct_message_sent', "
        "'new_direct_conversation', 'direct_message_report_created', "
        "'community_post_created', 'community_post_edited')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_community_abuse_events_type", "community_abuse_events", type_="check")
    op.create_check_constraint(
        "ck_community_abuse_events_type",
        "community_abuse_events",
        "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
        "'discussion_report_created', 'direct_message_sent', "
        "'new_direct_conversation', 'direct_message_report_created')",
    )
    op.drop_table("post_media_derivatives")
    op.drop_index("ix_post_media_stale_upload", table_name="post_media")
    op.drop_index("ix_post_media_post_order", table_name="post_media")
    op.drop_table("post_media")
    op.drop_index("ix_post_linked_objects_collection", table_name="post_linked_objects")
    op.drop_index("ix_post_linked_objects_collection_item", table_name="post_linked_objects")
    op.drop_index("ix_post_linked_objects_catalogue_item", table_name="post_linked_objects")
    op.drop_index("ix_post_linked_objects_post", table_name="post_linked_objects")
    op.drop_table("post_linked_objects")
    op.drop_index("ix_posts_author_created", table_name="posts")
    op.drop_table("posts")
