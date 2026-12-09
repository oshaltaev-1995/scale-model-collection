"""Keep independent default/RU/EN logo histories for each Catalogue target.

Revision ID: 20261209_0081
Revises: 20261117_0080
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261209_0081"
down_revision: str | None = "20261117_0080"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing artwork/operation IDs, status, storage keys and rights stay intact.
    # "default" means the historical language-unspecified asset, not a claim that
    # artwork containing Cyrillic or Latin lettering is language-neutral.
    for table in ("catalogue_logos", "catalogue_logo_operations"):
        op.add_column(
            table,
            sa.Column("locale_scope", sa.String(16), nullable=False, server_default="default"),
        )
        op.create_check_constraint(
            f"ck_{table}_locale_scope", table, "locale_scope IN ('default', 'ru', 'en')"
        )
    op.create_unique_constraint(
        "uq_catalogue_logos_id_locale_scope", "catalogue_logos", ["id", "locale_scope"]
    )
    op.drop_index("uq_catalogue_logos_active_target", table_name="catalogue_logos")
    op.create_index(
        "uq_catalogue_logos_active_target",
        "catalogue_logos",
        ["target_kind", "target_key", "locale_scope"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    for prefix, column in (("locale", "logo_id"), ("expected_locale", "expected_active_logo_id")):
        op.create_foreign_key(
            f"fk_catalogue_logo_operations_{prefix}_logo",
            "catalogue_logo_operations",
            "catalogue_logos",
            [column, "locale_scope"],
            ["id", "locale_scope"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    # Collapsing localized histories silently loses the exact language the Owner
    # authorized, even for an already-disabled asset. Refuse rather than deleting
    # history or arbitrarily choosing an active logo for the previous schema.
    connection = op.get_bind()
    localized = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM catalogue_logos WHERE locale_scope <> 'default') "
            "OR EXISTS (SELECT 1 FROM catalogue_logo_operations "
            "WHERE locale_scope <> 'default')"
        )
    )
    if localized:
        raise RuntimeError(
            "Cannot downgrade Catalogue logo locales while localized artwork or operation "
            "history exists; preserve/export that history under an explicit recovery plan."
        )
    op.drop_constraint(
        "fk_catalogue_logo_operations_expected_locale_logo",
        "catalogue_logo_operations",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_catalogue_logo_operations_locale_logo", "catalogue_logo_operations", type_="foreignkey"
    )
    op.drop_index("uq_catalogue_logos_active_target", table_name="catalogue_logos")
    op.create_index(
        "uq_catalogue_logos_active_target",
        "catalogue_logos",
        ["target_kind", "target_key"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_constraint("uq_catalogue_logos_id_locale_scope", "catalogue_logos", type_="unique")
    for table in ("catalogue_logo_operations", "catalogue_logos"):
        op.drop_constraint(f"ck_{table}_locale_scope", table, type_="check")
        op.drop_column(table, "locale_scope")
