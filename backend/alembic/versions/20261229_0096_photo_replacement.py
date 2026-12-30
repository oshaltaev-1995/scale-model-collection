"""Keep a candidate outside the gallery until its replacement image is ready."""

import sqlalchemy as sa
from alembic import op

revision = "20261229_0096"
down_revision = "20261226_0095"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_replacements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("collection_item_id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("declared_media_type", sa.String(100), nullable=False),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processing_status", sa.String(24), nullable=False),
        sa.Column("error_code", sa.String(80)),
        sa.Column("byte_size", sa.Integer()),
        sa.ForeignKeyConstraint(
            ["target_id", "collection_item_id", "owner_user_id"],
            ["media.id", "media.collection_item_id", "media.owner_user_id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("target_id", name="uq_media_replacement_target"),
    )


def downgrade() -> None:
    op.drop_table("media_replacements")
