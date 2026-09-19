#!/bin/sh
set -eu
umask 077

# Compose bind-mounted file secrets retain host ownership/mode on Linux.
# Stage restricted, root-owned host files into container-only tmpfs so the
# official entrypoint can safely drop to the postgres OS user. Never chmod
# the host files world-readable to accommodate that privilege transition.
target=/run/postgres-secrets
test -d "$target"
for name in postgres_admin_password runtime_password migration_password; do
    source="/run/secrets/$name"
    test -f "$source" && test -r "$source"
    cp "$source" "$target/$name"
    chmod 0400 "$target/$name"
    chown postgres:postgres "$target/$name"
done
chmod 0700 "$target"
chown postgres:postgres "$target"
export POSTGRES_PASSWORD_FILE="$target/postgres_admin_password"
export SMC_DB_RUNTIME_PASSWORD_FILE="$target/runtime_password"
export SMC_DB_MIGRATION_PASSWORD_FILE="$target/migration_password"
umask 022
exec /usr/local/bin/docker-entrypoint.sh "$@"
