"""Retire standalone review grants while preserving historical actor records."""

from alembic import op

revision: str = "20261223_0089"
down_revision: str | None = "20261222_0088"
branch_labels = None
depends_on = None

# Only the authority predicates change. Preserve the existing R7 lineage checks,
# trigger bindings, ownership and function grants in both directions.
_CHECKS = {
    "r7_actor_is_current(uuid,text)": (
        "u.is_catalogue_reviewer",
        "(u.is_owner_admin OR u.is_site_admin) AND u.deleted_at IS NULL",
    ),
    "r7_validate_lineage()": (
        "u.is_catalogue_reviewer",
        "(u.is_owner_admin OR u.is_site_admin) AND u.deleted_at IS NULL",
    ),
    "r7_validate_operation_actor_insert()": (
        "SELECT status, is_owner_admin, is_catalogue_reviewer",
        "SELECT status, is_owner_admin, "
        "((is_owner_admin OR is_site_admin) AND deleted_at IS NULL) AS is_catalogue_reviewer",
    ),
}


def _change_authority(*, reverse: bool) -> None:
    for signature, (old, new) in _CHECKS.items():
        before, after = (new, old) if reverse else (old, new)
        # All strings are fixed migration constants, also usable by offline Alembic.
        op.execute(
            f"""
            DO $change$
            DECLARE
                original text := pg_get_functiondef('{signature}'::regprocedure);
                predicate text := '{before}';
            BEGIN
                IF array_length(string_to_array(original, predicate), 1) IS DISTINCT FROM 2 THEN
                    RAISE EXCEPTION 'Unexpected review authority in {signature}';
                END IF;
                EXECUTE replace(original, predicate, '{after}');
            END $change$;
            """
        )


def upgrade() -> None:
    _change_authority(reverse=False)


def downgrade() -> None:
    _change_authority(reverse=True)
