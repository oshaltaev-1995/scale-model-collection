"""Opt-in exchange description and explicit photo selection for duplicates."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261224_0090"
down_revision = "20261223_0089"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "collection_item_exchange_offers",
        sa.Column("presentation", postgresql.JSONB(none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    # Old clients have no way to display a selected presentation or manage its scope.
    op.execute("""UPDATE collection_items SET visibility = 'private'
      WHERE id IN (SELECT collection_item_id FROM collection_item_exchange_offers
      WHERE presentation->>'opened_item' = 'true')""")
    op.execute("DELETE FROM collection_item_exchange_offers WHERE presentation IS NOT NULL")
    op.drop_column("collection_item_exchange_offers", "presentation")
