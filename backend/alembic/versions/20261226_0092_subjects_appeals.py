"""Private, version-bound publication reports and independent reviews."""

import sqlalchemy as sa
from alembic import op

revision = "20261226_0092"
down_revision = "20261226_0091"
branch_labels = None
depends_on = None

reports = "community_content_reports"
appeals = "moderation_appeals"


def upgrade() -> None:
    op.add_column(reports, sa.Column("subject_id", sa.Uuid()))
    op.add_column(reports, sa.Column("subject_version", sa.DateTime(timezone=True)))
    op.add_column(
        reports, sa.Column("photo_position", sa.Integer(), nullable=False, server_default="-1")
    )
    op.drop_constraint("ck_community_reports_kind", reports, type_="check")
    op.create_check_constraint(
        "ck_community_reports_kind",
        reports,
        "target_kind IN ('post','comment','profile','offer','post_photo','showcase_photo','offer_photo')",
    )
    op.create_check_constraint(
        "ck_report_subject",
        reports,
        "(target_kind IN ('post','comment') AND subject_id IS NULL AND subject_version IS NULL AND photo_position = -1) OR (target_kind NOT IN ('post','comment') AND post_id IS NULL AND comment_id IS NULL AND subject_id IS NOT NULL AND subject_version IS NOT NULL AND ((target_kind = 'offer_photo' AND photo_position >= 0) OR (target_kind <> 'offer_photo' AND photo_position = -1)))",
    )
    op.create_index(
        "uq_report_public_subject",
        reports,
        ["reporter_user_id", "target_kind", "subject_id", "photo_position", "subject_version"],
        unique=True,
        postgresql_where=sa.text("subject_id IS NOT NULL"),
    )
    op.create_table(
        appeals,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("appellant_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("basis", sa.String(26), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decision", sa.String(24)),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("channel", "report_id", name="uq_appeal_original"),
        sa.CheckConstraint(
            "channel IN ('community','discussion','direct_message')", name="ck_appeal_channel"
        ),
        sa.CheckConstraint(
            "basis IN ('wrong_context','wrong_target','missed_violation')", name="ck_appeal_basis"
        ),
        sa.CheckConstraint(
            "(decision IS NULL AND decided_at IS NULL AND reviewer_id IS NULL) OR (decision IS NOT NULL AND decision IN ('upheld','overturned','insufficient_evidence') AND decided_at IS NOT NULL AND (reviewer_id IS NULL OR reviewer_id <> appellant_id))",
            name="ck_appeal_decision",
        ),
    )
    op.create_index("ix_appeals_pending", appeals, ["decided_at", "created_at", "id"])


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM moderation_appeals) OR EXISTS(SELECT 1 FROM community_content_reports WHERE subject_id IS NOT NULL)"
        )
    ):
        raise RuntimeError(
            "Retain publication reports and reviews. Restore a pre-upgrade backup to roll back."
        )
    op.drop_table(appeals)
    op.drop_index("uq_report_public_subject", table_name=reports)
    op.drop_constraint("ck_report_subject", reports, type_="check")
    op.drop_constraint("ck_community_reports_kind", reports, type_="check")
    op.create_check_constraint(
        "ck_community_reports_kind", reports, "target_kind IN ('post','comment')"
    )
    for column in ("photo_position", "subject_version", "subject_id"):
        op.drop_column(reports, column)
