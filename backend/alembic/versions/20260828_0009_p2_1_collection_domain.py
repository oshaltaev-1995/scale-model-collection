"""Complete the P2.1 Collection domain.

Revision ID: 20260828_0009
Revises: 20260827_0008
"""

from collections.abc import Iterable
from unicodedata import normalize

import sqlalchemy as sa
from alembic import op

revision = "20260828_0009"
down_revision = "20260827_0008"
branch_labels = None
depends_on = None

SLUG_MAX_LENGTH = 160
SLUG_FALLBACK = "collection"


def _slug_base(name: str) -> str:
    normalized = normalize("NFKC", name).casefold()
    output: list[str] = []
    separator_pending = False
    for character in normalized:
        if character.isalnum():
            if separator_pending and output:
                output.append("-")
            output.append(character)
            separator_pending = False
        elif output:
            separator_pending = True
    value = "".join(output).rstrip("-") or SLUG_FALLBACK
    return value[:SLUG_MAX_LENGTH].rstrip("-") or SLUG_FALLBACK


def _slug_candidate(base: str, ordinal: int) -> str:
    suffix = "" if ordinal == 1 else f"-{ordinal}"
    prefix = base[: SLUG_MAX_LENGTH - len(suffix)].rstrip("-")
    if not prefix:
        prefix = SLUG_FALLBACK[: SLUG_MAX_LENGTH - len(suffix)]
    return f"{prefix}{suffix}"


def _allocated_slugs(rows: Iterable[tuple[object, object, str]]) -> list[tuple[object, str]]:
    """Allocate deterministic owner-scoped slugs for rows in stable migration order."""

    used_by_owner: dict[object, set[str]] = {}
    allocated: list[tuple[object, str]] = []
    for collection_id, owner_user_id, name in rows:
        used = used_by_owner.setdefault(owner_user_id, set())
        base = _slug_base(name)
        ordinal = 1
        while (candidate := _slug_candidate(base, ordinal)) in used:
            ordinal += 1
        used.add(candidate)
        allocated.append((collection_id, candidate))
    return allocated


def upgrade() -> None:
    op.add_column("collections", sa.Column("slug", sa.String(length=SLUG_MAX_LENGTH)))
    op.add_column("collections", sa.Column("archived_at", sa.DateTime(timezone=True)))

    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT id, owner_user_id, name FROM collections ORDER BY owner_user_id, created_at, id"
        )
    ).all()
    for collection_id, slug in _allocated_slugs(rows):
        connection.execute(
            sa.text("UPDATE collections SET slug = :slug WHERE id = :collection_id"),
            {"slug": slug, "collection_id": collection_id},
        )

    op.alter_column("collections", "slug", nullable=False)
    op.create_unique_constraint(
        "uq_collections_owner_slug", "collections", ["owner_user_id", "slug"]
    )
    op.create_index(
        "ix_collections_owner_archived_created",
        "collections",
        ["owner_user_id", "archived_at", "created_at"],
    )

    op.drop_constraint(
        "import_jobs_target_collection_id_owner_user_id_fkey", "import_jobs", type_="foreignkey"
    )
    op.create_foreign_key(
        "fk_import_jobs_collection_owner",
        "import_jobs",
        "collections",
        ["target_collection_id", "owner_user_id"],
        ["id", "owner_user_id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_import_jobs_target_collection", "import_jobs", ["target_collection_id"])

    op.drop_constraint(
        "export_jobs_collection_id_owner_user_id_fkey", "export_jobs", type_="foreignkey"
    )
    op.create_foreign_key(
        "fk_export_jobs_collection_owner",
        "export_jobs",
        "collections",
        ["collection_id", "owner_user_id"],
        ["id", "owner_user_id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_export_jobs_collection", "export_jobs", ["collection_id"])


def downgrade() -> None:
    op.drop_index("ix_export_jobs_collection", table_name="export_jobs")
    op.drop_constraint("fk_export_jobs_collection_owner", "export_jobs", type_="foreignkey")
    op.create_foreign_key(
        "export_jobs_collection_id_owner_user_id_fkey",
        "export_jobs",
        "collections",
        ["collection_id", "owner_user_id"],
        ["id", "owner_user_id"],
        ondelete="CASCADE",
    )

    op.drop_index("ix_import_jobs_target_collection", table_name="import_jobs")
    op.drop_constraint("fk_import_jobs_collection_owner", "import_jobs", type_="foreignkey")
    op.create_foreign_key(
        "import_jobs_target_collection_id_owner_user_id_fkey",
        "import_jobs",
        "collections",
        ["target_collection_id", "owner_user_id"],
        ["id", "owner_user_id"],
        ondelete="CASCADE",
    )

    op.drop_index("ix_collections_owner_archived_created", table_name="collections")
    op.drop_constraint("uq_collections_owner_slug", "collections", type_="unique")
    op.drop_column("collections", "archived_at")
    op.drop_column("collections", "slug")
