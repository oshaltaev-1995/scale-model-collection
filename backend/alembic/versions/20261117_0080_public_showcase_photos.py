"""Default every showcase to Catalogue images and store explicit photo selections.

Revision ID: 20261117_0080
Revises: 20261116_0079
Create Date: 2026-11-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261117_0080"
down_revision: str | None = "20261116_0079"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "collections",
        sa.Column(
            "showcase_image_mode", sa.String(24), nullable=False, server_default="catalogue_only"
        ),
    )
    op.create_check_constraint(
        "ck_collections_showcase_image_mode",
        "collections",
        "showcase_image_mode IN ('catalogue_only', 'selected_photos')",
    )
    op.create_unique_constraint(
        "uq_media_item_owner", "media", ["id", "collection_item_id", "owner_user_id"]
    )
    op.create_table(
        "public_showcase_photos",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("collection_id", sa.UUID(), nullable=False),
        sa.Column("collection_item_id", sa.UUID(), nullable=False),
        sa.Column("media_id", sa.UUID(), nullable=False),
        sa.Column("is_cover", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["collection_item_id", "collection_id"],
            ["collection_items.id", "collection_items.collection_id"],
            name="fk_public_showcase_photos_item_context",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_public_showcase_photos_collection_owner",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["media_id", "collection_item_id", "owner_user_id"],
            ["media.id", "media.collection_item_id", "media.owner_user_id"],
            name="fk_public_showcase_photos_media_context",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "collection_item_id", "media_id", name="uq_public_showcase_photos_item_media"
        ),
    )
    op.create_index(
        "uq_public_showcase_photos_cover",
        "public_showcase_photos",
        ["collection_item_id"],
        unique=True,
        postgresql_where=sa.text("is_cover"),
    )
    # An old consent must not revive even if the item is later moved back.
    op.execute("""
        CREATE FUNCTION revoke_showcase_photos_on_item_move() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            DELETE FROM public_showcase_photos
            WHERE collection_item_id = OLD.id AND collection_id = OLD.collection_id
              AND owner_user_id = OLD.owner_user_id;
            NEW.updated_at := GREATEST(OLD.updated_at + interval '1 microsecond', clock_timestamp());
            RETURN NEW;
        END;
        $$
        """)
    op.execute("""
        CREATE TRIGGER trg_revoke_showcase_photos_on_item_move
        BEFORE UPDATE OF collection_id ON collection_items
        FOR EACH ROW WHEN (OLD.collection_id IS DISTINCT FROM NEW.collection_id)
        EXECUTE FUNCTION revoke_showcase_photos_on_item_move()
        """)


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_revoke_showcase_photos_on_item_move ON collection_items")
    op.execute("DROP FUNCTION revoke_showcase_photos_on_item_move()")
    op.drop_table("public_showcase_photos")
    op.drop_constraint("uq_media_item_owner", "media", type_="unique")
    op.drop_constraint("ck_collections_showcase_image_mode", "collections", type_="check")
    op.drop_column("collections", "showcase_image_mode")
