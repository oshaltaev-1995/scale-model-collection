"""Add explicit empty Catalogue manufacturer placeholders.

Revision ID: 20261022_0060
Revises: 20261021_0059
Create Date: 2026-10-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261022_0060"
down_revision: str | None = "20261021_0059"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IST_MODELS_ID = "36be965d-6008-5df4-9d2c-872123272b57"
DIP_MODELS_ID = "082e239a-3f2d-5c4a-944a-3aa6a6cc16a0"


def upgrade() -> None:
    op.add_column(
        "catalogue_manufacturers",
        sa.Column(
            "is_catalogue_placeholder",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO catalogue_manufacturers (
                id, name, normalized_name, display_name_en, display_name_ru,
                description_en, description_ru, editorial_state, published_at,
                lock_version, display_order, is_catalogue_placeholder
            ) VALUES
                (
                    CAST(:ist_id AS uuid), 'IST Models', 'ist models', 'IST Models', 'IST Models',
                    'Catalogue section prepared for future verified records.',
                    'Раздел Catalogue подготовлен для будущих проверенных записей.',
                    'published', CURRENT_TIMESTAMP, 1, 900, true
                ),
                (
                    CAST(:dip_id AS uuid), 'DiP Models', 'dip models', 'DiP Models', 'DiP Models',
                    'Catalogue section prepared for future verified records.',
                    'Раздел Catalogue подготовлен для будущих проверенных записей.',
                    'published', CURRENT_TIMESTAMP, 1, 901, true
                )
            ON CONFLICT (normalized_name) DO UPDATE SET
                is_catalogue_placeholder = true,
                editorial_state = 'published',
                published_at = COALESCE(catalogue_manufacturers.published_at, CURRENT_TIMESTAMP)
            """
        ),
        {"ist_id": IST_MODELS_ID, "dip_id": DIP_MODELS_ID},
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "DELETE FROM catalogue_manufacturers WHERE id IN "
            "(CAST(:ist_id AS uuid), CAST(:dip_id AS uuid)) "
            "AND is_catalogue_placeholder = true "
            "AND NOT EXISTS (SELECT 1 FROM catalogue_items "
            "WHERE catalogue_items.manufacturer_id = catalogue_manufacturers.id)"
        ),
        {"ist_id": IST_MODELS_ID, "dip_id": DIP_MODELS_ID},
    )
    op.drop_column("catalogue_manufacturers", "is_catalogue_placeholder")
