"""Add versioned legal acceptance and public-profile publication consent.

Revision ID: 20261017_0053
Revises: 20261016_0052
Create Date: 2026-10-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261017_0053"
down_revision: str | None = "20261016_0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "legal_acceptances",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("document_version", sa.String(length=32), nullable=False),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "document_type IN ('terms', 'privacy_notice')",
            name="ck_legal_acceptances_document_type",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_legal_acceptances_user", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "document_type", "document_version", name="uq_legal_acceptance_version"
        ),
    )
    op.create_index(
        "ix_legal_acceptances_user_created", "legal_acceptances", ["user_id", "accepted_at"]
    )
    op.create_table(
        "public_profile_publication_consents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version", sa.String(length=32), nullable=False),
        sa.Column("fields_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('grant', 'revoke')",
            name="ck_public_profile_publication_consents_action",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_public_profile_publication_consents_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_public_profile_publication_consents_user_created",
        "public_profile_publication_consents",
        ["user_id", "created_at", "id"],
    )
    # Legacy profiles predate separate dissemination consent. Keep every field and
    # relationship intact, but fail closed until the owner records a fresh grant.
    op.execute(
        "UPDATE public_profiles SET status = 'inactive', updated_at = CURRENT_TIMESTAMP "
        "WHERE status = 'active'"
    )


def downgrade() -> None:
    op.drop_index(
        "ix_public_profile_publication_consents_user_created",
        table_name="public_profile_publication_consents",
    )
    op.drop_table("public_profile_publication_consents")
    op.drop_index("ix_legal_acceptances_user_created", table_name="legal_acceptances")
    op.drop_table("legal_acceptances")
