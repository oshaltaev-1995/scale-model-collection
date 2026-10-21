"""Add rights-documented Catalogue logo assets.

Revision ID: 20261021_0058
Revises: 20261021_0057
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261021_0058"
down_revision: str | None = "20261021_0057"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_logos",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_kind", sa.String(32), nullable=False),
        sa.Column("target_key", sa.String(200), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("declared_media_type", sa.String(100), nullable=False),
        sa.Column("detected_media_type", sa.String(100), nullable=True),
        sa.Column("quarantine_storage_key", sa.String(500), nullable=False),
        sa.Column("original_storage_key", sa.String(500), nullable=True),
        sa.Column("display_storage_key", sa.String(500), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("content_sha256", sa.LargeBinary(32), nullable=True),
        sa.Column("rights_basis", sa.String(32), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("rights_holder", sa.String(300), nullable=True),
        sa.Column("author", sa.String(300), nullable=True),
        sa.Column("usage_context", sa.Text(), nullable=False),
        sa.Column("legal_note", sa.Text(), nullable=False),
        sa.Column("public_attribution", sa.String(1000), nullable=True),
        sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disabled_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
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
            "target_kind IN ('manufacturer', 'series', 'manufacturer_group')",
            name="ck_catalogue_logos_target_kind",
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_upload', 'active', 'disabled', 'failed')",
            name="ck_catalogue_logos_status",
        ),
        sa.CheckConstraint(
            "rights_basis IN ('own_work', 'licensed', 'rights_holder_permission', 'public_domain', 'statutory_exception')",
            name="ck_catalogue_logos_rights_basis",
        ),
        sa.CheckConstraint(
            "char_length(btrim(target_key)) > 0", name="ck_catalogue_logos_target_key"
        ),
        sa.CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_logos_checksum",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            name="fk_catalogue_logos_uploader",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["disabled_by_user_id"],
            ["users.id"],
            name="fk_catalogue_logos_disabler",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quarantine_storage_key"),
        sa.UniqueConstraint("original_storage_key"),
        sa.UniqueConstraint("display_storage_key"),
    )
    op.create_index(
        "uq_catalogue_logos_active_target",
        "catalogue_logos",
        ["target_kind", "target_key"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_catalogue_logos_target_history",
        "catalogue_logos",
        ["target_kind", "target_key", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_catalogue_logos_target_history", table_name="catalogue_logos")
    op.drop_index("uq_catalogue_logos_active_target", table_name="catalogue_logos")
    op.drop_table("catalogue_logos")
