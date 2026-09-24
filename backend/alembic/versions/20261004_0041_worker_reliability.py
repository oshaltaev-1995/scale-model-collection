"""Add durable worker heartbeat state and terminal-job lookup index.

Revision ID: 20261004_0041
Revises: 20261003_0040
Create Date: 2026-10-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261004_0041"
down_revision: str | None = "20261003_0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "worker_instances",
        sa.Column("worker_id", sa.String(length=120), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "state IN ('running', 'draining', 'stopped')",
            name="ck_worker_instances_state",
        ),
        sa.PrimaryKeyConstraint("worker_id"),
    )
    op.create_index(
        "ix_worker_instances_state_heartbeat",
        "worker_instances",
        ["state", "last_heartbeat_at"],
    )
    op.create_index(
        "ix_background_jobs_status_completed",
        "background_jobs",
        ["status", "completed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_background_jobs_status_completed", table_name="background_jobs")
    op.drop_table("worker_instances")
