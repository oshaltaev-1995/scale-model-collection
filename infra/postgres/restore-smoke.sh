#!/bin/sh
set -eu
: "${SMC_POSTGRES_DB:?Set isolated restore database name}"
: "${SMC_DB_MIGRATION_PASSWORD_FILE:?Set migration secret file}"
: "${SMC_DB_RESTORE_FILE:?Set a known isolated dump basename}"
case "$SMC_POSTGRES_DB" in
    smc_p76_restore_test) ;;
    *) echo 'Restore smoke is restricted to its isolated test database' >&2; exit 1 ;;
esac
case "$SMC_DB_RESTORE_FILE" in
    *[!a-zA-Z0-9_.-]*|'') echo 'Invalid isolated dump basename' >&2; exit 1 ;;
esac
dump="/backups/$SMC_DB_RESTORE_FILE"
test -s "$dump"
export PGPASSWORD
PGPASSWORD=$(cat "$SMC_DB_MIGRATION_PASSWORD_FILE")
pg_restore --exit-on-error --no-owner --no-acl --dbname="$SMC_POSTGRES_DB" "$dump"
