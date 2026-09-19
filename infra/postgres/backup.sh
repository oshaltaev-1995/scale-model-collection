#!/bin/sh
set -eu
umask 077
: "${SMC_POSTGRES_DB:?Set the database name}"
: "${SMC_DB_MIGRATION_PASSWORD_FILE:?Set the migration secret-file path}"
case "$SMC_POSTGRES_DB" in
    ''|[!a-z]*|*[!a-z0-9_]*) echo 'Invalid database name' >&2; exit 1 ;;
esac
export PGPASSWORD
PGPASSWORD=$(cat "$SMC_DB_MIGRATION_PASSWORD_FILE")
export PGDATABASE="$SMC_POSTGRES_DB"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
final="/backups/${SMC_POSTGRES_DB}_${stamp}.dump"
temporary="${final}.partial"
if [ -e "$final" ] || [ -e "$temporary" ]; then
    echo 'Backup artifact already exists; refusing overwrite' >&2
    exit 1
fi
trap 'rm -f "$temporary"' EXIT HUP INT TERM
pg_dump --format=custom --file="$temporary"
test -s "$temporary"
pg_restore --list "$temporary" >/dev/null
mv "$temporary" "$final"
trap - EXIT HUP INT TERM
echo "$final"
