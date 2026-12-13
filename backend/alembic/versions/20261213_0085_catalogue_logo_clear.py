"""Preserve explicit exact-scope Catalogue-logo clears without fabricating assets.

Revision ID: 20261213_0085
Revises: 20261211_0084
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261213_0085"
down_revision: str | None = "20261211_0084"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Old asset/operation UUIDs, evidence, keys, status and fingerprints are untouched.
    op.drop_constraint(
        "ck_catalogue_logo_operations_kind", "catalogue_logo_operations", type_="check"
    )
    op.drop_constraint(
        "ck_catalogue_logo_operations_command_shape", "catalogue_logo_operations", type_="check"
    )
    op.alter_column("catalogue_logo_operations", "logo_id", nullable=True)
    op.create_check_constraint(
        "ck_catalogue_logo_operations_kind",
        "catalogue_logo_operations",
        "operation_kind IN ('activate', 'disable', 'clear')",
    )
    op.create_check_constraint(
        "ck_catalogue_logo_operations_command_shape",
        "catalogue_logo_operations",
        "(operation_kind = 'activate' AND expected_content_sha256 IS NOT NULL "
        "AND logo_id IS NOT NULL) OR "
        "(operation_kind = 'disable' AND expected_content_sha256 IS NULL "
        "AND logo_id IS NOT NULL) OR "
        "(operation_kind = 'clear' AND expected_content_sha256 IS NULL)",
    )
    op.create_index(
        "ix_catalogue_logo_operations_cleared_target",
        "catalogue_logo_operations",
        ["target_kind", "target_key", "locale_scope"],
        postgresql_where=sa.text("operation_kind = 'clear' AND status = 'succeeded'"),
    )


def downgrade() -> None:
    # A clear can intentionally name no asset. Never discard that Owner instruction
    # or fake an asset UUID to squeeze its history into the previous schema.
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM catalogue_logo_operations WHERE operation_kind='clear')"
        )
    ):
        raise RuntimeError(
            "Cannot downgrade Catalogue logo clear while clear operation history exists; "
            "preserve it under an explicit recovery plan."
        )
    op.drop_index(
        "ix_catalogue_logo_operations_cleared_target", table_name="catalogue_logo_operations"
    )
    op.drop_constraint(
        "ck_catalogue_logo_operations_command_shape", "catalogue_logo_operations", type_="check"
    )
    op.drop_constraint(
        "ck_catalogue_logo_operations_kind", "catalogue_logo_operations", type_="check"
    )
    op.alter_column("catalogue_logo_operations", "logo_id", nullable=False)
    op.create_check_constraint(
        "ck_catalogue_logo_operations_kind",
        "catalogue_logo_operations",
        "operation_kind IN ('activate', 'disable')",
    )
    op.create_check_constraint(
        "ck_catalogue_logo_operations_command_shape",
        "catalogue_logo_operations",
        "(operation_kind = 'activate' AND expected_content_sha256 IS NOT NULL) OR "
        "(operation_kind = 'disable' AND expected_content_sha256 IS NULL)",
    )
