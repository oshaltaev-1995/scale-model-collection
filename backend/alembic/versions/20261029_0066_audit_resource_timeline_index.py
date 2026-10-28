"""Index bounded audit-resource timeline reads.

Revision ID: 20261029_0066
Revises: 20261028_0065
Create Date: 2026-10-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261029_0066"
down_revision: str | None = "20261028_0065"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_audit_events_resource_created",
        "audit_events",
        ["resource_type", "resource_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_resource_created", table_name="audit_events")
