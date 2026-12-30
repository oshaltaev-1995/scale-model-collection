"""Bind new R7 exact targets and authorizations to the catalogue renderer."""

from alembic import op

revision = "20261230_0100"
down_revision = "20261230_0099"
branch_labels = None
depends_on = None

# These are frozen release fingerprints, independent of the migration runtime.
# Changing Pillow, the renderer or the artwork requires a new reviewed migration.
_PREVIOUS = "d6b5d17b8a2ee691b55a0753656a0636fc17e3710200a22973ce625c3dae70d9"
_CATALOGUE = "c87857bee9f536aacc30ba6d2c686b6c14020b7a08cf059a3d43efc8516f8740"


def _replace_processor(before: str, after: str) -> None:
    # Preserve function ownership, grants, trigger bindings and every other
    # lineage check. Never rewrite a previously authorized event or target.
    for signature in (
        "r7_validate_compensation_target_insert()",
        "r7_validate_compensation_authorization_insert()",
    ):
        op.execute(
            f"""
            DO $change$
            DECLARE
                original text := pg_get_functiondef('{signature}'::regprocedure);
                expected text := $old$decode('{before}', 'hex')$old$;
                replacement text := $new$decode('{after}', 'hex')$new$;
            BEGIN
                IF array_length(string_to_array(original, expected), 1) IS DISTINCT FROM 2
                   OR strpos(original, replacement) <> 0 THEN
                    RAISE EXCEPTION 'Unexpected R7 processor check in {signature}';
                END IF;
                EXECUTE replace(original, expected, replacement);
            END $change$;
            """
        )


def upgrade() -> None:
    _replace_processor(_PREVIOUS, _CATALOGUE)


def downgrade() -> None:
    _replace_processor(_CATALOGUE, _PREVIOUS)
