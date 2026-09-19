#!/bin/sh
set -eu

# Official-image init hook; also safe to rerun explicitly as the postgres OS user.
: "${SMC_POSTGRES_DB:?Set the dedicated application database name}"
: "${SMC_DB_RUNTIME_PASSWORD_FILE:?Set runtime secret-file path}"
: "${SMC_DB_MIGRATION_PASSWORD_FILE:?Set migration secret-file path}"
case "$SMC_POSTGRES_DB" in
    ''|[!a-z]*|*[!a-z0-9_]*|postgres|template0|template1)
        echo 'SMC_POSTGRES_DB must be a safe, dedicated lowercase identifier' >&2
        exit 1
        ;;
esac
if [ "${#SMC_POSTGRES_DB}" -gt 63 ]; then
    echo 'SMC_POSTGRES_DB exceeds PostgreSQL identifier length' >&2
    exit 1
fi
for secret_file in "$SMC_DB_RUNTIME_PASSWORD_FILE" "$SMC_DB_MIGRATION_PASSWORD_FILE"; do
    if [ ! -r "$secret_file" ] || [ "$(wc -c < "$secret_file")" -lt 32 ]; then
        echo 'Database role password file is missing or too short' >&2
        exit 1
    fi
done

# Hex-encode only for an SQL literal delivered over stdin. Neither secret appears
# in process arguments, logs, generated SQL files, or the repository.
runtime_hex=$(printf %s "$(cat "$SMC_DB_RUNTIME_PASSWORD_FILE")" | od -An -tx1 -v | tr -d ' \n')
migration_hex=$(printf %s "$(cat "$SMC_DB_MIGRATION_PASSWORD_FILE")" | od -An -tx1 -v | tr -d ' \n')
psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres >/dev/null <<SQL
DO \$roles\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'smc_runtime') THEN
    EXECUTE format(
      'CREATE ROLE smc_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
      convert_from(decode('$runtime_hex', 'hex'), 'UTF8')
    );
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'smc_migration') THEN
    EXECUTE format(
      'CREATE ROLE smc_migration LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
      convert_from(decode('$migration_hex', 'hex'), 'UTF8')
    );
  END IF;
  IF EXISTS (
    SELECT FROM pg_roles WHERE rolname IN ('smc_runtime', 'smc_migration')
      AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
  ) THEN
    RAISE EXCEPTION 'Application database roles have forbidden privileges';
  END IF;
END
\$roles\$;
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE CONNECT ON DATABASE template1 FROM PUBLIC;
SQL
unset runtime_hex migration_hex

database_exists=$(psql -X -At -v ON_ERROR_STOP=1 -U postgres -d postgres \
    -c "SELECT 1 FROM pg_database WHERE datname = '$SMC_POSTGRES_DB'")
if [ "$database_exists" != 1 ]; then
    psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres >/dev/null \
        -c "CREATE DATABASE \"$SMC_POSTGRES_DB\" OWNER smc_migration TEMPLATE template0 ENCODING 'UTF8'"
fi
psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres >/dev/null <<SQL
ALTER DATABASE "$SMC_POSTGRES_DB" OWNER TO smc_migration;
REVOKE ALL ON DATABASE "$SMC_POSTGRES_DB" FROM PUBLIC;
GRANT CONNECT ON DATABASE "$SMC_POSTGRES_DB" TO smc_runtime;
SQL
psql -X -v ON_ERROR_STOP=1 -U postgres -d "$SMC_POSTGRES_DB" >/dev/null <<SQL
ALTER SCHEMA public OWNER TO smc_migration;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO smc_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO smc_runtime;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO smc_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE smc_migration IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO smc_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE smc_migration IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO smc_runtime;
SQL
echo 'Application database roles, ownership, and grants are ready.'
